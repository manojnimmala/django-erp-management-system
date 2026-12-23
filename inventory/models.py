from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Products with this quantity or less are shown as "low stock".
LOW_STOCK_LIMIT = 5

# Limits that stop typing mistakes such as extra zeros.
MAX_PRICE = 10_000_000
MAX_QUANTITY = 100_000


# Each picture is a file in static/img/products/.
PICTURES = [(name, name.capitalize()) for name in (
    'box', 'laptop', 'monitor', 'keyboard', 'mouse', 'printer', 'phone', 'headphones',
    'speaker', 'camera', 'battery', 'plug', 'torch', 'bulb', 'chair', 'cabinet', 'bin',
    'backpack', 'notebook', 'books', 'pen', 'pencil', 'ruler', 'scissors', 'folder',
)]


class Product(models.Model):
    class Category(models.TextChoices):
        ELECTRONICS = 'electronics', 'Electronics'
        STATIONERY = 'stationery', 'Stationery'
        FURNITURE = 'furniture', 'Furniture'
        OTHER = 'other', 'Other'

    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=Category, default=Category.OTHER)
    picture = models.CharField(max_length=20, choices=PICTURES, default='box')
    # What the shop paid for one piece the last time. Every purchase updates it.
    cost = models.IntegerField(
        'buying price', default=0, validators=[MinValueValidator(0), MaxValueValidator(MAX_PRICE)],
    )
    price = models.IntegerField('selling price', validators=[MinValueValidator(0), MaxValueValidator(MAX_PRICE)])
    quantity = models.IntegerField(validators=[MinValueValidator(0)])

    def __str__(self):
        return self.name

    @property
    def stock_value(self):
        return self.price * self.quantity

    @property
    def is_low_stock(self):
        return self.quantity <= LOW_STOCK_LIMIT
