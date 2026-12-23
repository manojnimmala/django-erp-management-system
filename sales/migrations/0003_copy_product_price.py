from django.db import migrations


def copy_price(apps, schema_editor):
    """Old sales did not save a price, so use the current product price."""
    SaleItem = apps.get_model('sales', 'SaleItem')
    for item in SaleItem.objects.select_related('product'):
        item.price = item.product.price
        item.save()


class Migration(migrations.Migration):

    dependencies = [
        ('sales', '0002_saleitem_price'),
    ]

    operations = [
        migrations.RunPython(copy_price, migrations.RunPython.noop),
    ]
