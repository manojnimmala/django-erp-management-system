import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('purchase', '0005_copy_supplier_names'),
    ]

    operations = [
        migrations.AlterField(
            model_name='purchase',
            name='supplier',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='purchase.supplier'),
        ),
        # The default is only used if this migration is reversed.
        migrations.AlterField(
            model_name='purchase',
            name='supplier_name',
            field=models.CharField(default='', max_length=100),
        ),
        migrations.RemoveField(model_name='purchase', name='supplier_name'),
    ]
