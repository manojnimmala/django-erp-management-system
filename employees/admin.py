from django.contrib import admin

from erp_project.read_only_admin import ReadOnlyAdmin

from .models import Attendance, Employee, SalaryPayment

admin.site.register(Employee)
admin.site.register(Attendance)
admin.site.register(SalaryPayment, ReadOnlyAdmin)
