"""Small helpers for pages that show one month."""
from datetime import date, timedelta

from django.utils import timezone


def this_month():
    return timezone.localdate().replace(day=1)


def read_month(text):
    """Turn 2026-12 into the first day of that month. Wrong or future months give this month."""
    try:
        year, month = text.split('-')
        chosen = date(int(year), int(month), 1)
    except (AttributeError, OverflowError, ValueError):
        return this_month()
    return chosen if date(2000, 1, 1) <= chosen <= this_month() else this_month()


def next_month(month):
    return (month + timedelta(days=32)).replace(day=1)


def month_before(month):
    return (month - timedelta(days=1)).replace(day=1)


def last_day(month):
    return next_month(month) - timedelta(days=1)


def month_links(month):
    """The month and its neighbours, for the arrows at the top of a page."""
    return {
        'month': month,
        'previous': month_before(month),
        'next': next_month(month) if month < this_month() else None,
    }
