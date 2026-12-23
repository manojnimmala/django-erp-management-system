from django.urls import path

from . import views

urlpatterns = [
    path('', views.purchase_list, name='purchase_list'),
    path('add/', views.add_purchase, name='add_purchase'),
    path('<int:id>/', views.purchase_detail, name='purchase_detail'),
    path('delete/<int:id>/', views.delete_purchase, name='delete_purchase'),
]
