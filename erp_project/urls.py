from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from django.views.generic import TemplateView

from .views import home

urlpatterns = [
    path('', home, name='home'),
    path('robots.txt', login_not_required(
        TemplateView.as_view(template_name='robots.txt', content_type='text/plain'),
    ), name='robots_txt'),
    path('login/', LoginView.as_view(
        template_name='login.html',
        redirect_authenticated_user=True,
    ), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('admin/', admin.site.urls),
    path('employees/', include('employees.urls')),
    path('inventory/', include('inventory.urls')),
    path('purchase/', include('purchase.urls')),
    path('sales/', include('sales.urls')),
    path('accounts/', include('accounts.urls')),
    path('assistant/', include('assistant.urls')),
]
