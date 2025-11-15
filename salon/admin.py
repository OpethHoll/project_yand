from django.contrib import admin
from .models import Service, Master, MasterService, Client, Appointment


class MasterServiceInline(admin.TabularInline):
    model = MasterService
    extra = 1


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'base_price']
    search_fields = ['name']


@admin.register(Master)
class MasterAdmin(admin.ModelAdmin):
    list_display = ['name', 'user']
    inlines = [MasterServiceInline]
    search_fields = ['name']


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['get_username', 'get_full_name', 'phone']
    filter_horizontal = ('preferred_masters',)
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'phone']
    
    def get_username(self, obj):
        return obj.user.username
    get_username.short_description = 'Логин'
    
    def get_full_name(self, obj):
        return f"{obj.user.first_name} {obj.user.last_name}".strip()
    get_full_name.short_description = 'ФИО'


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['client', 'master', 'start_time', 'end_time', 'total_price', 'status']
    list_filter = ['status', 'master', 'start_time']
    filter_horizontal = ('services',)