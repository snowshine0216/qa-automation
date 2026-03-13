from qm_app.services.aba.sync_from_mysql import run_initial_sync
from django.core.management.base import BaseCommand
from django.db import connections
import os
import django
import logging

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Migrate and populate ABA models'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(
            'Starting ABA models migration...'))

        try:
            # Apply migrations for the new models
            from django.core.management import call_command

            # Check if migrations are already applied
            with connections['default'].cursor() as cursor:
                cursor.execute("SELECT to_regclass('public.\"qm_app_aba_testresult\"')")
                test_result_exists = cursor.fetchone()[0] is not None

                cursor.execute("SELECT to_regclass('public.\"qm_app_aba_buildresult\"')")
                taba_exe_build_exists = cursor.fetchone()[0] is not None

            # Always apply migrations to ensure schema is up to date
            self.stdout.write(self.style.SUCCESS(
                'Applying migrations for ABA models...'))

            # This will apply all migrations for the ABA models
            call_command('migrate', 'qm_app')

            # Only do initial sync if tables didn't exist before
            if not test_result_exists or not taba_exe_build_exists:
                self.stdout.write(self.style.SUCCESS(
                    'Syncing data from SQL Server...'))
                run_initial_sync()

                self.stdout.write(self.style.SUCCESS(
                    'ABA database setup complete!'))
            else:
                self.stdout.write(self.style.SUCCESS(
                    'ABA database tables already exist.'))

        except Exception as e:
            self.stdout.write(self.style.ERROR(
                f"Error in ABA migration: {str(e)}"))
            logger.error(f"Error in ABA migration: {str(e)}")
            raise

        self.stdout.write(self.style.SUCCESS(
            'ABA migration process completed!'))
