import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Expense
from employees.models import Attendance, Employee, SalaryPayment
from employees.payroll import salaries_to_pay
from erp_project.demo import DEMO_ACCOUNTS
from erp_project.months import last_day, month_before, next_month, this_month
from inventory.models import Product
from purchase.models import Purchase, PurchaseItem, Supplier
from sales.models import Sale, SaleItem

MONTHS = 5   # this month and the four months before it
RESTOCK = 30  # new stock arrives every 30 days

# name, category, picture, buying price, selling price, how often it sells,
# most in one sale, left in stock today
PRODUCTS = [
    ('Laptop, 14 inch', 'electronics', 'laptop', 36500, 42990, 2, 1, 7),
    ('Monitor, 24 inch', 'electronics', 'monitor', 7200, 9499, 3, 2, 12),
    ('Wireless keyboard', 'electronics', 'keyboard', 820, 1299, 6, 2, 31),
    ('Wireless mouse', 'electronics', 'mouse', 390, 649, 9, 3, 44),
    ('Inkjet printer', 'electronics', 'printer', 6100, 7850, 2, 1, 3),
    ('Headphones', 'electronics', 'headphones', 1050, 1799, 5, 2, 0),
    ('Smartphone', 'electronics', 'phone', 13200, 15999, 3, 1, 9),
    ('Rechargeable battery', 'electronics', 'battery', 150, 249, 7, 4, 58),
    ('Study chair', 'furniture', 'chair', 1550, 2450, 4, 4, 16),
    ('Filing cabinet', 'furniture', 'cabinet', 4300, 6200, 2, 1, 5),
    ('Waste bin', 'furniture', 'bin', 160, 280, 4, 3, 27),
    ('LED bulb, 9 watt', 'furniture', 'bulb', 65, 110, 7, 6, 96),
    ('Backpack', 'other', 'backpack', 690, 1150, 5, 2, 18),
    ('Notebook, 200 pages', 'stationery', 'notebook', 38, 60, 10, 10, 210),
    ('Ball pen', 'stationery', 'pen', 5, 10, 10, 20, 340),
    ('Geometry set', 'stationery', 'ruler', 92, 150, 5, 3, 4),
    ('Scissors', 'stationery', 'scissors', 50, 85, 4, 2, 39),
    ('File folder', 'stationery', 'folder', 20, 35, 7, 12, 125),
]
SUPPLIERS = ['ABC Traders', 'City Stationery', 'Deccan Electronics', 'Lakshmi Furniture']
SUPPLIER_OF = {'electronics': 2, 'furniture': 3, 'stationery': 1, 'other': 0}
CUSTOMERS = [
    '', '', '', 'Anil Verma', 'Bright Future School', 'Divya Menon', 'Farah Khan', 'Green Valley Clinic',
    'Harish Patel', 'Meena Joshi', 'Nitin Rao', 'Priya Sharma', 'Sunrise Coaching Centre', 'Vikram Singh',
]
# name, job title, phone, email, monthly salary, days since joining
EMPLOYEES = [
    ('Anjali Reddy', 'Store manager', '90000 00001', 'anjali@example.com', 19000, 1400),
    ('Imran Shaikh', 'Accountant', '90000 00002', 'imran@example.com', 15500, 900),
    ('Kavya Nair', 'Sales executive', '90000 00003', 'kavya@example.com', 13000, 610),
    ('Ravi Kumar', 'Stock keeper', '90000 00004', 'ravi@example.com', 11000, 420),
    ('Sneha Kulkarni', 'Sales executive', '90000 00005', 'sneha@example.com', 12500, 260),
]


class Command(BaseCommand):
    help = 'Fill an empty database with made-up records, so the app can be shown to others.'

    def handle(self, *args, **options):
        if settings.DEMO_LOGIN:
            for account in DEMO_ACCOUNTS:
                if not User.objects.filter(username=account['username']).exists():
                    User.objects.create_user(
                        account['username'], password=account['password'], is_staff=account['is_staff'],
                    )
        if Product.objects.exists():
            raise CommandError('There are products already. Demo data is only for an empty database.')
        self.add_records()
        self.stdout.write(self.style.SUCCESS('Demo data added.'))

    @transaction.atomic
    def add_records(self):
        self.chance = random.Random(5728)  # the same numbers every time
        self.today = timezone.localdate()
        self.first_day = this_month()
        for _ in range(MONTHS - 1):
            self.first_day = month_before(self.first_day)

        self.add_sales_and_purchases()
        self.add_employees()
        self.add_expenses()

    def day(self, days_ago):
        return self.today - timedelta(days=days_ago)

    def add_sales_and_purchases(self):
        chance = self.chance
        all_days = (self.today - self.first_day).days

        # 1. Decide what is sold on each day, from today back to the first day.
        often = [product[5] for product in PRODUCTS]
        plan = []
        for days_ago in range(all_days + 1):
            for _ in range(chance.randint(1, 3) + (days_ago < 25)):
                chosen = set(chance.choices(range(len(PRODUCTS)), often, k=chance.randint(1, 4)))
                plan.append((days_ago, {n: chance.randint(1, PRODUCTS[n][6]) for n in sorted(chosen)}))
        plan.reverse()

        products = [
            Product.objects.create(name=p[0], category=p[1], picture=p[2], cost=p[3], price=p[4], quantity=p[7])
            for p in PRODUCTS
        ]

        # 2. Buy the stock before it is sold. The last delivery also brings what is left today.
        suppliers = [Supplier.objects.create(name=name) for name in SUPPLIERS]
        deliveries = list(range(all_days, 6, -RESTOCK))
        for number, days_ago in enumerate(deliveries):
            is_last = number == len(deliveries) - 1
            until = -1 if is_last else deliveries[number + 1]
            for supplier_number, supplier in enumerate(suppliers):
                quantities = {}
                for n, product in enumerate(PRODUCTS):
                    if SUPPLIER_OF[product[1]] == supplier_number:
                        sold = sum(items.get(n, 0) for ago, items in plan if until < ago <= days_ago)
                        quantities[n] = sold + (product[7] if is_last else 0)
                if any(quantities.values()):
                    purchase = Purchase.objects.create(supplier=supplier)
                    # The date is filled in automatically, so an older date needs update().
                    Purchase.objects.filter(id=purchase.id).update(date=self.day(days_ago))
                    PurchaseItem.objects.bulk_create(
                        PurchaseItem(purchase=purchase, product=products[n], quantity=quantity, cost=products[n].cost)
                        for n, quantity in quantities.items() if quantity
                    )

        # 3. Save the sales.
        seller = User.objects.filter(username='demo_staff').first()
        for days_ago, items in plan:
            sale = Sale.objects.create(
                customer=chance.choice(CUSTOMERS),
                payment=chance.choices(Sale.Payment.values, [3, 5, 2])[0],
                sold_by=seller,
            )
            Sale.objects.filter(id=sale.id).update(date=self.day(days_ago))
            SaleItem.objects.bulk_create(
                SaleItem(sale=sale, product=products[n], quantity=quantity, price=products[n].price, cost=products[n].cost)
                for n, quantity in items.items()
            )

    def add_employees(self):
        employees = [
            Employee.objects.create(
                name=name, job_title=job_title, phone=phone, email=email, salary=salary, joined=self.day(days),
            ) for name, job_title, phone, email, salary, days in EMPLOYEES
        ]
        records = []
        day = self.first_day
        while day <= self.today:
            if day.weekday() != 6:  # the shop is closed on Sunday
                for employee in employees:
                    status = self.chance.choices(Attendance.Status.values, [90, 3, 4, 3])[0]
                    records.append(Attendance(employee=employee, date=day, status=status))
            day += timedelta(days=1)
        Attendance.objects.bulk_create(records)

        # Every month before this one is paid on its last day.
        month = self.first_day
        while month < this_month():
            for row in salaries_to_pay(month):
                payment = SalaryPayment.objects.create(month=month, **row)
                SalaryPayment.objects.filter(id=payment.id).update(paid_on=last_day(month))
            month = next_month(month)

    def add_expenses(self):
        month = self.first_day
        while month <= self.today:
            for day, category, note, amount in [
                (1, 'rent', 'Shop rent', 18000),
                (5, 'internet', 'Phone and internet bill', 1199),
                (8, 'electricity', 'Electricity bill', self.chance.randrange(3100, 4600, 10)),
                (12, 'transport', 'Delivery van', self.chance.randrange(1500, 2900, 50)),
                (17, 'marketing', 'Posters and online ads', self.chance.randrange(800, 2500, 100)),
                (20, 'repairs', 'Repairs and cleaning', self.chance.randrange(300, 1900, 50)),
            ]:
                date = month.replace(day=day)
                if date <= self.today:
                    Expense.objects.create(date=date, category=category, note=note, amount=amount)
            month = next_month(month)
