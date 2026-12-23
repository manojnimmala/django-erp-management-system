"""The questions that the assistant can ask the database.

Every tool only reads. None of them can change or delete anything, and none of
them gives out salaries, email addresses or customer names.

A tool returns a table: a title, the column names and the rows. The AI reads the
table to write its answer, and the page shows the same table to the user.
"""
from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from inventory.forecast import forecast, products_to_buy
from inventory.models import Product
from sales.models import Sale, SaleItem

MOST_ROWS = 30
VALUE = Sum(F('price') * F('quantity'))


def table(title, columns, rows):
    return {'title': title, 'columns': columns, 'rows': rows[:MOST_ROWS]}


def last_days(days, longest=365):
    """The first and last day of a period that ends today."""
    try:
        days = max(1, min(int(days), longest))
    except (TypeError, ValueError):
        days = 7
    today = timezone.localdate()
    return days, today - timedelta(days=days - 1), today


def sales_summary(days=7):
    days, first, today = last_days(days)
    before = first - timedelta(days=days)
    rows = []
    for name, start, end in [
        (f'Last {days} days', first, today),
        (f'{days} days before that', before, first - timedelta(days=1)),
    ]:
        value = SaleItem.objects.filter(sale__date__range=(start, end)).aggregate(total=VALUE)['total'] or 0
        bills = Sale.objects.filter(date__range=(start, end)).count()
        rows.append([name, value, bills, value // bills if bills else 0])
    return table('Sales', ['Period', 'Sales in rupees', 'Bills', 'Average bill in rupees'], rows)


def product_sales(days=30, order='best'):
    days, first, today = last_days(days)
    in_period = Q(saleitem__sale__date__range=(first, today))
    products = Product.objects.annotate(
        sold=Sum('saleitem__quantity', filter=in_period, default=0),
        earned=Sum(F('saleitem__price') * F('saleitem__quantity'), filter=in_period, default=0),
    ).order_by('earned' if order == 'worst' else '-earned', 'name')[:10]
    title = f'{"Slowest" if order == "worst" else "Best"} products, last {days} days'
    return table(title, ['Product', 'Quantity sold', 'Sales in rupees'], [[p.name, p.sold, p.earned] for p in products])


def what_to_buy():
    rows = [[
        p.name, p.quantity, round(p.sold_per_day, 1),
        'Not selling' if p.days_left is None else p.days_left, p.to_buy,
    ] for p in products_to_buy()]
    return table('Products to buy', ['Product', 'In stock', 'Sold per day', 'Days left', 'Suggested quantity'], rows)


def find_stock(name=''):
    words = str(name or '').lower().split()
    rows = [
        [p.name, p.quantity, p.price, 'Not selling' if p.days_left is None else p.days_left]
        for p in forecast() if all(word in p.name.lower() for word in words)
    ]
    return table('Stock', ['Product', 'In stock', 'Price in rupees', 'Days left'], rows)


def payment_types(days=30):
    days, first, today = last_days(days)
    names = dict(Sale.Payment.choices)
    rows = Sale.objects.filter(date__range=(first, today)).values('payment').annotate(
        bills=Count('id', distinct=True), total=Sum(F('items__price') * F('items__quantity'), default=0),
    ).order_by('-total')
    return table(
        f'How customers paid, last {days} days', ['Paid by', 'Bills', 'Sales in rupees'],
        [[names.get(row['payment'], row['payment']), row['bills'], row['total']] for row in rows],
    )


FUNCTIONS = {
    'sales_summary': sales_summary,
    'product_sales': product_sales,
    'what_to_buy': what_to_buy,
    'find_stock': find_stock,
    'payment_types': payment_types,
}


def describe(name, description, /, **properties):
    """The description of a tool in the format that the AI service expects."""
    return {'type': 'function', 'function': {
        'name': name,
        'description': description,
        'parameters': {'type': 'object', 'properties': properties, 'required': []},
    }}


DAYS = {'type': 'integer', 'description': 'How many days back, counting today. 1 is today, 7 is a week.'}

DESCRIPTIONS = [
    describe('sales_summary', 'Total sales, number of bills and average bill for the last days, '
             'compared with the same number of days before.', days=DAYS),
    describe('product_sales', 'The ten best or slowest selling products.', days=DAYS,
             order={'type': 'string', 'enum': ['best', 'worst']}),
    describe('what_to_buy', 'Products that are low or will run out within 7 days, with a suggested quantity to buy.'),
    describe('find_stock', 'Stock, price and days left of products. Without a name it gives all products.',
             name={'type': 'string', 'description': 'A word from the product name, such as pen'}),
    describe('payment_types', 'Sales by cash, UPI and card.', days=DAYS),
]


def run(name, arguments):
    """Run one tool that the AI asked for. Unknown tools and arguments are refused."""
    function = FUNCTIONS.get(name)
    if function is None or not isinstance(arguments, dict):
        return None
    try:
        return function(**arguments)
    except TypeError:
        return None
