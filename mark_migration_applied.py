#!/usr/bin/env python
import os
import django
from django.utils import timezone

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.db import connection

def mark_migration_applied():
    print("Marking initial migration as applied...")
    
    with connection.cursor() as cursor:
        try:
            # Check if the migration record exists
            cursor.execute("SELECT * FROM django_migrations WHERE app = 'qm_app' AND name = '0001_initial'")
            exists = cursor.fetchone()
            
            if exists:
                print("Migration 0001_initial is already marked as applied.")
            else:
                # Insert a record to mark the migration as applied
                applied_time = timezone.now().isoformat()
                cursor.execute(
                    "INSERT INTO django_migrations (app, name, applied) VALUES (%s, %s, %s)",
                    ['qm_app', '0001_initial', applied_time]
                )
                print(f"Migration 0001_initial marked as applied at {applied_time}")
        except Exception as e:
            print(f"Error marking migration as applied: {str(e)}")
    
    print("Migration marking completed!")

if __name__ == "__main__":
    mark_migration_applied() 