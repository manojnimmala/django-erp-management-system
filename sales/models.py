from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from inventory.models import Product


class Sale(models.Model):
    class Payment(models.TextChoices):
        CASH = 'cash', 'Cash'
        UPI = 'upi', 'UPI'
        CARD = 'card', 'Card'

    date = models.DateField(auto_now_add=True)
    customer = models.CharField(max_length=100, blank=True)
    payment = models.CharField(max_length=10, choices=Payment, default=Payment.CASH)
    # The logged-in user who made the sale. The sale stays if the user is deleted.
    sold_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
    )

    def __str__(self):
        return f'Sale {self.id}'

    @property
    def number(self):
        return f'INV-{self.id:04d}'


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    # The price on the day of the sale. If the product price changes later,
    # old sales keep their correct total.
    price = models.BigIntegerField(validators=[MinValueValidator(0)])
    # What the shop had paid for one piece. Price minus cost is the profit.
    cost = models.BigIntegerField(default=0, validators=[MinValueValidator(0)])

    def __str__(self):
        return f'{self.product.name} - {self.quantity}'

    @property
    def subtotal(self):
        return self.price * self.quantity
