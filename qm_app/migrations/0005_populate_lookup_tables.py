from django.db import migrations


def populate_lookup_tables(apps, schema_editor):
    # Get the models
    LUResultCategory = apps.get_model('qm_app', 'LUResultCategory')
    LUResultFailureType = apps.get_model('qm_app', 'LUResultFailureType')

    # Initialize LUResultCategory
    categories = [
        {'category_id': 1, 'category_type': 'Product Defect'},
        {'category_id': 2, 'category_type': 'Automation Defect'},
        {'category_id': 3, 'category_type': 'Others'}
    ]

    for category in categories:
        LUResultCategory.objects.create(**category)

    # Initialize LUResultFailureType
    failure_types = [
        {'failure_id': 1, 'failure_type': 'Newly Occurred'},
        {'failure_id': 2, 'failure_type': 'Recurring'},
        {'failure_id': 0, 'failure_type': 'All'}
    ]

    for failure_type in failure_types:
        LUResultFailureType.objects.create(**failure_type)


def reverse_populate(apps, schema_editor):
    # Get the models
    LUResultCategory = apps.get_model('qm_app', 'LUResultCategory')
    LUResultFailureType = apps.get_model('qm_app', 'LUResultFailureType')

    # Delete all records
    LUResultCategory.objects.all().delete()
    LUResultFailureType.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('qm_app', '0004_luresultcategory_luresultfailuretype_and_more'),
    ]

    operations = [
        migrations.RunPython(populate_lookup_tables, reverse_populate),
    ]
