from django.urls import path
from . import views_home, views_authority, views_employee, views_staff, views_finance, views_attendance, views_production

urlpatterns = [
    # home page, login, signup, logout
    path('', views_home.index, name='home'),
    path('login/', views_home.login_view, name='login'),
    path('signup/', views_home.signup_view, name='signup'),
    path('logout/', views_home.logout_view, name='logout'),

    # authority
    path('authoritydashboard/', views_authority.authoritydashboard, name='authoritydashboard'),

    # finance requests (authority)
    path('financerequests/', views_finance.financerequests, name='financerequests'),
    path('financerecords/', views_finance.financerecords, name='financerecords'),
    path('decidefinancerequest/<int:req_id>/', views_finance.decidefinancerequest, name='decidefinancerequest'),

    # employees (authority)
    path('employees/', views_employee.employees, name='employees'),
    path('addemployee/', views_employee.addemployee, name='addemployee'),
    path('updateemployee/<int:emp_id>/', views_employee.updateemployee, name='updateemployee'),
    path('deleteemployee/<int:emp_id>/', views_employee.deleteemployee, name='deleteemployee'),

    # staff
    path('staffdashboard/', views_staff.staffdashboard, name='staffdashboard'),

    # timekeeper
    path('timekeeperdashboard/', views_attendance.timekeeperdashboard, name='timekeeperdashboard'),
    path('markattendance/', views_attendance.markattendance, name='markattendance'),
    path('attendancelookup/', views_attendance.attendancelookup, name='attendancelookup'),

    # attendance (authority, view only)
    path('attendance/', views_attendance.attendance, name='attendance'),

    # production supervisor
    path('productiondashboard/', views_production.productiondashboard, name='productiondashboard'),
    path('addproduction/', views_production.addproduction, name='addproduction'),

    # production (authority, view only)
    path('production/', views_production.production, name='production'),

    # finance and admin staff
    path('financeadmindashboard/', views_finance.financeadmindashboard, name='financeadmindashboard'),
    path('newrequest/', views_finance.newrequest, name='newrequest'),
    path('editrequest/<int:fin_id>/', views_finance.editrequest, name='editrequest'),
    path('deleterequest/<int:fin_id>/', views_finance.deleterequest, name='deleterequest'),
]