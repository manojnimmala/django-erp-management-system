from django.core.validators import MinValueValidator
from django.db import models

from inventory.models import Product


class Supplier(models.Model):
    name = models.CharField(max_length=100)
    contact = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.name


class Purchase(models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT)
    date = models.DateField(auto_now_add=True)

    def __str__(self):
        return f'Purchase {self.id} - {self.supplier.name}'


class PurchaseItem(models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    # The price paid for one piece in this purchase.
    cost = models.BigIntegerField(default=0, validators=[MinValueValidator(0)])

    def __str__(self):
        return f'{self.product.name} - {self.quantity}'

    @property
    def subtotal(self):
        return self.cost * self.quantity
