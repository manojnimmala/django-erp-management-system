"""Works out salaries from attendance.

    one day = monthly salary / 30
    deduction = one day x unpaid days

Absent is 1 unpaid day and a half day is 0.5. Paid leave and days without
attendance are paid. If someone joined during the month, the days before
joining are unpaid.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Count, Q

from erp_project.months import last_day

from .models import Attendance, Employee, SalaryPayment

DAYS_IN_MONTH = 30


def work_out(salary, absent, half, days_before_joining=0):
    unpaid_days = min(Decimal(absent) + Decimal(half) / 2 + days_before_joining, Decimal(DAYS_IN_MONTH))
    deduction = int((salary * unpaid_days / DAYS_IN_MONTH).quantize(Decimal(1), ROUND_HALF_UP))
    return {'salary': salary, 'unpaid_days': unpaid_days, 'deduction': deduction, 'paid': salary - deduction}


def salaries_to_pay(month):
    """The salary of every employee who is not paid yet for this month."""
    end = last_day(month)
    in_month = Q(attendance__date__range=(month, end))
    employees = Employee.objects.filter(active=True).exclude(joined__gt=end).exclude(
        id__in=SalaryPayment.objects.filter(month=month).values('employee')
    ).annotate(
        absent=Count('attendance', filter=in_month & Q(attendance__status=Attendance.Status.ABSENT)),
        half=Count('attendance', filter=in_month & Q(attendance__status=Attendance.Status.HALF)),
    ).order_by('name')
    return [{
        'employee': employee,
        **work_out(
            employee.salary, employee.absent, employee.half,
            (employee.joined - month).days if employee.joined and employee.joined > month else 0,
        ),
    } for employee in employees]
