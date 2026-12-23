from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.urls import reverse

from employees.models import Employee, SalaryPayment
from inventory.tests import StockTestCase
from sales.models import Sale

from .models import Expense
from .report import month_report

DECEMBER = date(2026, 12, 1)


@patch('django.utils.timezone.localdate', return_value=date(2026, 12, 24))
class ProfitTests(StockTestCase):
    """Pens cost 6 and sell for 10. In December the shop sells 20 pens."""

    def setUp(self):
        super().setUp()
        self.pen.cost = 6
        self.pen.save()
        self.client.post(reverse('add_sale'), {'payment': 'cash', f'quantity_{self.pen.id}': 20})
        Sale.objects.update(date=date(2026, 12, 10))

    def test_profit_and_loss(self, _):
        Expense.objects.create(date=date(2026, 12, 1), category='rent', amount=30)
        Expense.objects.create(date=date(2026, 12, 31), category='rent', amount=5)
        Expense.objects.create(date=date(2026, 11, 30), category='rent', amount=1000)
        ravi = Employee.objects.create(name='Ravi', email='r@example.com', salary=25)
        SalaryPayment.objects.create(employee=ravi, month=DECEMBER, salary=25, paid=25)

        report = month_report(DECEMBER)
        self.assertEqual((report['sales'], report['cost'], report['gross']), (200, 120, 80))
        self.assertEqual(report['expenses'], [{'name': 'Rent', 'amount': 35}])
        self.assertEqual(report['net'], 80 - 25 - 35)
        self.assertEqual(month_report(date(2026, 11, 1))['net'], -1000)

    def test_later_price_changes_do_not_change_old_profit(self, _):
        self.client.post(reverse('add_purchase'), {
            'supplier': 'ABC', f'quantity_{self.pen.id}': 100, f'cost_{self.pen.id}': 9,
        })
        report = month_report(DECEMBER)
        self.assertEqual(report['gross'], 80)
        # Stock that is not sold yet is not a loss.
        self.assertEqual(report['cost'], 120)

    def test_page_warns_about_missing_buying_price_and_unpaid_salaries(self, _):
        page = self.client.get(reverse('profit'))
        self.assertNotContains(page, 'no buying price')
        Sale.objects.get().items.update(cost=0)
        Employee.objects.create(name='Ravi', email='r@example.com', salary=5000)
        page = self.client.get(reverse('profit'))
        self.assertContains(page, 'no buying price')
        self.assertContains(page, 'Salaries of ₹5,000 are not paid yet')
        self.assertEqual(page.context['report']['net'], 200 - 5000)

    def test_add_and_delete_an_expense(self, _):
        self.client.post(reverse('expenses'), {'category': 'rent', 'amount': 500, 'date': '2026-12-02', 'note': ''})
        expense = Expense.objects.get()
        self.assertContains(self.client.get(reverse('expenses')), '₹500')
        self.client.post(reverse('delete_expense', args=[expense.id]))
        self.assertFalse(Expense.objects.exists())

    def test_wrong_expenses_are_rejected(self, _):
        for wrong in [{'amount': 0}, {'amount': -5}, {'date': '2027-01-01'}, {'category': 'party'}]:
            self.client.post(reverse('expenses'), {'category': 'rent', 'amount': 5, 'date': '2026-12-02', **wrong})
        self.assertFalse(Expense.objects.exists())

    def test_only_admins_see_the_profit(self, _):
        self.assertEqual(self.client.get(reverse('home'), {'days': 30}).context['profit'], 80)
        self.client.force_login(User.objects.create_user('staff'))
        page = self.client.get(reverse('home'))
        self.assertIsNone(page.context['profit'])
        self.assertNotContains(page, 'profit on products')
