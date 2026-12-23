from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Expense(models.Model):
    """Money the shop spent, other than buying products and paying salaries."""

    class Category(models.TextChoices):
        RENT = 'rent', 'Rent'
        ELECTRICITY = 'electricity', 'Electricity'
        INTERNET = 'internet', 'Phone and internet'
        TRANSPORT = 'transport', 'Transport'
        REPAIRS = 'repairs', 'Repairs'
        MARKETING = 'marketing', 'Marketing'
        OTHER = 'other', 'Other'

    date = models.DateField(default=timezone.localdate)
    category = models.CharField(max_length=20, choices=Category)
    note = models.CharField(max_length=200, blank=True)
    amount = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(100_000_000)])

    def __str__(self):
        return f'{self.get_category_display()} - {self.amount}'
