from django.urls import path

from . import views

urlpatterns = [
    path('', views.profit, name='profit'),
    path('expenses/', views.expenses, name='expenses'),
    path('expenses/delete/<int:id>/', views.delete_expense, name='delete_expense'),
]
