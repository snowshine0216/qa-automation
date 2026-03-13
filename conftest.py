"""
Root pytest configuration.

Sets up Django environment before any tests run.
"""

import os
import django


# Configure Django before any imports
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
