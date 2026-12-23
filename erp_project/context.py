from django.conf import settings

from inventory.forecast import products_to_buy

from .demo import DEMO_ACCOUNTS


def site(request):
    """Values that every page can use."""
    values = {
        'app_name': settings.APP_NAME,
        'demo_accounts': DEMO_ACCOUNTS if settings.DEMO_LOGIN else [],
    }
    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        values['products_to_buy'] = products_to_buy()
    return values
