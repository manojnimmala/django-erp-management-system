from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from erp_project.decorators import admin_required
from inventory.models import Product
from inventory.orders import OrderError, lock_products, products_for_order_page, read_costs, read_order

from .forms import PurchaseForm
from .models import Purchase, PurchaseItem, Supplier


def purchase_list(request):
    purchases = Purchase.objects.select_related('supplier').annotate(
        total=Sum('items__quantity', default=0),
        cost=Sum(F('items__cost') * F('items__quantity'), default=0),
    ).order_by('-id')
    return render(request, 'purchase/list.html', {
        'page': Paginator(purchases, 12).get_page(request.GET.get('page')),
    })


# atomic: the purchase and the stock are saved together, or not at all.
@transaction.atomic
def save_purchase(supplier_name, order, costs):
    products = lock_products(order)

    # Use the saved supplier if there is one, otherwise create it.
    supplier = Supplier.objects.filter(name__iexact=supplier_name).first()
    if supplier is None:
        supplier = Supplier.objects.create(name=supplier_name)
    purchase = Purchase.objects.create(supplier=supplier)

    for product in products:
        product.quantity += order[product.id]
        product.cost = costs.get(product.id, product.cost)
        product.save()
        PurchaseItem.objects.create(
            purchase=purchase, product=product, quantity=order[product.id], cost=product.cost,
        )
    return purchase


def add_purchase(request):
    form = PurchaseForm(request.POST or None)
    order, costs, error = {}, {}, ''

    if request.method == 'POST':
        try:
            order = read_order(request.POST)
            costs = read_costs(request.POST, order)
            if form.is_valid():
                purchase = save_purchase(form.cleaned_data['supplier'], order, costs)
                messages.success(request, 'Purchase saved and stock updated.')
                return redirect('purchase_detail', id=purchase.id)
        except OrderError as problem:
            error = str(problem)

    elif request.GET:
        # "Buy now" on the dashboard opens this page with the product already chosen.
        try:
            order = read_order(request.GET)
        except OrderError:
            order = {}

    return render(request, 'purchase/new.html', {
        'form': form,
        'products': products_for_order_page(),
        'categories': Product.Category.choices,
        'suppliers': Supplier.objects.order_by('name'),
        'order': order,
        'costs': costs,
        'error': error,
    })


def purchase_detail(request, id):
    purchase = get_object_or_404(Purchase.objects.select_related('supplier'), id=id)
    items = purchase.items.select_related('product')
    return render(request, 'purchase/detail.html', {
        'purchase': purchase,
        'items': items,
        'quantity': sum(item.quantity for item in items),
        'total': sum(item.subtotal for item in items),
    })


@admin_required
@require_POST
def delete_purchase(request, id):
    purchase = get_object_or_404(Purchase, id=id)
    try:
        with transaction.atomic():
            for item in purchase.items.order_by('product_id'):
                product = Product.objects.select_for_update().get(id=item.product_id)
                if product.quantity < item.quantity:
                    raise OrderError(f'Cannot delete: some of the purchased {product.name} is already sold.')
                product.quantity -= item.quantity
                product.save()
            purchase.delete()
        messages.success(request, 'Purchase deleted and stock reduced.')
    except OrderError as problem:
        messages.error(request, str(problem))
    return redirect('purchase_list')
