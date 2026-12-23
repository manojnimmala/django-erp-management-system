from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from erp_project.months import read_month, this_month

from .models import Attendance, Employee, SalaryPayment
from .payroll import salaries_to_pay, work_out


class AccessTests(TestCase):
    def setUp(self):
        User.objects.create_user('staff', password='test-pass-1')
        User.objects.create_user('boss', password='test-pass-1', is_staff=True)
        self.employee = Employee.objects.create(name='Ravi', email='ravi@example.com', salary=20000)

    def test_every_page_needs_login(self):
        for name in ['home', 'employee_list', 'attendance', 'salaries', 'profit', 'expenses',
                     'product_list', 'purchase_list', 'sales_list']:
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_wrong_password_shows_error(self):
        response = self.client.post(reverse('login'), {'username': 'boss', 'password': 'wrong'})
        self.assertContains(response, 'Please enter a correct username and password')

    def test_login_and_logout(self):
        response = self.client.post(reverse('login'), {'username': 'boss', 'password': 'test-pass-1'})
        self.assertRedirects(response, reverse('home'))
        self.assertRedirects(self.client.post(reverse('logout')), reverse('login'))
        self.assertEqual(self.client.get(reverse('home')).status_code, 302)

    def test_staff_cannot_open_or_delete_employees(self):
        self.client.login(username='staff', password='test-pass-1')
        for page in ['employee_list', 'attendance', 'salaries', 'profit', 'expenses']:
            self.assertEqual(self.client.get(reverse(page)).status_code, 403, page)
        self.assertEqual(self.client.get(reverse('employee_detail', args=[self.employee.id])).status_code, 403)
        self.assertEqual(self.client.post(reverse('delete_employee', args=[self.employee.id])).status_code, 403)
        self.assertEqual(Employee.objects.count(), 1)

    def test_admin_can_add_edit_and_delete(self):
        self.client.login(username='boss', password='test-pass-1')
        self.client.post(reverse('add_employee'), {'name': 'Sita', 'email': 'sita@example.com', 'salary': 25000})
        sita = Employee.objects.get(name='Sita')
        self.client.post(reverse('update_employee', args=[sita.id]), {'name': 'Sita', 'email': 'sita@example.com', 'salary': 30000})
        sita.refresh_from_db()
        self.assertEqual(sita.salary, 30000)
        self.client.post(reverse('delete_employee', args=[sita.id]))
        self.assertFalse(Employee.objects.filter(name='Sita').exists())

    def test_bad_employee_details_are_rejected(self):
        self.client.login(username='boss', password='test-pass-1')
        response = self.client.post(reverse('add_employee'), {'name': '', 'email': 'RAVI@example.com', 'salary': -5})
        self.assertContains(response, 'already exists')
        self.assertEqual(Employee.objects.count(), 1)

    def test_delete_by_link_is_not_allowed(self):
        self.client.login(username='boss', password='test-pass-1')
        self.assertEqual(self.client.get(reverse('delete_employee', args=[self.employee.id])).status_code, 405)

    def test_missing_employee_is_404(self):
        self.client.login(username='boss', password='test-pass-1')
        self.assertEqual(self.client.get(reverse('update_employee', args=[999])).status_code, 404)


@patch('django.utils.timezone.localdate', return_value=date(2026, 12, 24))
class PayrollTests(TestCase):
    """Today is 24 December 2026. Ravi earns 30,000, so one day is 1,000."""

    def setUp(self):
        self.client.force_login(User.objects.create_user('boss', is_staff=True))
        self.ravi = Employee.objects.create(name='Ravi', email='ravi@example.com', salary=30000)

    def mark(self, day, status):
        return self.client.post(f"{reverse('attendance')}?date={day}", {f'status_{self.ravi.id}': status})

    def test_salary_rules(self, _):
        self.assertEqual(work_out(30000, 0, 0)['paid'], 30000)
        self.assertEqual(work_out(30000, 2, 1)['deduction'], 2500)
        self.assertEqual(work_out(10000, 1, 0)['paid'], 9667)
        self.assertEqual(work_out(30000, 31, 0)['paid'], 0)

    def test_attendance_changes_the_salary(self, _):
        self.mark('2026-11-03', 'absent')
        self.mark('2026-11-04', 'half')
        self.mark('2026-11-05', 'leave')
        self.mark('2026-12-01', 'absent')
        row = salaries_to_pay(date(2026, 11, 1))[0]
        self.assertEqual((float(row['unpaid_days']), row['deduction'], row['paid']), (1.5, 1500, 28500))

    def test_marking_again_replaces_the_day(self, _):
        self.mark('2026-12-23', 'absent')
        self.mark('2026-12-23', 'present')
        self.assertEqual(Attendance.objects.get().status, 'present')

    def test_future_days_and_wrong_values_are_not_saved(self, _):
        self.mark('2027-01-15', 'absent')
        self.assertEqual(Attendance.objects.get().date, date(2026, 12, 24))
        self.mark('2026-12-10', 'holiday')
        self.assertEqual(Attendance.objects.count(), 1)

    def test_joining_and_leaving(self, _):
        Employee.objects.filter(id=self.ravi.id).update(joined=date(2026, 11, 11))
        self.assertEqual(salaries_to_pay(date(2026, 10, 1)), [])
        self.assertEqual(salaries_to_pay(date(2026, 11, 1))[0]['paid'], 20000)
        Employee.objects.filter(id=self.ravi.id).update(active=False)
        self.assertEqual(salaries_to_pay(date(2026, 11, 1)), [])

    def test_salary_is_paid_only_once_and_never_changes(self, _):
        page = f"{reverse('salaries')}?month=2026-11"
        self.client.post(page)
        Employee.objects.filter(id=self.ravi.id).update(salary=99000)
        self.client.post(page)
        payment = SalaryPayment.objects.get()
        self.assertEqual(payment.paid, 30000)
        self.assertContains(self.client.get(reverse('payslip', args=[payment.id])), '₹30,000')

    def test_employee_with_paid_salary_cannot_be_deleted(self, _):
        self.client.post(f"{reverse('salaries')}?month=2026-11")
        response = self.client.post(reverse('delete_employee', args=[self.ravi.id]), follow=True)
        self.assertContains(response, 'the record must stay')
        self.assertTrue(Employee.objects.exists())

    def test_profile_and_pages_open(self, _):
        self.mark('2026-12-23', 'half')
        page = self.client.get(reverse('employee_detail', args=[self.ravi.id]))
        self.assertContains(page, 'Half day: 1')
        for month in ['2026-01', '2024-02', '2030-01', 'abc', '2026-13', '0001-01']:
            for name in ['salaries', 'profit', 'expenses']:
                self.assertEqual(self.client.get(reverse(name), {'month': month}).status_code, 200)

    def test_month_in_the_address(self, _):
        self.assertEqual(read_month('2026-02'), date(2026, 2, 1))
        for wrong in ['2027-01', '2026-13', 'abc', '', None, '9' * 30 + '-01']:
            self.assertEqual(read_month(wrong), this_month())
