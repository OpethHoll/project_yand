from django.urls import path
from . import views
from .views import load_services, get_busy_slots, toggle_preferred_master, get_preferred_status

app_name = 'salon'

urlpatterns = [
    path('', views.AppointmentListView.as_view(), name='appointment_list'),
    path('create/', views.AppointmentCreateView.as_view(), name='appointment_create'),
    path('<int:pk>/cancel/', views.AppointmentCancelView.as_view(), name='appointment_cancel'),
    path('ajax/load-services/', load_services, name='load_services'),
    path('ajax/get-busy-slots/', get_busy_slots, name='get_busy_slots'),
    path('toggle-preferred-master/<int:master_id>/', views.toggle_preferred_master, name='toggle_preferred_master'),
    path('get-preferred-status/', views.get_preferred_status, name='get_preferred_status'),
]
