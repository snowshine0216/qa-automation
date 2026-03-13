"""
Integration Tests for TeamsBaseService

Real integration tests that send actual messages to Microsoft Teams
via Power Automate webhooks. These tests use the ConfigurationService
to load the default webhook URL from teams_service.yaml.

IMPORTANT: These tests make real HTTP calls to Teams!
Only run these tests when you want to verify actual Teams integration.

Run with: pytest qm_app/services/teams_service/tests/test_teams_base_integration.py -v -s
Skip these tests by default: pytest -m "not integration"
"""

import pytest
import sys
import os
from datetime import datetime
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

# Configure Django before importing modules
import django

django.setup()

from qm_app.services.teams_service import TeamsBaseService
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock,
    FactSet,
    ActionOpenUrl,
)
from qm_app.services.configuration_service.configuration_service import ConfigurationService


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def reset_singleton():
    """Reset singleton state before and after each test."""
    TeamsBaseService._instances.clear()
    TeamsBaseService._initialized_flags.clear()
    yield
    TeamsBaseService._instances.clear()
    TeamsBaseService._initialized_flags.clear()


@pytest.fixture
def config_service():
    """Provide ConfigurationService instance."""
    return ConfigurationService()


@pytest.fixture
def default_webhook_url(config_service):
    """Load the default webhook URL from teams_service.yaml."""
    config = config_service.get_config("teams_service")
    if not config:
        pytest.skip("teams_service.yaml configuration not found")

    webhook_url = config.get("teams", {}).get("default_webhook_url")
    if not webhook_url:
        pytest.skip("No default_webhook_url configured in teams_service.yaml")

    return webhook_url


# =============================================================================
# Integration Tests - Real Teams Messages
# =============================================================================


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_simple_message_to_teams(reset_singleton, default_webhook_url):
    """
    Integration test: Send a simple text message to Teams using default webhook.

    This test:
    1. Loads the default webhook URL from teams_service.yaml via ConfigurationService
    2. Creates a TeamsBaseService instance
    3. Sends a simple text message to the configured Teams channel
    4. Verifies the message was sent successfully

    Prerequisites:
    - Valid webhook URL configured in config/teams_service.yaml
    - Network connectivity to Power Automate
    """
    # Arrange
    service = TeamsBaseService()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message = (
        f"🧪 **Integration Test - Simple Message**\n\n"
        f"This is a test message sent from the QM App integration test suite.\n\n"
        f"- Test: `test_send_simple_message_to_teams`\n"
        f"- Timestamp: {timestamp}\n"
        f"- Status: Testing webhook connectivity"
    )

    try:
        # Act
        result = await service.post_message(
            webhook_url=default_webhook_url,
            message=message,
        )

        # Assert
        assert result is True, "Expected message to be sent successfully"

        # Verify usage stats were updated
        stats = service.get_usage_stats()
        assert stats["operations_count"] >= 1
        assert stats["success_count"] >= 1

        print("\n✅ Simple message sent successfully to Teams!")
        print(f"   Webhook: {default_webhook_url[:80]}...")
        print(f"   Stats: {stats}")

    finally:
        service.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_send_adaptive_card_to_teams(reset_singleton, default_webhook_url):
    """
    Integration test: Send an Adaptive Card to Teams using default webhook.

    This test:
    1. Loads the default webhook URL from teams_service.yaml via ConfigurationService
    2. Creates a TeamsBaseService instance
    3. Builds an Adaptive Card with multiple elements (header, facts, action button)
    4. Sends the card to the configured Teams channel
    5. Verifies the card was sent successfully

    Prerequisites:
    - Valid webhook URL configured in config/teams_service.yaml
    - Network connectivity to Power Automate
    """
    # Arrange
    service = TeamsBaseService()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Build card body elements
    card_body = [
        # Header
        TextBlock("🧪 Integration Test - Adaptive Card")
        .bold()
        .large()
        .build(),

        # Subtitle with timestamp
        TextBlock(f"Generated at: {timestamp}")
        .accent()
        .build(),

        # Separator line using subtle text
        TextBlock("─" * 40)
        .subtle()
        .build(),

        # Facts section
        FactSet.from_dict({
            "Test Name": "test_send_adaptive_card_to_teams",
            "Source": "QM App Integration Tests",
            "Environment": "Development",
            "Status": "✅ Running",
        }).build(),

        # Additional info
        TextBlock("This Adaptive Card was sent from the QM App test suite to verify Teams integration.")
        .build(),
    ]

    # Build card actions
    card_actions = [
        ActionOpenUrl(
            title="📖 View Documentation",
            url="https://adaptivecards.io/explorer/"
        ).build(),
    ]

    try:
        # Act
        result = await service.post_adaptive_card(
            webhook_url=default_webhook_url,
            card_body=card_body,
            card_actions=card_actions,
        )

        # Assert
        assert result is True, "Expected Adaptive Card to be sent successfully"

        # Verify usage stats were updated
        stats = service.get_usage_stats()
        assert stats["operations_count"] >= 1
        assert stats["success_count"] >= 1

        print("\n✅ Adaptive Card sent successfully to Teams!")
        print(f"   Webhook: {default_webhook_url[:80]}...")
        print(f"   Stats: {stats}")

    finally:
        service.close()


# =============================================================================
# Utility function to run tests manually
# =============================================================================


if __name__ == "__main__":
    """Allow running tests directly for quick verification."""
    import asyncio

    async def run_integration_tests():
        print("=" * 60)
        print("Teams Integration Tests - Manual Run")
        print("=" * 60)

        # Load configuration
        config_service = ConfigurationService()
        config = config_service.get_config("teams_service")

        if not config:
            print("❌ Error: teams_service.yaml configuration not found")
            return

        webhook_url = config.get("teams", {}).get("default_webhook_url")
        if not webhook_url:
            print("❌ Error: No default_webhook_url configured")
            return

        print(f"📌 Using webhook URL: {webhook_url[:80]}...")
        print()

        # Reset singleton
        TeamsBaseService._instances.clear()
        TeamsBaseService._initialized_flags.clear()

        # Test 1: Simple message
        print("Test 1: Sending simple message...")
        try:
            service = TeamsBaseService()
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            result = await service.post_message(
                webhook_url=webhook_url,
                message=f"🧪 Manual Test - Simple Message\nTimestamp: {timestamp}",
            )
            print(f"   Result: {'✅ Success' if result else '❌ Failed'}")
            service.close()
        except Exception as e:
            print(f"   ❌ Error: {e}")

        # Reset singleton between tests
        TeamsBaseService._instances.clear()
        TeamsBaseService._initialized_flags.clear()

        # Test 2: Adaptive Card
        print("\nTest 2: Sending Adaptive Card...")
        try:
            service = TeamsBaseService()
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            result = await service.post_adaptive_card(
                webhook_url=webhook_url,
                card_body=[
                    TextBlock("🧪 Manual Test - Adaptive Card").bold().large().build(),
                    TextBlock(f"Timestamp: {timestamp}").subtle().build(),
                    FactSet.from_dict({
                        "Test": "Manual Run",
                        "Status": "✅ Running",
                    }).build(),
                ],
                card_actions=[
                    ActionOpenUrl("View Docs", "https://adaptivecards.io/").build(),
                ],
            )
            print(f"   Result: {'✅ Success' if result else '❌ Failed'}")
            service.close()
        except Exception as e:
            print(f"   ❌ Error: {e}")

        print()
        print("=" * 60)
        print("Integration tests complete!")

    asyncio.run(run_integration_tests())
