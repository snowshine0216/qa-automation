#!/usr/bin/env python
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from django.db import connection

def drop_tables():
    print("Starting to drop ABA tables...")
    
    tables = [
        'qm_app_aba_testresult',
        'qm_app_aba_buildresult',
    ]
    
    with connection.cursor() as cursor:
        for table in tables:
            try:
                print(f"Dropping table {table}...")
                cursor.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
                print(f"Table {table} dropped successfully.")
            except Exception as e:
                print(f"Error dropping table {table}: {str(e)}")
    
    print("Table drop completed!")

if __name__ == "__main__":
    drop_tables() 