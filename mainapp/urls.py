from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='home'),
    path('login/', views.login_view, name='login'),
    path('authoritydashboard/', views.authoritydashboard, name='authoritydashboard'),
    path('employees/', views.employees, name='employees'),
    path('addemployee/', views.addemployee, name='addemployee'),
    path('updateemployee/<int:emp_id>/', views.updateemployee, name='updateemployee'),
    path('deleteemployee/<int:emp_id>/', views.deleteemployee, name='deleteemployee'),
    path('logout/', views.logout_view, name='logout'),
]