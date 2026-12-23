from django.contrib import admin


class ReadOnlyAdmin(admin.ModelAdmin):
    """Records can be viewed in the admin panel but not changed there.

    Purchases and sales must be changed in the ERP pages, because only those
    pages also update the stock.
    """

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
