"""
Tests for Intent Classification Models.

File: qa_plan_service/tests/test_intent_models.py
Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

import pytest
from pydantic import ValidationError


class TestMaterialReference:
    """Tests for MaterialReference model."""

    def test_create_valid_material_reference(self):
        """IM-01: Create valid MaterialReference."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(
            type="confluence_url",
            url="https://company.atlassian.net/wiki/spaces/QA",
        )

        assert material.type == "confluence_url"
        assert material.url == "https://company.atlassian.net/wiki/spaces/QA"
        assert material.metadata == {}

    def test_create_material_with_metadata(self):
        """Create MaterialReference with metadata."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(
            type="jira_url",
            url="https://company.atlassian.net/browse/ABC-123",
            metadata={"issue_key": "ABC-123"},
        )

        assert material.metadata == {"issue_key": "ABC-123"}

    def test_invalid_url_format(self):
        """IM-11: Invalid URL format raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        with pytest.raises(ValidationError) as exc_info:
            MaterialReference(type="confluence_url", url="not-a-valid-url")

        assert "must start with http://" in str(exc_info.value)

    def test_invalid_url_ftp(self):
        """FTP URL raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        with pytest.raises(ValidationError):
            MaterialReference(type="external_url", url="ftp://files.example.com/")

    def test_is_confluence(self):
        """Test is_confluence helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="confluence_url", url="https://example.com")
        assert material.is_confluence() is True
        assert material.is_jira() is False

    def test_is_jira(self):
        """Test is_jira helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="jira_url", url="https://example.com")
        assert material.is_jira() is True
        assert material.is_confluence() is False

    def test_is_github(self):
        """Test is_github helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="github_pr", url="https://github.com/org/repo/pull/1")
        assert material.is_github() is True
        assert material.is_jira() is False

    def test_is_figma(self):
        """Test is_figma helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="figma_url", url="https://figma.com/file/abc")
        assert material.is_figma() is True
        assert material.is_confluence() is False

    def test_is_external(self):
        """Test is_external helper method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            MaterialReference,
        )

        material = MaterialReference(type="external_url", url="https://docs.python.org")
        assert material.is_external() is True
        assert material.is_confluence() is False


class TestQAPlanIntent:
    """Tests for QAPlanIntent model."""

    def test_create_valid_create_intent(self):
        """IM-02: Create valid QAPlanIntent with CREATE type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page"),
            ],
            focus_areas=["performance", "security"],
        )

        assert intent.intent_type == "CREATE_QA_PLAN"
        assert intent.is_valid_intent() is True
        assert intent.is_create_intent() is True
        assert len(intent.materials) == 1

    def test_create_edit_intent(self):
        """Create valid QAPlanIntent with EDIT type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(
            intent_type="EDIT_QA_PLAN",
            special_instructions="Update the security section",
        )

        assert intent.intent_type == "EDIT_QA_PLAN"
        assert intent.is_edit_intent() is True
        assert intent.is_create_intent() is False

    def test_create_update_intent(self):
        """Create valid QAPlanIntent with UPDATE_TO_CONFLUENCE type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="UPDATE_TO_CONFLUENCE",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page"),
            ],
        )

        assert intent.intent_type == "UPDATE_TO_CONFLUENCE"
        assert intent.is_update_intent() is True
        assert intent.is_valid_intent() is True

    def test_create_reject_intent_with_reason(self):
        """Create REJECT intent with required reason."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(
            intent_type="REJECT",
            reject_reason="Request is out of scope for QA plan generation.",
        )

        assert intent.intent_type == "REJECT"
        assert intent.is_valid_intent() is False
        assert intent.reject_reason is not None

    def test_reject_intent_without_reason_fails(self):
        """IM-12: REJECT intent without reject_reason raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        with pytest.raises(ValidationError) as exc_info:
            QAPlanIntent(intent_type="REJECT")

        assert "reject_reason is required" in str(exc_info.value)

    def test_invalid_intent_type(self):
        """IM-13: Invalid intent_type raises ValidationError."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        with pytest.raises(ValidationError):
            QAPlanIntent(intent_type="INVALID_TYPE")

    def test_get_materials_by_type(self):
        """IM-04: Filter materials by type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page1"),
                MaterialReference(type="jira_url", url="https://jira.example.com/ABC-123"),
                MaterialReference(type="confluence_url", url="https://wiki.example.com/page2"),
            ],
        )

        confluence_materials = intent.get_materials_by_type("confluence_url")
        assert len(confluence_materials) == 2

        jira_materials = intent.get_materials_by_type("jira_url")
        assert len(jira_materials) == 1

    def test_empty_materials_list(self):
        """IM-21: Intent with no materials."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(intent_type="CREATE_QA_PLAN")

        assert intent.has_materials() is False
        assert intent.material_count == 0

    def test_empty_focus_areas(self):
        """IM-22: Intent with no focus areas defaults to empty list."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(intent_type="CREATE_QA_PLAN")

        assert intent.focus_areas == []

    def test_material_type_counts(self):
        """IM-23: Count materials by type."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com/1"),
                MaterialReference(type="confluence_url", url="https://wiki.example.com/2"),
                MaterialReference(type="jira_url", url="https://jira.example.com/ABC-1"),
                MaterialReference(type="github_pr", url="https://github.com/org/repo/pull/1"),
            ],
        )

        counts = intent.material_type_counts
        assert counts["confluence_url"] == 2
        assert counts["jira_url"] == 1
        assert counts["github_pr"] == 1

    def test_intent_serialization(self):
        """IM-05: Serialize intent to JSON."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com"),
            ],
            focus_areas=["security"],
        )

        json_str = intent.model_dump_json()
        assert "CREATE_QA_PLAN" in json_str
        assert "confluence_url" in json_str

    def test_intent_deserialization(self):
        """IM-06: Deserialize from JSON."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        json_data = {
            "intent_type": "EDIT_QA_PLAN",
            "materials": [
                {"type": "jira_url", "url": "https://jira.example.com/ABC-123", "metadata": {}}
            ],
            "focus_areas": [],
        }

        intent = QAPlanIntent.model_validate(json_data)

        assert intent.intent_type == "EDIT_QA_PLAN"
        assert intent.is_edit_intent() is True
        assert len(intent.materials) == 1

    def test_get_urls_by_type(self):
        """Test URL getter methods."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com"),
                MaterialReference(type="github_pr", url="https://github.com/org/repo/pull/1"),
                MaterialReference(type="figma_url", url="https://figma.com/file/abc"),
            ],
        )

        assert intent.get_confluence_urls() == ["https://wiki.example.com"]
        assert intent.get_github_urls() == ["https://github.com/org/repo/pull/1"]
        assert intent.get_figma_urls() == ["https://figma.com/file/abc"]
        assert intent.get_jira_urls() == []

    def test_get_external_urls(self):
        """Test get_external_urls method."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="external_url", url="https://docs.python.org"),
                MaterialReference(type="external_url", url="https://stackoverflow.com"),
            ],
        )

        external_urls = intent.get_external_urls()
        assert len(external_urls) == 2
        assert "https://docs.python.org" in external_urls

    def test_has_materials_true(self):
        """has_materials returns True when materials present."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
            MaterialReference,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            materials=[
                MaterialReference(type="confluence_url", url="https://wiki.example.com"),
            ],
        )

        assert intent.has_materials() is True
        assert intent.material_count == 1

    def test_special_instructions(self):
        """Test special_instructions field."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(
            intent_type="CREATE_QA_PLAN",
            special_instructions="Focus on edge cases and error handling",
        )

        assert intent.special_instructions == "Focus on edge cases and error handling"

    def test_special_instructions_optional(self):
        """special_instructions is optional."""
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent = QAPlanIntent(intent_type="CREATE_QA_PLAN")

        assert intent.special_instructions is None
