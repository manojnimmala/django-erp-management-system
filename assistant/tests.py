import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from employees.models import Employee
from inventory.forecast import forecast, products_to_buy
from inventory.models import Product
from inventory.tests import StockTestCase
from sales.models import Sale

from . import tools


def reply(text='', calls=()):
    """A message in the shape that Groq sends back."""
    message = SimpleNamespace(content=text, tool_calls=[
        SimpleNamespace(id=f'call{n}', function=SimpleNamespace(name=name, arguments=arguments))
        for n, (name, arguments) in enumerate(calls)
    ] or None)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class ShopTestCase(StockTestCase):
    """50 pens in stock, and 60 pens sold evenly in the last 30 days: 2 a day."""

    def setUp(self):
        super().setUp()
        cache.clear()
        today = timezone.localdate()
        for days_ago in range(30):
            sale = Sale.objects.create(customer='Secret Customer', payment='upi')
            Sale.objects.filter(id=sale.id).update(date=today - timedelta(days=days_ago))
            sale.items.create(product=self.pen, quantity=2, price=10)


class ForecastTests(ShopTestCase):
    def test_days_left_and_quantity_to_buy(self):
        pen = forecast()[0]
        self.assertEqual(pen.sold_per_day, 2)
        self.assertEqual(pen.days_left, 25)
        self.assertEqual(pen.to_buy, 10)  # 60 for the next 30 days, minus 50 in stock
        self.assertEqual(products_to_buy(), [])

    def test_most_urgent_first(self):
        Product.objects.filter(id=self.pen.id).update(quantity=13)  # 6 days left
        empty = Product.objects.create(name='Stapler', price=95, quantity=0)
        slow = Product.objects.create(name='Lamp', price=900, quantity=3)
        self.assertEqual(products_to_buy(), [empty, self.pen, slow])

    def test_shop_without_sales(self):
        Sale.objects.all().delete()
        self.assertIsNone(forecast()[0].days_left)


class ToolTests(ShopTestCase):
    def test_sales_summary(self):
        self.assertEqual(tools.sales_summary(7)['rows'], [['Last 7 days', 140, 7, 20], ['7 days before that', 140, 7, 20]])

    def test_payment_types(self):
        self.assertEqual(tools.payment_types(30)['rows'], [['UPI', 30, 600]])

    def test_wrong_calls_are_refused(self):
        self.assertIsNone(tools.run('delete_everything', {}))
        self.assertIsNone(tools.run('sales_summary', {'table': 'users'}))
        self.assertIsNone(tools.run('sales_summary', ['7']))
        for days in ['abc', None, -5, 10 ** 12]:
            self.assertEqual(len(tools.run('sales_summary', {'days': days})['rows']), 2)

    def test_every_tool_is_described_and_works(self):
        self.assertEqual({d['function']['name'] for d in tools.DESCRIPTIONS}, set(tools.FUNCTIONS))
        for name in tools.FUNCTIONS:
            self.assertTrue(tools.run(name, {})['columns'])

    def test_private_data_is_never_given_out(self):
        Employee.objects.create(name='Ravi', email='ravi@example.com', salary=98765)
        everything = json.dumps([tools.run(name, {}) for name in tools.FUNCTIONS])
        for secret in ['Secret Customer', 'Ravi', 'ravi@example.com', '98765', 'boss']:
            self.assertNotIn(secret, everything)


class ChatTests(ShopTestCase):
    def ask(self, question):
        return self.client.post(reverse('assistant_ask'), {'question': question})

    def test_ai_uses_a_tool_and_answers(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = [
            reply(calls=[('sales_summary', '{"days": 7}')]),
            reply('Sales were Rs 140.'),
        ]
        with patch('assistant.ai.make_client', return_value=client):
            result = self.ask('How were sales this week?').json()
        self.assertEqual(result['answer'], 'Sales were Rs 140.')
        self.assertTrue(result['ai'])
        self.assertEqual(result['tables'][0]['rows'][0][1], 140)
        # The second request contains the result of the tool.
        sent = client.chat.completions.create.call_args.kwargs['messages']
        self.assertEqual(sent[-1]['role'], 'tool')
        self.assertIn('140', sent[-1]['content'])

    def test_ai_that_never_stops_calling_tools(self):
        client = MagicMock()
        client.chat.completions.create.return_value = reply(calls=[('what_to_buy', 'not json'), ('hack', '{}')])
        with patch('assistant.ai.make_client', return_value=client):
            result = self.ask('What should I buy?').json()
        self.assertEqual(client.chat.completions.create.call_count, 3)
        self.assertFalse(result['ai'])

    def test_basic_answer_when_the_ai_fails(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = RuntimeError('no internet')
        with patch('assistant.ai.make_client', return_value=client), self.assertLogs('assistant.ai', 'ERROR'):
            result = self.ask('How were sales in the last 7 days?').json()
        self.assertFalse(result['ai'])
        self.assertIn('₹140', result['answer'])

    @override_settings(GROQ_API_KEY='')
    def test_basic_answers_without_a_key(self):
        for question, expected in [
            ('What should I buy this week?', 'Nothing needs buying'),
            ('Which products sell best this month?', 'Pen sold the most'),
            ('Do customers pay more by UPI or cash?', 'UPI'),
            ('How many pens are left?', 'Pen: 50 in stock'),
            ('Tell me a joke', 'I can answer questions about'),
        ]:
            self.assertIn(expected, self.ask(question).json()['answer'])

    @override_settings(GROQ_API_KEY='')
    def test_chat_is_remembered_and_cleared(self):
        self.ask('How many pens are left?')
        self.assertEqual(len(self.client.get(reverse('assistant')).context['chat']), 2)
        self.client.post(reverse('assistant_clear'))
        self.assertEqual(self.client.get(reverse('assistant')).context['chat'], [])

    @override_settings(GROQ_API_KEY='')
    def test_bad_questions_and_limit(self):
        self.assertEqual(self.ask('  ').status_code, 400)
        self.assertEqual(self.ask('a' * 301).status_code, 400)
        with patch('assistant.views.QUESTIONS_PER_HOUR', 2):
            self.assertEqual([self.ask('sales').status_code for _ in range(3)], [200, 200, 429])

    def test_login_is_needed(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('assistant')).status_code, 302)
        self.assertEqual(self.ask('sales').status_code, 302)

    @override_settings(GROQ_API_KEY='')
    def test_staff_can_use_it(self):
        self.client.force_login(User.objects.create_user('staff'))
        self.assertEqual(self.ask('sales').status_code, 200)

    @override_settings(GROQ_API_KEY='')
    def test_saved_history_reopen_and_delete(self):
        first = self.ask('How many pens are left?').json()
        conv_id = first['conversation_id']
        self.client.post(reverse('assistant_clear'))
        self.assertEqual(self.client.get(reverse('assistant')).context['chat'], [])

        reopened = self.client.get(reverse('assistant_conversation', args=[conv_id]))
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(len(reopened.context['chat']), 2)

        owner = User.objects.get(conversations__id=conv_id)
        other = User.objects.create_user('other')
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse('assistant_conversation', args=[conv_id])).status_code, 404)
        self.assertEqual(self.client.post(reverse('assistant_delete', args=[conv_id])).status_code, 404)

        self.client.force_login(owner)
        self.client.post(reverse('assistant_delete', args=[conv_id]))
        self.assertEqual(self.client.get(reverse('assistant')).context['history'].count(), 0)

    @override_settings(GROQ_API_KEY='')
    def test_wrong_chat_number_starts_a_new_chat(self):
        for number in ('abc', '-1', '999999', '9' * 40):
            reply = self.client.post(reverse('assistant_ask'), {'question': 'sales', 'conversation_id': number})
            self.assertEqual(reply.status_code, 200)

    @override_settings(GROQ_API_KEY='', DEMO_LOGIN=True)
    def test_visitors_of_one_demo_account_do_not_see_each_other(self):
        demo = User.objects.create_user('demo_admin')
        self.client.force_login(demo)
        chat = self.ask('How many pens are left?').json()['conversation_id']
        self.assertContains(self.client.get(reverse('assistant')), 'How many pens are left?')

        visitor = Client()
        visitor.force_login(demo)
        self.assertNotContains(visitor.get(reverse('assistant')), 'How many pens are left?')
        self.assertEqual(visitor.get(reverse('assistant_conversation', args=[chat])).status_code, 404)
        self.assertEqual(visitor.post(reverse('assistant_delete', args=[chat])).status_code, 404)
