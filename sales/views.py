from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from erp_project.decorators import admin_required
from inventory.models import Product
from inventory.orders import OrderError, lock_products, products_for_order_page, read_order

from .forms import SaleForm
from .models import Sale, SaleItem


def sales_list(request):
    sales = Sale.objects.annotate(
        total=Sum(F('items__price') * F('items__quantity'), default=0),
        quantity=Sum('items__quantity', default=0),
    ).order_by('-id')
    payment = request.GET.get('payment', '')
    if payment in Sale.Payment.values:
        sales = sales.filter(payment=payment)
    return render(request, 'sales/list.html', {
        'page': Paginator(sales, 12).get_page(request.GET.get('page')),
        'payment': payment,
        'payments': Sale.Payment.choices,
    })


# atomic: the sale and the stock are saved together, or not at all.
@transaction.atomic
def save_sale(form, order, user):
    products = lock_products(order)

    sale = form.save(commit=False)
    sale.sold_by = user
    sale.save()

    for product in products:
        quantity = order[product.id]
        if product.quantity < quantity:
            raise OrderError(f'Not enough stock available. Only {product.quantity} x {product.name} left.')
        product.quantity -= quantity
        product.save()
        # The price comes from the database, never from the browser.
        SaleItem.objects.create(sale=sale, product=product, quantity=quantity, price=product.price, cost=product.cost)
    return sale


def add_sale(request):
    """The billing screen: choose products, then complete the sale."""
    form = SaleForm(request.POST or None)
    order, error = {}, ''

    if request.method == 'POST':
        try:
            order = read_order(request.POST)
            if form.is_valid():
                sale = save_sale(form, order, request.user)
                messages.success(request, 'Sale completed and stock updated.')
                return redirect('sale_detail', id=sale.id)
        except OrderError as problem:
            error = str(problem)

    return render(request, 'sales/new.html', {
        'form': form,
        'products': products_for_order_page(),
        'categories': Product.Category.choices,
        'order': order,
        'error': error,
    })


def sale_detail(request, id):
    """The bill for one sale."""
    sale = get_object_or_404(Sale.objects.select_related('sold_by'), id=id)
    items = sale.items.select_related('product')
    return render(request, 'sales/detail.html', {
        'sale': sale,
        'items': items,
        'total': sum(item.subtotal for item in items),
    })


@admin_required
@require_POST
def delete_sale(request, id):
    sale = get_object_or_404(Sale, id=id)
    with transaction.atomic():
        for item in sale.items.order_by('product_id'):
            product = Product.objects.select_for_update().get(id=item.product_id)
            product.quantity += item.quantity
            product.save()
        sale.delete()
    messages.success(request, 'Sale deleted and stock returned.')
    return redirect('sales_list')
