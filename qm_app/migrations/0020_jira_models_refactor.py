# Custom migration for Jira models refactoring
# Handles data conversion from integer to JSON fields

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


def convert_integer_to_json_list(apps, schema_editor):
    """
    Convert integer fields to JSON lists for existing data.
    This function handles the data migration safely.
    """
    JiraJobStatus = apps.get_model('qm_app', 'JiraJobStatus')

    # Update existing records to have empty lists for JSON fields
    for job in JiraJobStatus.objects.all():
        # Convert integer values to JSON lists (empty for now)
        job.total_items = []
        job.processed_items = []
        job.successful_items = []
        job.failed_items = []
        job.error_messages = []
        job.warning_messages = []

        # Set the new numeric fields based on existing data
        job.total_items_num = job.total_items if isinstance(job.total_items, int) else 0
        job.processed_items_num = job.processed_items if isinstance(job.processed_items, int) else 0
        job.successful_items_num = 0  # Will be calculated later
        job.failed_items_num = 0      # Will be calculated later

        job.save()


def reverse_convert_json_to_integer(apps, schema_editor):
    """
    Reverse conversion - not implemented as we don't need to go back
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('qm_app', '0019_jirafiltercriteria_jirajobstatus'),
    ]

    operations = [
        # Step 1: Add new fields first
        migrations.AddField(
            model_name='jirajobstatus',
            name='total_items_num',
            field=models.IntegerField(default=0, help_text='Total number of items to process, equals to the number of test sets that were found'),
        ),
        migrations.AddField(
            model_name='jirajobstatus',
            name='processed_items_num',
            field=models.IntegerField(default=0, help_text='Number of items completed, equals to the number of test sets that were created'),
        ),
        migrations.AddField(
            model_name='jirajobstatus',
            name='successful_items_num',
            field=models.IntegerField(default=0, help_text='Number of items that completed all stages successfully'),
        ),
        migrations.AddField(
            model_name='jirajobstatus',
            name='failed_items_num',
            field=models.IntegerField(default=0, help_text='Number of items that failed at any stage'),
        ),
        migrations.AddField(
            model_name='jirajobstatus',
            name='successful_items',
            field=models.JSONField(blank=True, default=list, help_text='Jira Keys that equals to the test sets that were created successfully (finished all stages)'),
        ),
        migrations.AddField(
            model_name='jirajobstatus',
            name='failed_items',
            field=models.JSONField(blank=True, default=list, help_text='Jira Keys that equals to the test sets that were created failed (failed at any stage)'),
        ),

        # Step 2: Create the new test set creation status model
        migrations.CreateModel(
            name='JiraTestSetCreationStatus',
            fields=[
                ('id', models.AutoField(primary_key=True, serialize=False)),
                ('test_set_key', models.CharField(help_text='Original test set key (e.g., BL-3154)', max_length=50)),
                ('new_test_set_key', models.CharField(blank=True, help_text='Newly created test set key', max_length=50, null=True)),
                ('overall_status', models.CharField(choices=[('success', 'Success'), ('failed', 'Failed'), ('partial_pass', 'Partial Pass')], help_text='Overall status of the test set creation', max_length=20)),
                ('progress_percentage', models.IntegerField(default=0, help_text='Progress percentage (0-100)')),
                ('create_test_set_status', models.CharField(choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed'), ('skipped', 'Skipped')], default='pending', help_text='Status of test set creation stage', max_length=20)),
                ('create_test_set_error', models.TextField(blank=True, help_text='Error message if create_test_set failed', null=True)),
                ('update_story_points_status', models.CharField(choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed'),
                 ('skipped', 'Skipped')], default='pending', help_text='Status of story points update stage', max_length=20)),
                ('update_story_points_error', models.TextField(blank=True, help_text='Error message if update_story_points failed', null=True)),
                ('create_sub_tasks_status', models.CharField(choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed'), ('skipped', 'Skipped')], default='pending', help_text='Status of sub tasks creation stage', max_length=20)),
                ('create_sub_tasks_error', models.TextField(blank=True, help_text='Error message if create_sub_tasks failed', null=True)),
                ('create_links_status', models.CharField(choices=[('pending', 'Pending'), ('success', 'Success'), ('failed', 'Failed'), ('skipped', 'Skipped')], default='pending', help_text='Status of links creation stage', max_length=20)),
                ('create_links_error', models.TextField(blank=True, help_text='Error message if create_links failed', null=True)),
                ('created_at', models.DateTimeField(default=django.utils.timezone.now, help_text='When the test set creation was started')),
                ('updated_at', models.DateTimeField(auto_now=True, help_text='When the test set creation was last updated')),
                ('error_messages', models.JSONField(blank=True, default=list, help_text='List of error messages for this test set')),
                ('warning_messages', models.JSONField(blank=True, default=list, help_text='List of warning messages for this test set')),
            ],
            options={
                'verbose_name': 'Jira Test Set Creation Status',
                'verbose_name_plural': 'Jira Test Set Creation Statuses',
                'db_table': 'qm_app_jira_test_set_creation_status',
                'ordering': ['-created_at'],
            },
        ),

        # Step 3: Add foreign key to the new model
        migrations.AddField(
            model_name='jiratestsetcreationstatus',
            name='job',
            field=models.ForeignKey(help_text='Reference to the parent job', on_delete=django.db.models.deletion.CASCADE, related_name='test_set_creations', to='qm_app.jirajobstatus'),
        ),

        # Step 4: Convert existing data
        migrations.RunPython(
            convert_integer_to_json_list,
            reverse_convert_json_to_integer,
        ),

        # Step 5: Remove old fields and update existing ones
        migrations.RemoveField(
            model_name='jirajobstatus',
            name='created_items',
        ),

        # Step 6: Update field types and choices
        migrations.AlterField(
            model_name='jirajobstatus',
            name='status',
            field=models.CharField(choices=[('queued', 'Queued'), ('running', 'Running'), ('completed', 'Completed'), ('failed', 'Failed'), ('partial_pass', 'Partial Pass')], default='queued', help_text='Current status of the job', max_length=20),
        ),
        migrations.AlterField(
            model_name='jirajobstatus',
            name='error_messages',
            field=models.JSONField(blank=True, default=list, help_text='List of overall error messages'),
        ),
        migrations.AlterField(
            model_name='jirajobstatus',
            name='warning_messages',
            field=models.JSONField(blank=True, default=list, help_text='List of overall warning messages'),
        ),

        # Step 7: Rename tables
        migrations.AlterModelTable(
            name='jirafiltercriteria',
            table='qm_app_jira_filter_criteria',
        ),
        migrations.AlterModelTable(
            name='jirajobstatus',
            table='qm_app_jira_job_status',
        ),

        # Step 8: Add indexes
        migrations.AddIndex(
            model_name='jiratestsetcreationstatus',
            index=models.Index(fields=['job', 'overall_status'], name='qm_app_jira_job_id_b45618_idx'),
        ),
        migrations.AddIndex(
            model_name='jiratestsetcreationstatus',
            index=models.Index(fields=['test_set_key'], name='qm_app_jira_test_se_bf8f4b_idx'),
        ),
        migrations.AddIndex(
            model_name='jiratestsetcreationstatus',
            index=models.Index(fields=['overall_status'], name='qm_app_jira_overall_7bb0cb_idx'),
        ),
        migrations.AddIndex(
            model_name='jiratestsetcreationstatus',
            index=models.Index(fields=['created_at'], name='qm_app_jira_created_af62c1_idx'),
        ),

        # Step 9: Add unique constraint
        migrations.AlterUniqueTogether(
            name='jiratestsetcreationstatus',
            unique_together={('job', 'test_set_key')},
        ),
    ]
