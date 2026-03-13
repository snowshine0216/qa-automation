"""
Tests for timezone configuration loading in CustomerDefectDBService.

Tests that the service correctly loads the timezone from customer_defect_config.yaml.
"""

import pytest
from unittest.mock import patch, MagicMock

from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import (
    CustomerDefectDBService
)
from qm_app.utils.timezone_utils import DEFAULT_TIMEZONE


class TestTimezoneConfigLoading:
    """Tests for loading timezone config in CustomerDefectDBService."""

    def test_loads_timezone_from_config(self):
        """
        GIVEN: customer_defect_config.yaml has timezone = "Asia/Shanghai"
        WHEN: Initializing CustomerDefectDBService
        THEN: Uses "Asia/Shanghai" timezone
        """
        # Create service
        db_service = CustomerDefectDBService()

        # Verify timezone is set
        assert hasattr(db_service, '_timezone')
        assert db_service._timezone == "Asia/Shanghai"

    def test_uses_default_timezone_if_not_configured(self):
        """
        GIVEN: Config doesn't have timezone set
        WHEN: Initializing CustomerDefectDBService
        THEN: Uses DEFAULT_TIMEZONE ("Asia/Shanghai")
        """
        # Mock the config loading to simulate missing timezone
        with patch.object(CustomerDefectDBService, '_load_timezone_from_config') as mock_load:
            mock_load.return_value = DEFAULT_TIMEZONE

            db_service = CustomerDefectDBService()

            assert db_service._timezone == DEFAULT_TIMEZONE

    def test_config_loading_error_uses_default(self):
        """
        GIVEN: Error loading configuration
        WHEN: Initializing CustomerDefectDBService
        THEN: Falls back to DEFAULT_TIMEZONE
        """
        # Mock the customer_defect_config module to raise an exception when from_default is called
        with patch(
            'qm_app.services.jira_service.customer_defect_service.customer_defect_config.CustomerDefectConfig'
        ) as mock_config:
            mock_config.from_default.side_effect = Exception("Config load error")

            # Should not raise, should use default
            db_service = CustomerDefectDBService()

            # Verify it falls back gracefully
            assert hasattr(db_service, '_timezone')
            assert db_service._timezone == DEFAULT_TIMEZONE
