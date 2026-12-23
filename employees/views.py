from calendar import Calendar
from datetime import date

from django.contrib import messages
from django.db import transaction
from django.db.models import ProtectedError, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from erp_project.decorators import admin_required
from erp_project.months import last_day, month_links, read_month, this_month

from .forms import EditEmployeeForm, EmployeeForm
from .models import Attendance, Employee, SalaryPayment
from .payroll import salaries_to_pay

# Employee records contain salaries, so only admins can open these pages.


@admin_required
def employee_list(request):
    employees = list(Employee.objects.order_by('-active', 'name'))
    today = dict(Attendance.objects.filter(date=timezone.localdate()).values_list('employee', 'status'))
    for employee in employees:
        employee.today = today.get(employee.id)
    working = [employee for employee in employees if employee.active]
    return render(request, 'employees/list.html', {
        'employees': employees,
        'working': len(working),
        'total_salary': sum(employee.salary for employee in working),
    })


@admin_required
def employee_detail(request, id):
    """The profile: details, a calendar with attendance, and paid salaries."""
    employee = get_object_or_404(Employee, id=id)
    month = read_month(request.GET.get('month'))
    records = dict(Attendance.objects.filter(
        employee=employee, date__range=(month, last_day(month)),
    ).values_list('date', 'status'))
    names = dict(Attendance.Status.choices)
    days = [{
        'date': day,
        'status': records.get(day, '') if day.month == month.month else '',
        'name': names.get(records.get(day), 'Not marked'),
        'outside': day.month != month.month,
    } for day in Calendar().itermonthdates(month.year, month.month)]
    return render(request, 'employees/detail.html', {
        **month_links(month),
        'employee': employee,
        'days': days,
        'counts': [
            {'status': status, 'name': name, 'count': list(records.values()).count(status)}
            for status, name in Attendance.Status.choices
        ],
        'payments': SalaryPayment.objects.filter(employee=employee).order_by('-month')[:12],
    })


@admin_required
def add_employee(request):
    form = EmployeeForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Employee added.')
        return redirect('employee_list')
    return render(request, 'form.html', {
        'form': form, 'title': 'Add employee', 'back_url': 'employee_list',
    })


@admin_required
def update_employee(request, id):
    employee = get_object_or_404(Employee, id=id)
    form = EditEmployeeForm(request.POST or None, instance=employee)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Employee updated.')
        return redirect('employee_detail', id=employee.id)
    return render(request, 'form.html', {
        'form': form, 'title': 'Edit employee', 'button': 'Save changes', 'back_url': 'employee_list',
    })


@admin_required
@require_POST
def delete_employee(request, id):
    employee = get_object_or_404(Employee, id=id)
    try:
        employee.delete()
        messages.success(request, 'Employee deleted.')
    except ProtectedError:
        messages.error(request, f'{employee.name} has paid salaries, so the record must stay. '
                                'Edit it and turn off "Works here now".')
    return redirect('employee_list')


@admin_required
def attendance(request):
    """Mark who was present on one day."""
    today = timezone.localdate()
    try:
        day = min(date.fromisoformat(request.GET.get('date', '')), today)
    except ValueError:
        day = today
    employees = list(Employee.objects.filter(active=True).exclude(joined__gt=day).order_by('name'))

    if request.method == 'POST':
        for employee in employees:
            status = request.POST.get(f'status_{employee.id}')
            if status in Attendance.Status.values:
                Attendance.objects.update_or_create(employee=employee, date=day, defaults={'status': status})
        messages.success(request, f'Attendance saved for {day:%d %B}.')
        return redirect(f"{reverse('attendance')}?date={day}")

    marked = dict(Attendance.objects.filter(date=day).values_list('employee', 'status'))
    for employee in employees:
        # Most people are present, so that is chosen until something else is saved.
        employee.status = marked.get(employee.id, Attendance.Status.PRESENT)
    return render(request, 'employees/attendance.html', {
        'day': day,
        'today': today,
        'employees': employees,
        'statuses': Attendance.Status.choices,
        'saved': any(employee.id in marked for employee in employees),
    })


@admin_required
def salaries(request):
    month = read_month(request.GET.get('month'))
    to_pay = salaries_to_pay(month)

    if request.method == 'POST':
        with transaction.atomic():
            for row in to_pay:
                SalaryPayment.objects.get_or_create(
                    employee=row['employee'], month=month,
                    defaults={key: row[key] for key in ('salary', 'unpaid_days', 'deduction', 'paid')},
                )
        messages.success(request, f'Salaries paid for {month:%B %Y}.')
        return redirect(f"{reverse('salaries')}?month={month:%Y-%m}")

    paid = SalaryPayment.objects.filter(month=month).select_related('employee').order_by('employee__name')
    return render(request, 'employees/salaries.html', {
        **month_links(month),
        'to_pay': to_pay,
        'total_to_pay': sum(row['paid'] for row in to_pay),
        'paid': paid,
        'total_paid': paid.aggregate(total=Sum('paid', default=0))['total'],
        'month_is_over': month < this_month(),
    })


@admin_required
def payslip(request, id):
    payment = get_object_or_404(SalaryPayment.objects.select_related('employee'), id=id)
    return render(request, 'employees/payslip.html', {'payment': payment})
