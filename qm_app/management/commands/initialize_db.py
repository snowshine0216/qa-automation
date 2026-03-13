from qm_app.services.aba.sync_from_mysql import run_initial_sync
from qm_app.models import JenkinsServer
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.conf import settings
from django.core.cache import cache
from django.db import connections
import redis
import time
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()


class Command(BaseCommand):
    help = 'Initialize the database with Jenkins server information, ABA database tables, and create a superuser'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Initializing database...'))

        # Create superuser if it doesn't exist
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser(
                'admin', 'admin@example.com', 'admin')
            self.stdout.write(self.style.SUCCESS(
                'Created superuser: admin/admin'))

        # Create Jenkins servers from settings
        for server_type, config in settings.JENKINS_SERVERS.items():
            server, created = JenkinsServer.objects.update_or_create(
                server_type=server_type,
                defaults={
                    'url': config['url'],
                    'username': config['username'],
                    'password': config['password']
                }
            )
            if created:
                self.stdout.write(self.style.SUCCESS(
                    f"Created Jenkins server: {server.get_server_type_display()} - {server.url}"))
            else:
                self.stdout.write(self.style.SUCCESS(
                    f"Updated Jenkins server: {server.get_server_type_display()} - {server.url}"))

        # Initialize ABA database tables and data
        self.stdout.write(self.style.SUCCESS(
            'Setting up ABA database tables...'))
        try:
            # Check if tables exist
            with connections['default'].cursor() as cursor:
                cursor.execute("SELECT to_regclass('public.\"qm_app_aba_testresult\"')")
                test_result_exists = cursor.fetchone()[0] is not None
                
                cursor.execute("SELECT to_regclass('public.\"qm_app_aba_buildresult\"')")
                taba_exe_build_exists = cursor.fetchone()[0] is not None

            # Always apply migrations to ensure schema is up to date
            self.stdout.write(self.style.SUCCESS(
                'Applying migrations for ABA models...'))
            from django.core.management import call_command
            call_command('makemigrations', 'qm_app')
            call_command('migrate', 'qm_app')

            # Only do initial sync if tables didn't exist before
            if not test_result_exists or not taba_exe_build_exists:
                # Initial sync of data from SQL Server
                self.stdout.write(self.style.SUCCESS(
                    'Syncing data from SQL Server...'))
                run_initial_sync()
                self.stdout.write(self.style.SUCCESS(
                    'ABA database setup complete!'))
            else:
                self.stdout.write(self.style.SUCCESS(
                    'ABA database tables already exist.'))
                # Ask if user wants to resync the data
                user_input = input(
                    'Do you want to resync the data from SQL Server? (y/n): ')
                if user_input.lower() == 'y':
                    run_initial_sync()
                    self.stdout.write(self.style.SUCCESS(
                        'Data resync completed successfully!'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(
                f"Error setting up ABA database: {str(e)}"))
            self.stdout.write(self.style.WARNING(
                "The application will continue, but ABA data may not be available."))

        # Test Redis connection
        self.stdout.write(self.style.SUCCESS('Testing Redis connection...'))
        try:
            # Get Redis connection settings from Django settings
            redis_location = settings.CACHES['default']['LOCATION']
            redis_host = redis_location.replace('redis://', '').split(':')[0]
            redis_port = int(redis_location.replace(
                'redis://', '').split(':')[1].split('/')[0])

            # Connect to Redis
            r = redis.Redis(host=redis_host, port=redis_port)

            # Set a test value
            test_key = 'initialization_test'
            test_value = f'Initialization test at {time.time()}'
            r.set(test_key, test_value)

            # Get the test value using Django's cache framework
            cached_value = cache.get(test_key)

            if cached_value:
                self.stdout.write(self.style.SUCCESS(
                    f"Redis connection successful! Test value retrieved: {cached_value}"))
            else:
                self.stdout.write(self.style.WARNING(
                    "Redis connection test mixed results. Direct set worked, but Django cache get failed."))

            # Clean up the test key
            r.delete(test_key)

        except Exception as e:
            self.stdout.write(self.style.ERROR(
                f"Error connecting to Redis: {str(e)}"))
            self.stdout.write(self.style.WARNING(
                "The application will still run, but caching will not be available."))

        self.stdout.write(self.style.SUCCESS(
            'Database initialization complete!'))
