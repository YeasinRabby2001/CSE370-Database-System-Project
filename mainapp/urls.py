from django.urls import path
from . import views_home, views_authority, views_employee, views_staff, views_finance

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

    # finance and admin staff
    path('financeadmindashboard/', views_finance.financeadmindashboard, name='financeadmindashboard'),
    path('newrequest/', views_finance.newrequest, name='newrequest'),
    path('editrequest/<int:fin_id>/', views_finance.editrequest, name='editrequest'),
    path('deleterequest/<int:fin_id>/', views_finance.deleterequest, name='deleterequest'),
]