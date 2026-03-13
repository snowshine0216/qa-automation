"""
Test Image Proxy View

Quick test to verify the image proxy functionality works correctly.
Run this after starting the Django server.
"""

import requests
from urllib.parse import quote

# Configuration
BASE_URL = "http://localhost:8000"
PROXY_ENDPOINT = f"{BASE_URL}/visual-diff/image-proxy/"

# Sample Jenkins image URL (replace with actual URL)
SAMPLE_IMAGE_URL = "http://tec-l-1081462.labs.microstrategy.com:8080/job/testGM.GM_T001_StaticRendering_RWD/317/HTML_20Report/failures/T002_GMstaticrendering_RWD/GM_Create.fail.png"

# Optional: Jenkins credentials
JENKINS_USERNAME = ""  # Leave empty if not needed
JENKINS_TOKEN = ""     # Leave empty if not needed


def test_image_proxy():
    """Test the image proxy endpoint"""
    print("=" * 80)
    print("Testing Image Proxy Endpoint")
    print("=" * 80)

    # Build the proxy URL
    encoded_url = quote(SAMPLE_IMAGE_URL, safe='')
    proxy_url = f"{PROXY_ENDPOINT}?url={encoded_url}"

    # Add credentials if provided
    if JENKINS_USERNAME and JENKINS_TOKEN:
        proxy_url += f"&username={quote(JENKINS_USERNAME, safe='')}&token={quote(JENKINS_TOKEN, safe='')}"
        print(f"\n✓ Using authentication: {JENKINS_USERNAME}")
    else:
        print("\n⚠ No authentication provided")

    print(f"\nOriginal Image URL:")
    print(f"  {SAMPLE_IMAGE_URL}")
    print(f"\nProxy URL:")
    print(f"  {proxy_url[:100]}...")

    # Test 1: OPTIONS request (CORS preflight)
    print("\n" + "-" * 80)
    print("Test 1: CORS Preflight (OPTIONS)")
    print("-" * 80)
    try:
        response = requests.options(proxy_url, timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"CORS Headers:")
        print(f"  Access-Control-Allow-Origin: {response.headers.get('Access-Control-Allow-Origin', 'NOT SET')}")
        print(f"  Access-Control-Allow-Methods: {response.headers.get('Access-Control-Allow-Methods', 'NOT SET')}")
        print(f"  Access-Control-Allow-Headers: {response.headers.get('Access-Control-Allow-Headers', 'NOT SET')}")

        if response.headers.get('Access-Control-Allow-Origin') == '*':
            print("✅ CORS preflight passed")
        else:
            print("❌ CORS preflight failed")
    except Exception as e:
        print(f"❌ Error: {e}")

    # Test 2: GET request (actual image fetch)
    print("\n" + "-" * 80)
    print("Test 2: Image Fetch (GET)")
    print("-" * 80)
    try:
        response = requests.get(proxy_url, timeout=30)
        print(f"Status Code: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', 'NOT SET')}")
        print(f"Content-Length: {len(response.content)} bytes")
        print(f"CORS Headers:")
        print(f"  Access-Control-Allow-Origin: {response.headers.get('Access-Control-Allow-Origin', 'NOT SET')}")
        print(f"Cache-Control: {response.headers.get('Cache-Control', 'NOT SET')}")

        if response.status_code == 200:
            # Check if it's an image
            content_type = response.headers.get('Content-Type', '')
            if content_type.startswith('image/'):
                print(f"✅ Image fetched successfully ({content_type})")

                # Optionally save the image
                save = input("\nSave image to test_image.png? (y/n): ").lower()
                if save == 'y':
                    with open('test_image.png', 'wb') as f:
                        f.write(response.content)
                    print("✅ Image saved to test_image.png")
            else:
                print(f"⚠ Content-Type is not an image: {content_type}")
        else:
            print(f"❌ Failed to fetch image: HTTP {response.status_code}")
            print(f"Response: {response.text[:500]}")
    except Exception as e:
        print(f"❌ Error: {e}")

    print("\n" + "=" * 80)
    print("Test Complete")
    print("=" * 80)


def test_direct_endpoint():
    """Test if the proxy endpoint is accessible"""
    print("\n" + "=" * 80)
    print("Testing Proxy Endpoint Availability")
    print("=" * 80)

    try:
        # Test without any parameters
        response = requests.get(PROXY_ENDPOINT, timeout=5)
        print(f"Status Code: {response.status_code}")

        if response.status_code == 400:
            print("✅ Endpoint is accessible (returns 400 for missing 'url' parameter)")
            try:
                data = response.json()
                print(f"Error message: {data.get('error', 'N/A')}")
            except:
                pass
        else:
            print(f"⚠ Unexpected status code: {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to server. Is it running?")
        print(f"   Expected URL: {BASE_URL}")
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    print("\n")
    print("█" * 80)
    print(" " * 25 + "IMAGE PROXY TEST SUITE")
    print("█" * 80)
    print(f"\nServer: {BASE_URL}")
    print(f"Endpoint: {PROXY_ENDPOINT}")

    # First check if endpoint is accessible
    test_direct_endpoint()

    # Ask user if they want to continue with image test
    print("\n")
    continue_test = input("Continue with full image proxy test? (y/n): ").lower()
    if continue_test == 'y':
        test_image_proxy()
    else:
        print("\nTest skipped.")

    print("\n" + "█" * 80)
    print(" " * 30 + "TEST COMPLETE")
    print("█" * 80 + "\n")
