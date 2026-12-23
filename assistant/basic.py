"""Simple answers without AI.

Used when there is no GROQ_API_KEY, or when the AI service does not answer.
It looks for known words in the question and picks one tool.
"""
import re

from . import tools


def words_to_days(question):
    if number := re.search(r'(\d{1,3})\s*day', question):
        return int(number[1])
    if 'today' in question:
        return 1
    return 30 if 'month' in question else 7


def rupees(amount):
    from erp_project.templatetags.ui import rupees as write
    return write(amount)


def answer(question):
    question = question.lower()
    days = words_to_days(question)

    def has(*words):
        return any(re.search(rf'\b{word}', question) for word in words)

    if has('buy', 'reorder', 'restock', 'order', 'run out', 'running out', 'low'):
        result = tools.what_to_buy()
        if not result['rows']:
            return 'Nothing needs buying now. Every product will last more than a week.', [result]
        first = result['rows'][0]
        count = len(result['rows'])
        return f'{count} product{"s need" if count > 1 else " needs"} buying. Start with {first[0]}: {first[1]} left, buy about {first[4]}.', [result]

    if has('paid', 'pay', 'upi', 'cash', 'card'):
        result = tools.payment_types(days)
        if not result['rows']:
            return 'There were no sales in this period.', [result]
        return f'Most money came by {result["rows"][0][0]}: {rupees(result["rows"][0][2])}.', [result]

    if has('best', 'top', 'most', 'popular', 'worst', 'slow', 'least'):
        worst = has('worst', 'slow', 'least')
        result = tools.product_sales(days, 'worst' if worst else 'best')
        if not result['rows']:
            return 'There are no products yet.', [result]
        first = result['rows'][0]
        return f'{first[0]} sold the {"least" if worst else "most"}: {rupees(first[2])} from {first[1]} sold.', [result]

    if has('sale', 'sell', 'sold', 'earn', 'business', 'revenue', 'bill'):
        result = tools.sales_summary(days)
        now, before = result['rows']
        return f'Sales were {rupees(now[1])} from {now[2]} bills. In the {days} days before, sales were {rupees(before[1])}.', [result]

    # A product name in the question, such as "how many pens are left?"
    everything = tools.find_stock()
    asked = {word.rstrip('s') for word in re.findall(r'[a-z]{3,}', question)}
    rows = [row for row in everything['rows'] if asked & {w.rstrip('s') for w in re.findall(r'[a-z]{3,}', row[0].lower())}]
    if rows:
        return ' '.join(f'{row[0]}: {row[1]} in stock.' for row in rows[:3]), [{**everything, 'rows': rows}]
    if has('stock', 'product', 'inventory'):
        return f'There are {len(everything["rows"])} products in this list.', [everything]
    return 'I can answer questions about sales, stock, best products, payments and what to buy.', []
