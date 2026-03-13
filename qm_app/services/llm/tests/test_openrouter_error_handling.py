"""
Test script to verify OpenRouter error handling for provider errors.

This script tests the new error detection mechanism that handles cases where
OpenRouter returns errors in the response object rather than raising exceptions.
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[4]
sys.path.append(str(project_root))

# Django setup
import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.llm.openrouter_service import OpenRouterService
from qm_app.services.llm.exceptions import (
    OpenRouterProviderError,
    OpenRouterRateLimitError,
    OpenRouterAPIError
)


def test_error_detection():
    """Test that the service properly detects and handles provider errors"""

    # Create a mock completion object with error
    class MockCompletion:
        def __init__(self):
            self.error = {
                'message': 'Provider returned error',
                'code': 400,
                'type': 'invalid_request_error',
                'metadata': {
                    'raw': '{"error":{"message":"Error","type":"invalid_request_error","param":null,"code":null}}',
                    'provider_name': 'Parasail'
                }
            }
            self.choices = None

    service = OpenRouterService()

    # Test error detection
    print("Testing error detection in _check_response_for_errors...")
    try:
        service._check_response_for_errors(MockCompletion())
        print("❌ FAILED: Expected OpenRouterProviderError to be raised")
    except OpenRouterProviderError as e:
        print(f"✅ PASSED: OpenRouterProviderError raised correctly")
        print(f"   Error message: {str(e)}")
    except Exception as e:
        print(f"❌ FAILED: Unexpected exception: {type(e).__name__}: {e}")

    # Test rate limit error detection
    print("\nTesting rate limit error detection...")

    class MockRateLimitCompletion:
        def __init__(self):
            self.error = {
                'message': 'Rate limit exceeded',
                'code': 429,
                'type': 'rate_limit_error',
                'metadata': {}
            }
            self.choices = None

    try:
        service._check_response_for_errors(MockRateLimitCompletion())
        print("❌ FAILED: Expected OpenRouterRateLimitError to be raised")
    except OpenRouterRateLimitError as e:
        print(f"✅ PASSED: OpenRouterRateLimitError raised correctly")
        print(f"   Error message: {str(e)}")
    except Exception as e:
        print(f"❌ FAILED: Unexpected exception: {type(e).__name__}: {e}")

    # Test successful response (no error)
    print("\nTesting successful response (no error)...")

    class MockSuccessCompletion:
        def __init__(self):
            self.error = None
            self.choices = [{"message": {"content": "Success"}}]

    try:
        service._check_response_for_errors(MockSuccessCompletion())
        print("✅ PASSED: No exception raised for successful response")
    except Exception as e:
        print(f"❌ FAILED: Unexpected exception for success case: {type(e).__name__}: {e}")


if __name__ == "__main__":
    print("=" * 80)
    print("OpenRouter Error Handling Test")
    print("=" * 80)
    test_error_detection()
    print("\n" + "=" * 80)
    print("Test completed!")
    print("=" * 80)
