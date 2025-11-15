from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, FormView
from django.urls import reverse_lazy
from .models import Appointment, Master, Service, Client, MasterService
from django import forms
from django.http import JsonResponse
from datetime import timedelta
from django.utils import timezone


class RegisterView(FormView):
    """Представление для регистрации"""
    form_class = UserCreationForm
    template_name = 'registration/register.html'
    success_url = reverse_lazy('salon:appointment_list')

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        return super().form_valid(form)


@method_decorator(login_required, name='dispatch')
class AppointmentListView(ListView):
    """Список записей текущего клиента"""
    model = Appointment
    template_name = 'salon/appointment_list.html'

    def get_queryset(self):
        return Appointment.objects.filter(client__user=self.request.user)


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['master', 'services', 'start_time']
        widgets = {
            'start_time': forms.DateTimeInput(attrs={
                'type': 'datetime-local',
                'min': timezone.now().strftime('%Y-%m-%dT%H:%M')
            }),
            'services': forms.CheckboxSelectMultiple(),
        }


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['services'].queryset = Service.objects.none()      
        # ВОССТАНАВЛИВАЕМ СОСТОЯНИЕ ПРИ НЕУДАЧНОЙ ОТПРАВКЕ
        if self.data:  # если форма была отправлена
            master_id = self.data.get('master')
            if master_id:
                try:
                    master = get_object_or_404(Master, id=master_id)
                    self.fields['services'].queryset = master.services.all()
                except ValueError:
                    pass

    def clean(self):
        cleaned_data = super().clean()
        master = cleaned_data.get('master')
        start_time = cleaned_data.get('start_time')
        services = cleaned_data.get('services')

        # Проверка на прошедшее время
        if start_time and start_time < timezone.now():
            raise forms.ValidationError("Нельзя записаться на прошедшее время.")
        
        # Проверка рабочего времени (9:00 - 21:00)
        if start_time:
            start_hour = start_time.hour
            if start_hour < 9 or start_hour >= 21:
                raise forms.ValidationError("Рабочее время с 9:00 до 21:00.")

        if master and start_time and services:
            # Рассчитываем end_time
            total_duration = timedelta()
            for service in services:
                try:
                    ms = MasterService.objects.get(master=master, service=service)
                    total_duration += ms.duration
                except MasterService.DoesNotExist:
                    continue
            
            end_time = start_time + total_duration
        
        # Проверка что конец тоже в рабочем времени
        if end_time.hour >= 21:
            raise forms.ValidationError("Оказание услуг должно завершаться до 21:00.")
        
        # Проверяем пересечение с существующими записями
        conflicting_appointments = Appointment.objects.filter(
            master=master,
            status='booked',  # только активные записи
            start_time__lt=end_time,
            end_time__gt=start_time
        )

        if conflicting_appointments.exists():
            raise forms.ValidationError(
                f"Мастер занят в это время. Выберите другое время."
            )

        return cleaned_data


@method_decorator(login_required, name='dispatch')
class AppointmentCreateView(CreateView):
    """Создание новой записи"""
    model = Appointment
    form_class = AppointmentForm
    #fields = ['master', 'services', 'start_time']
    template_name = 'salon/appointment_form.html'
    success_url = reverse_lazy('salon:appointment_list')


    def form_valid(self, form):
        # Сначала сохраняем объект без услуг
        self.object = form.save(commit=False)
        
        # Привязываем клиента
        if hasattr(self.request.user, 'client'):
            self.object.client = self.request.user.client
        else:
            client = Client.objects.create(user=self.request.user)
            self.object.client = client
        
        # Сохраняем объект чтобы получить id
        self.object.save()
        
        # Добавляем services (ManyToMany)
        form.save_m2m()
        
        # Рассчитываем время и цену
        self.object.calculate_times_and_price()
        self.object.save()  # сохраняем с расчетами
        
        return super().form_valid(form)


    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        return form


@method_decorator(login_required, name='dispatch')
class AppointmentCancelView(UpdateView):
    """Отмена записи (изменение статуса)"""
    model = Appointment
    fields = []
    template_name = 'salon/appointment_cancel_confirm.html'
    success_url = reverse_lazy('salon:appointment_list')

    def form_valid(self, form):
        form.instance.status = 'cancelled'
        return super().form_valid(form)


def load_services(request):
    """AJAX представление для загрузки услуг мастера"""
    master_id = request.GET.get('master_id')
    if master_id:
        try:
            master = get_object_or_404(Master, id=master_id)
            services = master.services.all()
            return render(request, 'salon/services_dropdown_list.html', {
                'services': services
            })
        except ValueError:
            return render(request, 'salon/services_dropdown_list.html', {
                'services': Service.objects.none()
            })
    return render(request, 'salon/services_dropdown_list.html', {
        'services': Service.objects.none()
    })


def get_busy_slots(request):
    """AJAX для получения занятых слотов мастера"""
    master_id = request.GET.get('master_id')
    if master_id:
        busy_slots = []
        appointments = Appointment.objects.filter(
            master_id=master_id,
            status='booked',
            start_time__gte=timezone.now()
        )
        
        for appointment in appointments:
            busy_slots.append({
                'start': appointment.start_time.strftime('%Y-%m-%dT%H:%M'),
                'end': appointment.end_time.strftime('%Y-%m-%dT%H:%M'),
            })
        
        return JsonResponse({'busy_slots': busy_slots})
    return JsonResponse({'busy_slots': []})


@login_required
def toggle_preferred_master(request, master_id):
    """Добавить/удалить мастера в предпочтения"""
    master = get_object_or_404(Master, id=master_id)
    client = request.user.client
    
    if client.preferred_masters.filter(id=master_id).exists():
        client.preferred_masters.remove(master)
        is_preferred = False
        message = "Мастер удален из предпочтений"
    else:
        client.preferred_masters.add(master)
        is_preferred = True
        message = "Мастер добавлен в предпочтения"
    
    return JsonResponse({
        'status': 'success', 
        'message': message,
        'is_preferred': is_preferred
    })

@login_required
def get_preferred_status(request):
    """Проверить, является ли мастер предпочтительным"""
    master_id = request.GET.get('master_id')
    if master_id:
        client = request.user.client
        is_preferred = client.preferred_masters.filter(id=int(master_id)).exists()
        return JsonResponse({'is_preferred': is_preferred})
    return JsonResponse({'is_preferred': False})

