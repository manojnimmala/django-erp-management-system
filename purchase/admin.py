from django.contrib import admin

from erp_project.read_only_admin import ReadOnlyAdmin

from .models import Purchase, PurchaseItem, Supplier

admin.site.register(Supplier)
admin.site.register(Purchase, ReadOnlyAdmin)
admin.site.register(PurchaseItem, ReadOnlyAdmin)
