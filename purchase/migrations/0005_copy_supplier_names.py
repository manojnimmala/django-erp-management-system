from django.db import migrations


def names_to_suppliers(apps, schema_editor):
    """Turn the supplier names typed in old purchases into Supplier records."""
    Purchase = apps.get_model('purchase', 'Purchase')
    Supplier = apps.get_model('purchase', 'Supplier')
    for purchase in Purchase.objects.all():
        name = purchase.supplier_name.strip() or 'Unknown'
        supplier = Supplier.objects.filter(name__iexact=name).first()
        if supplier is None:
            supplier = Supplier.objects.create(name=name)
        purchase.supplier = supplier
        purchase.save()


def suppliers_to_names(apps, schema_editor):
    Purchase = apps.get_model('purchase', 'Purchase')
    for purchase in Purchase.objects.select_related('supplier'):
        purchase.supplier_name = purchase.supplier.name
        purchase.save()


class Migration(migrations.Migration):

    dependencies = [
        ('purchase', '0004_add_supplier_link'),
    ]

    operations = [
        migrations.RunPython(names_to_suppliers, suppliers_to_names),
    ]
