"""
Tests for Visual Diff Data Models

Tests for FeatureChangeContext and AnalysisRequest data models.
"""

import pytest
from unittest.mock import Mock, MagicMock
from qm_app.services.visual_diff.data_model import (
    FeatureChangeContext,
    AnalysisRequest,
)
from qm_app.services.prompt_templates.models import VisualDiffAnalysisMode


class TestFeatureChangeContext:
    """Tests for FeatureChangeContext dataclass."""

    def test_default_values(self):
        """Test default initialization."""
        ctx = FeatureChangeContext()
        assert ctx.change_description == ""
        assert ctx.reference_image_urls == []
        assert ctx.minio_object_keys == []

    def test_is_valid_with_description(self):
        """Test is_valid returns True when description provided."""
        ctx = FeatureChangeContext(change_description="Header redesign")
        assert ctx.is_valid() is True

    def test_is_valid_empty_description(self):
        """Test is_valid returns False for empty description."""
        ctx = FeatureChangeContext(change_description="   ")
        assert ctx.is_valid() is False

    def test_to_dict_includes_all_fields(self):
        """Test to_dict includes data URIs for API use."""
        ctx = FeatureChangeContext(
            change_description="New button style",
            reference_image_urls=["data:image/png;base64,abc"],
            minio_object_keys=["reference/sess123/img.png"]
        )
        result = ctx.to_dict()

        assert result['change_description'] == "New button style"
        assert result['reference_image_urls'] == ["data:image/png;base64,abc"]
        assert result['minio_object_keys'] == ["reference/sess123/img.png"]

    def test_to_db_dict_excludes_data_uris(self):
        """Test to_db_dict excludes large data URIs."""
        ctx = FeatureChangeContext(
            change_description="New button style",
            reference_image_urls=["data:image/png;base64,abc"],
            minio_object_keys=["reference/sess123/img.png"]
        )
        result = ctx.to_db_dict()

        assert 'reference_image_urls' not in result
        assert result['minio_object_keys'] == ["reference/sess123/img.png"]

    def test_from_dict(self):
        """Test creating from API request dict."""
        data = {
            'change_description': 'Test change',
            'reference_image_urls': ['data:uri1', 'data:uri2'],
            'minio_object_keys': ['key1', 'key2']
        }
        ctx = FeatureChangeContext.from_dict(data)

        assert ctx.change_description == 'Test change'
        assert len(ctx.reference_image_urls) == 2
        assert len(ctx.minio_object_keys) == 2

    def test_from_db_dict_empty_urls(self):
        """Test creating from DB record has empty reference_image_urls."""
        data = {
            'change_description': 'Test change',
            'minio_object_keys': ['key1', 'key2']
        }
        ctx = FeatureChangeContext.from_db_dict(data)

        assert ctx.reference_image_urls == []
        assert len(ctx.minio_object_keys) == 2

    def test_get_presigned_urls(self):
        """Test generating presigned URLs from MinIO keys."""
        ctx = FeatureChangeContext(
            minio_object_keys=['key1', 'key2']
        )
        mock_storage = Mock()
        mock_storage.get_presigned_url.side_effect = [
            'https://presigned1', 'https://presigned2'
        ]

        urls = ctx.get_presigned_urls(mock_storage)

        assert len(urls) == 2
        assert urls[0] == 'https://presigned1'


class TestAnalysisRequest:
    """Tests for AnalysisRequest dataclass."""

    def test_default_mode_is_standard(self):
        """Test default analysis mode is standard."""
        req = AnalysisRequest(jenkins_url="http://jenkins/job/test")
        assert req.analysis_mode == VisualDiffAnalysisMode.STANDARD

    def test_string_mode_converted_to_enum(self):
        """Test string analysis_mode is converted to enum."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode="regression"
        )
        assert req.analysis_mode == VisualDiffAnalysisMode.REGRESSION

    def test_to_dict_for_celery(self):
        """Test to_dict serializes for Celery task."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            analysis_mode=VisualDiffAnalysisMode.FEATURE_CHANGE,
            vision_model="gpt-4-vision",
            feature_context=FeatureChangeContext(
                change_description="Test",
                reference_image_urls=["data:uri"]
            )
        )
        result = req.to_dict()

        assert result['analysis_mode'] == 'feature_change'
        assert result['feature_context']['change_description'] == "Test"

    def test_to_db_dict_excludes_sensitive_data(self):
        """Test to_db_dict excludes credentials."""
        req = AnalysisRequest(
            jenkins_url="http://jenkins/job/test",
            username="user",
            api_token="secret"
        )
        result = req.to_db_dict()

        assert 'username' not in result
        assert 'api_token' not in result
