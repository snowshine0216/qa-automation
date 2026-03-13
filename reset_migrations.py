#!/usr/bin/env python
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.db import connection

def reset_migrations():
    print("Resetting Django migrations for qm_app...")
    
    with connection.cursor() as cursor:
        try:
            # Delete all migration records for the qm_app app
            cursor.execute("DELETE FROM django_migrations WHERE app = 'qm_app'")
            print("Migration records cleared successfully.")
        except Exception as e:
            print(f"Error clearing migration records: {str(e)}")
    
    print("Migration reset completed!")

if __name__ == "__main__":
    reset_migrations() 