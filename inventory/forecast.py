"""Works out when each product will run out, from how fast it sells.

This is ordinary arithmetic, not AI:
    sold per day = sold in the last 30 days / 30
    days left    = stock / sold per day
"""
import math
from datetime import timedelta

from django.db.models import Min, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import LOW_STOCK_LIMIT, Product

PERIOD = 30      # look at the sales of the last 30 days
WARN_DAYS = 7    # warn when the stock lasts 7 days or less


def forecast():
    """All products, each with sold_per_day, days_left and to_buy."""
    today = timezone.localdate()
    first_sale = Product.objects.aggregate(day=Min('saleitem__sale__date'))['day']
    # A new shop has fewer than 30 days of sales. Use at least 7 days,
    # so that one busy first day does not give a wild result.
    days = min(PERIOD, max(WARN_DAYS, (today - first_sale).days + 1)) if first_sale else PERIOD

    products = Product.objects.annotate(sold=Coalesce(
        Sum('saleitem__quantity', filter=Q(saleitem__sale__date__gt=today - timedelta(days=days))), 0,
    )).order_by('name')

    result = []
    for product in products:
        product.sold_per_day = product.sold / days
        # None means that it did not sell, so there is nothing to work out.
        product.days_left = math.floor(product.quantity / product.sold_per_day) if product.sold else None
        # Buy enough for the next 30 days, and enough to be above the low stock limit.
        enough = max(math.ceil(product.sold_per_day * PERIOD), LOW_STOCK_LIMIT + 1)
        product.to_buy = max(0, enough - product.quantity)
        product.needs_buying = product.is_low_stock or (
            product.days_left is not None and product.days_left <= WARN_DAYS
        )
        result.append(product)
    return result


def products_to_buy():
    """Products that are low or will run out within a week, most urgent first."""
    urgent = [product for product in forecast() if product.needs_buying]
    return sorted(urgent, key=lambda product: (
        product.quantity > 0,
        product.days_left if product.days_left is not None else math.inf,
        product.quantity,
    ))
