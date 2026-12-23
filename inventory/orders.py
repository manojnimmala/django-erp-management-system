"""Shared by purchases and sales: reading the chosen products and locking them."""
from .models import MAX_PRICE, MAX_QUANTITY, Product


class OrderError(Exception):
    """The order cannot be saved. The message is shown to the user."""


def read_order(data):
    """Turn form fields such as quantity_7=3 into {7: 3}."""
    order = {}
    for field, value in data.items():
        if not field.startswith('quantity_'):
            continue
        product_id = field.removeprefix('quantity_')
        if not (product_id.isdecimal() and value.isdecimal() and len(product_id) < 19 and len(value) < 19):
            raise OrderError('Enter quantities as whole numbers.')
        quantity = int(value)
        if quantity > MAX_QUANTITY:
            raise OrderError(f'The largest quantity for one product is {MAX_QUANTITY}.')
        if quantity:
            order[int(product_id)] = quantity
    if not order:
        raise OrderError('Choose at least one product.')
    return order


def read_costs(data, order):
    """The buying price of each ordered product, from fields such as cost_7=120."""
    costs = {}
    for product_id in order:
        value = data.get(f'cost_{product_id}', '')
        if not value:
            continue  # the last buying price of the product is used
        if not value.isdecimal() or len(value) > 9 or int(value) > MAX_PRICE:
            raise OrderError('Enter buying prices as whole rupees.')
        costs[product_id] = int(value)
    return costs


def lock_products(order):
    """Load the ordered products and lock them until the transaction ends.

    The lock stops two people from selling the last item at the same time.
    """
    products = list(Product.objects.select_for_update().filter(id__in=order).order_by('id'))
    if len(products) != len(order):
        raise OrderError('One of the products no longer exists. Please choose again.')
    return products


def products_for_order_page():
    return Product.objects.order_by('category', 'name')
