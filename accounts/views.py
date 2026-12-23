from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from erp_project.decorators import admin_required
from erp_project.months import last_day, month_before, month_links, read_month

from .forms import ExpenseForm
from .models import Expense
from .report import month_report

MONTHS_IN_CHART = 5


@admin_required
def profit(request):
    month = read_month(request.GET.get('month'))
    report = month_report(month)

    history, earlier = [report], month
    for _ in range(MONTHS_IN_CHART - 1):
        earlier = month_before(earlier)
        history.append(month_report(earlier))
    highest = max(abs(one['net']) for one in history) or 1
    for one in history:
        one['width'] = round(abs(one['net']) * 100 / highest)

    return render(request, 'accounts/profit.html', {
        **month_links(month),
        'report': report,
        'history': history,
    })


@admin_required
def expenses(request):
    month = read_month(request.GET.get('month'))
    form = ExpenseForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        expense = form.save()
        messages.success(request, 'Expense added.')
        return redirect(f'{request.path}?month={expense.date:%Y-%m}')

    records = Expense.objects.filter(date__range=(month, last_day(month))).order_by('-date', '-id')
    return render(request, 'accounts/expenses.html', {
        **month_links(month),
        'form': form,
        'expenses': records,
        'total': records.aggregate(total=Sum('amount', default=0))['total'],
    })


@admin_required
@require_POST
def delete_expense(request, id):
    expense = get_object_or_404(Expense, id=id)
    month = expense.date
    expense.delete()
    messages.success(request, 'Expense deleted.')
    return redirect(f"{reverse('expenses')}?month={month:%Y-%m}")
