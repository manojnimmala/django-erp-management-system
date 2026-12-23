from django.contrib.auth.models import User
from django.urls import reverse

from inventory.models import Product
from inventory.tests import StockTestCase

from .models import Sale


class SaleTests(StockTestCase):
    def sell(self, quantities, **details):
        data = {f'quantity_{product.id}': quantity for product, quantity in quantities.items()}
        return self.client.post(reverse('add_sale'), {'customer': 'Asha', 'payment': 'upi', **data, **details})

    def test_sale_reduces_stock_and_opens_the_bill(self):
        response = self.sell({self.pen: 5})
        sale = Sale.objects.get()
        self.assertRedirects(response, reverse('sale_detail', args=[sale.id]))
        self.assertEqual(self.stock(), 45)

        bill = self.client.get(reverse('sale_detail', args=[sale.id]))
        self.assertEqual(bill.context['total'], 50)
        for text in ['INV-', 'Asha', 'UPI', 'boss']:
            self.assertContains(bill, text)

    def test_cannot_sell_more_than_stock(self):
        response = self.sell({self.pen: 999})
        self.assertContains(response, 'Not enough stock available')
        self.assertEqual(self.stock(), 50)
        self.assertFalse(Sale.objects.exists())

    def test_nothing_is_saved_if_one_product_is_short(self):
        book = Product.objects.create(name='Book', price=20, quantity=1)
        response = self.sell({self.pen: 5, book: 2})
        self.assertContains(response, 'Only 1 x Book left')
        self.assertEqual(self.stock(), 50)
        self.assertFalse(Sale.objects.exists())
        # The chosen quantities come back, so the user does not start again.
        self.assertEqual(response.context['order'], {self.pen.id: 5, book.id: 2})

    def test_wrong_quantities_are_rejected(self):
        for quantity in ['0', '-5', 'abc', '1.5', '', '9' * 25, '²']:
            response = self.sell({self.pen: quantity})
            self.assertEqual(response.status_code, 200, quantity)
        self.assertEqual(self.stock(), 50)
        self.assertFalse(Sale.objects.exists())

    def test_missing_product_is_rejected(self):
        response = self.client.post(reverse('add_sale'), {'payment': 'cash', 'quantity_9999': 1})
        self.assertContains(response, 'no longer exists')

    def test_price_comes_from_the_database(self):
        self.sell({self.pen: 1}, price=1, total=1)
        self.assertEqual(Sale.objects.get().items.get().price, 10)

    def test_very_large_sale_does_not_crash(self):
        gold = Product.objects.create(name='Gold', price=10_000_000, quantity=100_000)
        self.sell({gold: 100_000})
        for page in [reverse('sale_detail', args=[Sale.objects.get().id]), reverse('sales_list'), reverse('home')]:
            self.assertEqual(self.client.get(page).status_code, 200)

    def test_delete_sale_returns_stock(self):
        self.sell({self.pen: 5})
        self.client.post(reverse('delete_sale', args=[Sale.objects.get().id]))
        self.assertEqual(self.stock(), 50)
        self.assertFalse(Sale.objects.exists())

    def test_old_sale_keeps_its_price(self):
        self.sell({self.pen: 5})
        self.pen.refresh_from_db()
        self.pen.price = 100
        self.pen.save()
        bill = self.client.get(reverse('sale_detail', args=[Sale.objects.get().id]))
        self.assertEqual(bill.context['total'], 50)
        self.assertEqual(self.client.get(reverse('home')).context['sales_value'], 50)

    def test_list_can_be_filtered_by_payment(self):
        self.sell({self.pen: 1})
        self.sell({self.pen: 1}, payment='cash')
        page = self.client.get(reverse('sales_list'), {'payment': 'cash'}).context['page']
        self.assertEqual([sale.payment for sale in page], ['cash'])

    def test_staff_can_sell_but_not_delete(self):
        self.client.force_login(User.objects.create_user('staff'))
        self.sell({self.pen: 1})
        self.assertEqual(self.stock(), 49)
        self.assertEqual(self.client.post(reverse('delete_sale', args=[Sale.objects.get().id])).status_code, 403)
