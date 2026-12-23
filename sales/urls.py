from django.urls import path

from . import views

urlpatterns = [
    path('', views.sales_list, name='sales_list'),
    path('add/', views.add_sale, name='add_sale'),
    path('<int:id>/', views.sale_detail, name='sale_detail'),
    path('delete/<int:id>/', views.delete_sale, name='delete_sale'),
]
