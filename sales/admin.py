from django.contrib import admin

from erp_project.read_only_admin import ReadOnlyAdmin

from .models import Sale, SaleItem

admin.site.register(Sale, ReadOnlyAdmin)
admin.site.register(SaleItem, ReadOnlyAdmin)
