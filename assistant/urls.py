from django.urls import path

from . import views

urlpatterns = [
    path('', views.chat, name='assistant'),
    path('<int:conversation_id>/', views.chat, name='assistant_conversation'),
    path('<int:conversation_id>/delete/', views.delete_conversation, name='assistant_delete'),
    path('ask/', views.ask, name='assistant_ask'),
    path('clear/', views.clear, name='assistant_clear'),
]
