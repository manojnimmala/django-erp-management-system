from django.contrib.auth.models import User
from django.urls import reverse

from inventory.tests import StockTestCase

from .models import Purchase, Supplier


class PurchaseTests(StockTestCase):
    def buy(self, quantity, supplier='ABC Traders'):
        return self.client.post(reverse('add_purchase'), {
            'supplier': supplier, f'quantity_{self.pen.id}': quantity,
        })

    def test_purchase_increases_stock(self):
        response = self.buy(10)
        self.assertRedirects(response, reverse('purchase_detail', args=[Purchase.objects.get().id]))
        self.assertEqual(self.stock(), 60)

    def test_too_large_quantity_is_rejected(self):
        self.assertContains(self.buy(100_001), 'largest quantity')
        self.assertEqual(self.stock(), 50)

    def test_buying_price_is_saved(self):
        page = reverse('add_purchase')
        data = {'supplier': 'ABC', f'quantity_{self.pen.id}': 10, f'cost_{self.pen.id}': 6}
        self.client.post(page, data)
        self.pen.refresh_from_db()
        self.assertEqual(self.pen.cost, 6)
        self.assertEqual(Purchase.objects.get().items.get().subtotal, 60)
        # Without a price, the last one is used.
        self.buy(5)
        self.assertEqual(Purchase.objects.order_by('id').last().items.get().cost, 6)

    def test_wrong_buying_price_is_rejected(self):
        for cost in ['-1', 'abc', '1.5', '9' * 20]:
            response = self.client.post(reverse('add_purchase'), {
                'supplier': 'ABC', f'quantity_{self.pen.id}': 10, f'cost_{self.pen.id}': cost,
            })
            self.assertContains(response, 'whole rupees')
        self.assertEqual(self.stock(), 50)

    def test_supplier_is_needed(self):
        response = self.buy(10, supplier='')
        self.assertContains(response, 'This field is required')
        self.assertEqual(response.context['order'], {self.pen.id: 10})
        self.assertEqual(self.stock(), 50)

    def test_same_supplier_is_used_again(self):
        self.buy(1)
        self.buy(1, supplier='abc traders')
        self.assertEqual(Supplier.objects.count(), 1)

    def test_buy_now_link_only_fills_in_the_form(self):
        page = reverse('add_purchase')
        response = self.client.get(page, {f'quantity_{self.pen.id}': 12})
        self.assertEqual(response.context['order'], {self.pen.id: 12})
        self.assertEqual(self.client.get(page, {'quantity_1': 'abc'}).context['order'], {})
        self.assertFalse(Purchase.objects.exists())
        self.assertEqual(self.stock(), 50)

    def test_delete_purchase_reduces_stock(self):
        self.buy(10)
        self.client.post(reverse('delete_purchase', args=[Purchase.objects.get().id]))
        self.assertEqual(self.stock(), 50)
        self.assertFalse(Purchase.objects.exists())

    def test_stock_cannot_go_below_zero(self):
        self.buy(10)
        self.pen.quantity = 3
        self.pen.save()
        response = self.client.post(reverse('delete_purchase', args=[Purchase.objects.get().id]), follow=True)
        self.assertContains(response, 'already sold')
        self.assertEqual(self.stock(), 3)
        self.assertTrue(Purchase.objects.exists())

    def test_admin_panel_opens(self):
        self.client.force_login(User.objects.create_superuser('root'))
        for name in ['purchase_purchase', 'purchase_purchaseitem', 'purchase_supplier', 'sales_sale']:
            self.assertEqual(self.client.get(reverse(f'admin:{name}_changelist')).status_code, 200)
