from django.urls import path
from . import views


urlpatterns = [
    path('', views.index, name='home'),
    path('login/', views.login_view, name='login'),
    path('authoritydashboard/', views.authoritydashboard, name='authoritydashboard'),
    path('logout/', views.logout_view, name='logout'),
]

