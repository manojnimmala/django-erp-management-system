from datetime import timedelta

from django.db.models import Count, F, Sum
from django.shortcuts import render
from django.utils import timezone

from assistant.views import SUGGESTIONS
from inventory.models import Product
from sales.models import Sale, SaleItem

PERIODS = [7, 14, 30]
SALE_VALUE = Sum(F('price') * F('quantity'))


def sales_by_day(first_day, days):
    """The sales value of each day, with 0 for days without sales."""
    last_day = first_day + timedelta(days=days - 1)
    rows = SaleItem.objects.filter(sale__date__range=(first_day, last_day)).values('sale__date').annotate(
        total=SALE_VALUE
    )
    totals = {row['sale__date']: row['total'] for row in rows}
    return [totals.get(first_day + timedelta(days=n), 0) for n in range(days)]


def change(now, before):
    """How much a number went up or down, in percent. None if there is nothing to compare."""
    return round((now - before) * 100 / before) if before else None


def home(request):
    days = int(request.GET['days']) if request.GET.get('days') in map(str, PERIODS) else 14
    today = timezone.localdate()
    first_day = today - timedelta(days=days - 1)
    earlier_day = first_day - timedelta(days=days)

    # This period, and the same number of days before it.
    now = sales_by_day(first_day, days)
    before = sales_by_day(earlier_day, days)
    bills = Sale.objects.filter(date__range=(first_day, today)).count()
    bills_before = Sale.objects.filter(date__gte=earlier_day, date__lt=first_day).count()
    average = sum(now) // bills if bills else 0
    average_before = sum(before) // bills_before if bills_before else 0

    top_products = list(
        Product.objects.filter(saleitem__sale__date__range=(first_day, today))
        .annotate(sold=Sum('saleitem__quantity'), earned=Sum(F('saleitem__price') * F('saleitem__quantity')))
        .order_by('-earned')[:5]
    )
    # Each payment type as a part of the ring. "start" is where its part begins.
    names = dict(Sale.Payment.choices)
    payments, start = [], 0
    for row in SaleItem.objects.filter(sale__date__range=(first_day, today)).values('sale__payment').annotate(
        total=SALE_VALUE
    ).order_by('-total'):
        percent = round(row['total'] * 100 / sum(now), 1) if sum(now) else 0
        payments.append({
            'type': row['sale__payment'], 'name': names[row['sale__payment']],
            'total': row['total'], 'percent': percent, 'start': round(start, 1),
        })
        start += percent

    return render(request, 'home.html', {
        'days': days,
        'periods': PERIODS,
        'sales_value': sum(now),
        'sales_change': change(sum(now), sum(before)),
        'bills': bills,
        'bills_change': change(bills, bills_before),
        'average': average,
        # Only admins see the profit.
        'profit': SaleItem.objects.filter(sale__date__range=(first_day, today)).aggregate(
            total=Sum((F('price') - F('cost')) * F('quantity'), default=0)
        )['total'] if request.user.is_staff else None,
        'average_change': change(average, average_before),
        'stock': Product.objects.aggregate(
            value=Sum(F('price') * F('quantity')), items=Sum('quantity'), products=Count('id'),
        ),
        'chart': [{
            'date': (first_day + timedelta(days=n)).strftime('%d %b'),
            'now': now[n],
            'before': before[n],
        } for n in range(days)],
        'top_products': top_products,
        'payments': payments,
        'suggestions': SUGGESTIONS[:3],
        'recent_sales': Sale.objects.annotate(
            total=Sum(F('items__price') * F('items__quantity'), default=0),
            quantity=Sum('items__quantity', default=0),
        ).order_by('-id')[:6],
    })
