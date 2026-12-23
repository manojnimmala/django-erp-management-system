from django.urls import path

from . import views

urlpatterns = [
    path('', views.employee_list, name='employee_list'),
    path('add/', views.add_employee, name='add_employee'),
    path('attendance/', views.attendance, name='attendance'),
    path('salaries/', views.salaries, name='salaries'),
    path('payslip/<int:id>/', views.payslip, name='payslip'),
    path('<int:id>/', views.employee_detail, name='employee_detail'),
    path('update/<int:id>/', views.update_employee, name='update_employee'),
    path('delete/<int:id>/', views.delete_employee, name='delete_employee'),
]
