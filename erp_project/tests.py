from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.report import month_report
from inventory.models import Product
from purchase.models import PurchaseItem
from sales.models import SaleItem

from .demo import DEMO_ACCOUNTS
from .months import month_before, this_month
from .templatetags.ui import rupees
from .views import change


class RupeesTests(SimpleTestCase):
    def test_indian_commas(self):
        self.assertEqual(rupees(0), '₹0')
        self.assertEqual(rupees(999), '₹999')
        self.assertEqual(rupees(25000), '₹25,000')
        self.assertEqual(rupees(110000), '₹1,10,000')
        self.assertEqual(rupees(12345678), '₹1,23,45,678')
        self.assertEqual(rupees(-1500), '-₹1,500')


class DashboardTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_user('staff'))

    def test_empty_dashboard_opens(self):
        self.assertContains(self.client.get(reverse('home')), 'No sales yet')

    def test_demo_data_keeps_stock_correct(self):
        call_command('add_demo_data', stdout=StringIO())
        for product in Product.objects.all():
            bought = sum(item.quantity for item in PurchaseItem.objects.filter(product=product))
            sold = sum(item.quantity for item in SaleItem.objects.filter(product=product))
            self.assertEqual(product.quantity, bought - sold, product.name)
            self.assertGreaterEqual(product.quantity, 0)

    def test_demo_accounts_make_a_profit_every_month(self):
        call_command('add_demo_data', stdout=StringIO())
        month = this_month()
        for _ in range(4):
            month = month_before(month)
            report = month_report(month)
            self.assertGreater(report['sales'], report['cost'])
            self.assertGreater(report['salaries'], 0)
            self.assertEqual(report['without_cost'], 0)

    def test_periods(self):
        call_command('add_demo_data', stdout=StringIO())
        for days in [7, 14, 30]:
            context = self.client.get(reverse('home'), {'days': days}).context
            self.assertEqual(len(context['chart']), days)
            self.assertEqual(sum(day['now'] for day in context['chart']), context['sales_value'])
            self.assertEqual(sum(part['total'] for part in context['payments']), context['sales_value'])
            self.assertAlmostEqual(sum(part['percent'] for part in context['payments']), 100, delta=0.2)
        for wrong in ['0', '-7', 'abc', '99999999']:
            self.assertEqual(self.client.get(reverse('home'), {'days': wrong}).context['days'], 14)

    def test_change_in_percent(self):
        self.assertEqual(change(150, 100), 50)
        self.assertEqual(change(50, 100), -50)
        self.assertIsNone(change(50, 0))

    def test_demo_data_never_mixes_with_real_data(self):
        Product.objects.create(name='Pen', price=10, quantity=5)
        with self.assertRaises(CommandError):
            call_command('add_demo_data', stdout=StringIO())
        self.assertEqual(Product.objects.count(), 1)


class DemoLoginTests(TestCase):
    @override_settings(DEMO_LOGIN=False)
    def test_demo_accounts_are_off_by_default(self):
        call_command('add_demo_data', stdout=StringIO())
        self.assertFalse(User.objects.exists())
        self.assertNotContains(self.client.get(reverse('login')), 'demo_admin')

    @override_settings(DEMO_LOGIN=True)
    def test_demo_accounts_can_log_in(self):
        call_command('add_demo_data', stdout=StringIO())
        self.assertContains(self.client.get(reverse('login')), 'demo_admin')
        for account in DEMO_ACCOUNTS:
            self.client.post(reverse('login'), {'username': account['username'], 'password': account['password']})
            expected = 200 if account['is_staff'] else 403
            self.assertEqual(self.client.get(reverse('employee_list')).status_code, expected)
            # Neither demo account can open the panel where users are managed.
            self.assertEqual(self.client.get(reverse('admin:auth_user_changelist')).status_code, 403 if account['is_staff'] else 302)
            self.client.post(reverse('logout'))


class SeoTests(TestCase):
    def test_robots_txt_and_meta_tags(self):
        robots = self.client.get(reverse('robots_txt'))
        self.assertEqual(robots.status_code, 200)
        self.assertIn('Allow: /login/', robots.content.decode())
        self.assertIn('Disallow: /admin/', robots.content.decode())

        login_page = self.client.get(reverse('login'))
        self.assertContains(login_page, '<meta name="description"')
        self.assertContains(login_page, '<meta property="og:title"')
        self.assertContains(login_page, 'content="index, follow"')
