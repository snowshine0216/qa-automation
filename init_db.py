#!/usr/bin/env python

from django.conf import settings
from django.contrib.auth.models import User
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

# Import Django models after setting up Django
from qm_app.models import JenkinsServer


def initialize_database():
    """Initialize the database with Jenkins server information and create a superuser."""
    print("Initializing database...")

    # Create superuser if it doesn't exist
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser('admin', 'admin@example.com', 'admin')
        print("Created superuser: admin/admin")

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
            print(
                f"Created Jenkins server: {server.get_server_type_display()} - {server.url}")
        else:
            print(
                f"Updated Jenkins server: {server.get_server_type_display()} - {server.url}")

    print("Database initialization complete!")


if __name__ == '__main__':
    initialize_database()
