from django.contrib import messages
from django.db.models import F, ProtectedError, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from erp_project.decorators import admin_required

from .forms import ProductForm
from .models import Product


def product_list(request):
    products = Product.objects.order_by('name')
    search = request.GET.get('q', '').strip()
    category = request.GET.get('category', '')
    if search:
        products = products.filter(name__icontains=search)
    if category in Product.Category.values:
        products = products.filter(category=category)
    return render(request, 'inventory/list.html', {
        'products': products,
        'search': search,
        'category': category,
        'categories': Product.Category.choices,
        'stock_value': products.aggregate(
            total=Sum(F('price') * F('quantity'))
        )['total'] or 0,
    })


@admin_required
def add_product(request):
    form = ProductForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Product added.')
        return redirect('product_list')
    return render(request, 'inventory/form.html', {'form': form, 'title': 'Add product', 'button': 'Add product'})


@admin_required
def update_product(request, id):
    product = get_object_or_404(Product, id=id)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Product updated.')
        return redirect('product_list')
    return render(request, 'inventory/form.html', {'form': form, 'title': 'Edit product', 'button': 'Save changes'})


@admin_required
@require_POST
def delete_product(request, id):
    product = get_object_or_404(Product, id=id)
    try:
        product.delete()
        messages.success(request, 'Product deleted.')
    except ProtectedError:
        messages.error(request, 'This product is used in a purchase or sale, so it cannot be deleted.')
    return redirect('product_list')
