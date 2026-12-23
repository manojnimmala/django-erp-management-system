from django.core.validators import MinValueValidator, RegexValidator
from django.db import models


class Employee(models.Model):
    name = models.CharField(max_length=100)
    job_title = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=15, blank=True, validators=[
        RegexValidator(r'^\+?[0-9 ]{10,15}$', 'Enter a phone number with 10 to 15 digits.'),
    ])
    email = models.EmailField()
    salary = models.IntegerField('monthly salary', validators=[MinValueValidator(0)])
    joined = models.DateField('joined on', null=True, blank=True)
    # Someone who leaves is kept here, because the old salaries must stay in the accounts.
    active = models.BooleanField('works here now', default=True)

    def __str__(self):
        return self.name


class Attendance(models.Model):
    class Status(models.TextChoices):
        PRESENT = 'present', 'Present'
        HALF = 'half', 'Half day'
        LEAVE = 'leave', 'Paid leave'
        ABSENT = 'absent', 'Absent'

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status, default=Status.PRESENT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['employee', 'date'], name='one_attendance_a_day'),
        ]

    def __str__(self):
        return f'{self.employee.name} - {self.date} - {self.get_status_display()}'


class SalaryPayment(models.Model):
    """One paid salary. The numbers are copied here, so an old payslip never changes."""
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT)
    month = models.DateField()  # always the first day of the month
    salary = models.IntegerField()
    unpaid_days = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    deduction = models.IntegerField(default=0)
    paid = models.IntegerField()
    paid_on = models.DateField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['employee', 'month'], name='one_salary_a_month'),
        ]

    def __str__(self):
        return f'{self.employee.name} - {self.month:%B %Y}'
