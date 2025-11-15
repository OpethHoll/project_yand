from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from datetime import timedelta


class Service(models.Model):
    """Услуга из прейскуранта (например, 'Стрижка', 'Окрашивание')"""
    name = models.CharField(max_length=200, verbose_name="Название услуги")
    description = models.TextField(blank=True, verbose_name="Описание")
    base_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], verbose_name="Базовая цена")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Услуга'
        verbose_name_plural = 'Услуги'


class Master(models.Model):
    """Мастер парикмахерской"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    name = models.CharField(max_length=100, verbose_name="Имя мастера")
    photo = models.ImageField(upload_to='masters/', blank=True, null=True, verbose_name="Фотография")
    services = models.ManyToManyField(Service, through='MasterService', related_name='masters', verbose_name="Услуги")
    description = models.TextField(blank=True, verbose_name="О мастере")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'Мастер'
        verbose_name_plural = 'Мастера'


class MasterService(models.Model):
    """
    Промежуточная модель, связывающая Мастера и Услугу.
    Хранит время, которое требуется конкретному мастеру на оказание услуги.
    """
    master = models.ForeignKey(Master, on_delete=models.CASCADE)
    service = models.ForeignKey(Service, on_delete=models.CASCADE)
    duration = models.DurationField(verbose_name="Продолжительность") # "01:30:00" - 1 час 30 минут


    def __str__(self):
        return f"{self.master} - {self.service} ({self.duration})"

    class Meta:
        # Один мастер не может дважды фигурировать для одной и той же услуги
        unique_together = ('master', 'service') 


class Client(models.Model):
    """Клиент (расширенная модель пользователя)"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Телефон")
    preferred_masters = models.ManyToManyField(
        Master, 
        blank=True, 
        verbose_name="Предпочтительные мастера",
        related_name='preferred_by_clients'
    )

    def __str__(self):
        if self.user.first_name and self.user.last_name:
            return f"{self.user.first_name} {self.user.last_name}"
        elif self.user.first_name:
            return self.user.first_name
        else:
            return self.user.username

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'


class Appointment(models.Model):
    """Запись клиента на посещение"""
    client = models.ForeignKey(Client, on_delete=models.CASCADE, verbose_name="Клиент")
    master = models.ForeignKey(Master, on_delete=models.CASCADE, verbose_name="Мастер")
    services = models.ManyToManyField(Service, verbose_name="Услуги")
    start_time = models.DateTimeField(verbose_name="Время начала")
    end_time = models.DateTimeField(verbose_name="Время окончания", blank=True, null=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0, verbose_name="Общая стоимость")

    STATUS_CHOICES = (
        ('booked', 'Забронировано'),
        ('completed', 'Завершено'),
        ('cancelled', 'Отменено'),
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='booked', verbose_name="Статус")

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)


    def calculate_times_and_price(self):
        """Отдельный метод для расчета времени и цены"""
        if not self.end_time:
            total_duration = timedelta()
            for service in self.services.all():
                try:
                    ms = MasterService.objects.get(master=self.master, service=service)
                    total_duration += ms.duration
                except MasterService.DoesNotExist:
                    continue
            self.end_time = self.start_time + total_duration

        if not self.total_price:
            self.total_price = sum(service.base_price for service in self.services.all())


    def __str__(self):
        return f"{self.client} -> {self.master} ({self.start_time})"

    class Meta:
        verbose_name = 'Запись'
        verbose_name_plural = 'Записи'
