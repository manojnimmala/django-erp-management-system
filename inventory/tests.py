from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from purchase.models import Purchase, Supplier

from .models import PICTURES, Product


class StockTestCase(TestCase):
    """Common setup: an admin is logged in, and there are 50 pens at 10 rupees."""

    def setUp(self):
        self.client.force_login(User.objects.create_user('boss', is_staff=True))
        self.pen = Product.objects.create(name='Pen', price=10, quantity=50)

    def stock(self):
        self.pen.refresh_from_db()
        return self.pen.quantity


class ProductTests(StockTestCase):
    def test_negative_price_and_quantity_are_rejected(self):
        self.client.post(reverse('add_product'), {
            'name': 'Book', 'category': 'stationery', 'picture': 'books', 'cost': -1, 'price': -1, 'quantity': -1,
        })
        self.assertFalse(Product.objects.filter(name='Book').exists())

    def test_admin_can_add_a_product_with_a_picture(self):
        self.client.post(reverse('add_product'), {
            'name': 'Book', 'category': 'stationery', 'picture': 'books', 'cost': 12, 'price': 20, 'quantity': 8,
        })
        self.assertEqual(Product.objects.get(name='Book').picture, 'books')
        response = self.client.get(reverse('product_list'), {'category': 'stationery'})
        self.assertEqual([p.name for p in response.context['products']], ['Book'])

    def test_every_picture_has_a_file(self):
        for name, _ in PICTURES:
            self.assertIsNotNone(finders.find(f'img/products/{name}.webp'), name)

    def test_product_in_use_cannot_be_deleted(self):
        purchase = Purchase.objects.create(supplier=Supplier.objects.create(name='ABC'))
        purchase.items.create(product=self.pen, quantity=1)
        response = self.client.post(reverse('delete_product', args=[self.pen.id]), follow=True)
        self.assertContains(response, 'cannot be deleted')
        self.assertTrue(Product.objects.filter(id=self.pen.id).exists())

    def test_search_finds_products_by_name(self):
        Product.objects.create(name='Notebook', price=60, quantity=20)
        response = self.client.get(reverse('product_list'), {'q': 'note'})
        self.assertEqual([p.name for p in response.context['products']], ['Notebook'])

    def test_dashboard_shows_what_to_buy(self):
        self.pen.quantity = 2
        self.pen.save()
        response = self.client.get(reverse('home'))
        self.assertIn(self.pen, response.context['products_to_buy'])

    def test_dashboard_can_buy_all_low_products_at_once(self):
        self.pen.quantity = 0
        self.pen.save()
        lamp = Product.objects.create(name='Lamp', price=900, quantity=2)
        page = self.client.get(reverse('home'))
        self.assertContains(page, 'Pen: out of stock')
        self.assertContains(page, 'Buy all 2')
        self.assertContains(page, f'?quantity_{self.pen.id}=6&amp;quantity_{lamp.id}=4')
