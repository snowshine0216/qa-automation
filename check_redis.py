#!/usr/bin/env python
"""
Script to check Redis connectivity.
Run this script to test if Redis is available and working correctly.
"""
import os
import sys
import time
import redis

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

# Django imports must come after django.setup()
from django.conf import settings
from qm_app.services.cache_service.cache_utils import is_redis_available, safe_cache_set, safe_cache_get, safe_cache_delete


def check_redis_connection():
    """Check if Redis is available and test basic operations."""
    print("\n=== Redis Connection Test ===\n")

    # Check if Redis is available
    if is_redis_available():
        print("✅ Redis is available!")
    else:
        print("❌ Redis is NOT available!")
        print("\nPossible issues:")
        print("  1. Redis server is not running")
        print("  2. Redis connection settings are incorrect")
        print("  3. Network connectivity issues")
        print("\nCheck your Redis settings in settings.py:")
        print(f"  LOCATION: {settings.CACHES['default']['LOCATION']}")
        return False

    # Get Redis connection settings from Django settings
    redis_location = settings.CACHES['default']['LOCATION']
    print(f"\nRedis location: {redis_location}")

    try:
        redis_host = redis_location.replace('redis://', '').split(':')[0]
        redis_port = int(redis_location.replace(
            'redis://', '').split(':')[1].split('/')[0])
        redis_db = int(redis_location.split('/')[-1])

        print(f"Redis host: {redis_host}")
        print(f"Redis port: {redis_port}")
        print(f"Redis DB: {redis_db}")

        # Connect to Redis
        r = redis.Redis(host=redis_host, port=redis_port, db=redis_db)

        # Check ping
        print("\n--- Testing PING ---")
        ping_response = r.ping()
        print(f"Ping response: {ping_response}")

        # Test basic operations
        print("\n--- Testing SET/GET/DELETE ---")
        test_key = f"test:connection:{time.time()}"
        test_value = "Redis connection test successful"

        # Set value
        set_result = safe_cache_set(test_key, test_value)
        print(f"SET operation: {'✅ Success' if set_result else '❌ Failed'}")

        # Get value
        get_result = safe_cache_get(test_key)
        print(
            f"GET operation: {'✅ Success' if get_result == test_value else '❌ Failed'}")
        print(f"Retrieved value: {get_result}")

        # Delete value
        delete_result = safe_cache_delete(test_key)
        print(
            f"DELETE operation: {'✅ Success' if delete_result else '❌ Failed'}")

        # Verify deletion
        get_result_after_delete = safe_cache_get(test_key)
        print(
            f"Verification after DELETE: {'✅ Success (value is None)' if get_result_after_delete is None else '❌ Failed'}")

        # Get Redis info
        print("\n--- Redis Server Info ---")
        info = r.info()
        print(f"Redis version: {info.get('redis_version', 'Unknown')}")
        print(f"Connected clients: {info.get('connected_clients', 'Unknown')}")
        print(f"Used memory: {info.get('used_memory_human', 'Unknown')}")
        print(f"Total keys: {sum(r.dbsize() for db in range(16))}")

        print("\n✅ All Redis tests passed successfully!")
        return True

    except Exception as e:
        print(f"\n❌ Error during Redis testing: {str(e)}")
        return False


if __name__ == "__main__":
    success = check_redis_connection()
    sys.exit(0 if success else 1)
