from django.urls import path
from . import views

urlpatterns = [
    path('', views.registration_list, name='attendance_sections'),
    path('<int:pk>/', views.verify_registration, name='verify_registration'),
    path('<int:pk>/confirm/', views.confirm_registration, name='confirm_registration'),
]
