"""The profit and loss of one month.

    sales - cost of the products sold = gross profit
    gross profit - salaries - expenses = net profit

Salaries that are not paid yet are taken off too. If not, the profit of this
month would look too high until payday.

The cost of a product counts in the month when it is sold, not when it is bought.
Stock that is still on the shelf is not a loss.
"""
from django.db.models import F, Sum

from employees.models import SalaryPayment
from employees.payroll import salaries_to_pay
from erp_project.months import last_day
from sales.models import SaleItem

from .models import Expense


def month_report(month):
    days = (month, last_day(month))
    sold = SaleItem.objects.filter(sale__date__range=days)
    sales = sold.aggregate(total=Sum(F('price') * F('quantity'), default=0))['total']
    cost = sold.aggregate(total=Sum(F('cost') * F('quantity'), default=0))['total']
    salaries = SalaryPayment.objects.filter(month=month).aggregate(total=Sum('paid', default=0))['total']
    # Months without any sales are from before the shop used this app.
    unpaid = sum(row['paid'] for row in salaries_to_pay(month)) if sales else 0

    names = dict(Expense.Category.choices)
    expenses = [
        {'name': names[row['category']], 'amount': row['total']}
        for row in Expense.objects.filter(date__range=days).values('category').annotate(
            total=Sum('amount')
        ).order_by('-total')
    ]
    gross = sales - cost
    return {
        'month': month,
        'sales': sales,
        'cost': cost,
        'gross': gross,
        'salaries': salaries,
        'unpaid': unpaid,
        'expenses': expenses,
        'net': gross - salaries - unpaid - sum(expense['amount'] for expense in expenses),
        # Without a buying price the profit looks too high, so the page warns about it.
        'without_cost': sold.filter(cost=0).values('product').distinct().count(),
    }
