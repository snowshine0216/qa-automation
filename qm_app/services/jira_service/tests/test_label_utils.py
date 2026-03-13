# qm_app/services/jira_service/tests/test_label_utils.py
"""
Unit tests for label utility functions.

Tests the parse_labels() and validate_single_label() functions used
for processing Jira labels.
"""
from qm_app.services.jira_service.utils.label_utils import (
    parse_labels,
    validate_single_label,
    validate_labels,
)


class TestParseLabels:
    """Tests for the parse_labels function."""

    def test_parse_single_label(self):
        """Test parsing a single label."""
        result = parse_labels('xuyin_q1_rca')
        assert result == ['xuyin_q1_rca']

    def test_parse_multiple_labels_comma_separated(self):
        """Test parsing multiple comma-separated labels."""
        result = parse_labels('xuyin_q1_rca, high_priority, q1_2026')
        assert result == ['xuyin_q1_rca', 'high_priority', 'q1_2026']

    def test_parse_labels_whitespace_trimmed(self):
        """Test that whitespace around labels is trimmed."""
        result = parse_labels('  label1  ,  label2  ,  label3  ')
        assert result == ['label1', 'label2', 'label3']

    def test_parse_labels_empty_labels_ignored(self):
        """Test that empty labels after split are ignored."""
        result = parse_labels('label1,,label2,,,label3')
        assert result == ['label1', 'label2', 'label3']

    def test_parse_labels_none_input(self):
        """Test parsing None returns empty list."""
        result = parse_labels(None)
        assert result == []

    def test_parse_labels_empty_string(self):
        """Test parsing empty string returns empty list."""
        result = parse_labels('')
        assert result == []

    def test_parse_labels_only_whitespace(self):
        """Test parsing only whitespace returns empty list."""
        result = parse_labels('   ')
        assert result == []

    def test_parse_labels_only_commas(self):
        """Test parsing only commas returns empty list."""
        result = parse_labels(',,,')
        assert result == []

    def test_parse_labels_with_hyphen(self):
        """Test parsing labels with hyphens."""
        result = parse_labels('rca-2026-q1, feature-xyz')
        assert result == ['rca-2026-q1', 'feature-xyz']

    def test_parse_labels_with_underscore(self):
        """Test parsing labels with underscores."""
        result = parse_labels('xuyin_q1_rca, test_label_123')
        assert result == ['xuyin_q1_rca', 'test_label_123']


class TestValidateSingleLabel:
    """Tests for the validate_single_label function."""

    def test_valid_alphanumeric_label(self):
        """Test valid alphanumeric label."""
        assert validate_single_label('label123') is True

    def test_valid_label_with_underscore(self):
        """Test valid label with underscore."""
        assert validate_single_label('xuyin_q1_rca') is True

    def test_valid_label_with_hyphen(self):
        """Test valid label with hyphen."""
        assert validate_single_label('rca-2026-q1') is True

    def test_valid_label_mixed_chars(self):
        """Test valid label with mixed valid characters."""
        assert validate_single_label('xuyin_q1-rca_2026') is True

    def test_invalid_label_with_space(self):
        """Test invalid label with space."""
        assert validate_single_label('my label') is False

    def test_invalid_label_with_special_chars(self):
        """Test invalid label with special characters."""
        assert validate_single_label('label@#$%') is False

    def test_invalid_label_with_at_symbol(self):
        """Test invalid label with @ symbol."""
        assert validate_single_label('label@test') is False

    def test_invalid_label_with_dot(self):
        """Test invalid label with dot."""
        assert validate_single_label('label.test') is False

    def test_valid_uppercase_label(self):
        """Test valid uppercase label."""
        assert validate_single_label('RCA_Q1_2026') is True

    def test_valid_single_char_label(self):
        """Test valid single character label."""
        assert validate_single_label('a') is True

    def test_invalid_empty_label(self):
        """Test invalid empty label."""
        assert validate_single_label('') is False


class TestValidateLabels:
    """Tests for the validate_labels function."""

    def test_all_valid_labels(self):
        """Test with all valid labels."""
        valid, invalid = validate_labels('label1, label2_test, label-3')
        assert valid == ['label1', 'label2_test', 'label-3']
        assert invalid == []

    def test_mixed_valid_invalid_labels(self):
        """Test with mixed valid and invalid labels."""
        valid, invalid = validate_labels('valid_label, my label with spaces, another-valid')
        assert valid == ['valid_label', 'another-valid']
        assert invalid == ['my label with spaces']

    def test_all_invalid_labels(self):
        """Test with all invalid labels."""
        valid, invalid = validate_labels('my label, @special, has.dot')
        assert valid == []
        assert invalid == ['my label', '@special', 'has.dot']

    def test_empty_string(self):
        """Test with empty string."""
        valid, invalid = validate_labels('')
        assert valid == []
        assert invalid == []

    def test_none_input(self):
        """Test with None input."""
        valid, invalid = validate_labels(None)
        assert valid == []
        assert invalid == []


class TestLabelsIntegration:
    """Integration tests for label parsing and validation workflow."""

    def test_full_parse_and_validate_workflow(self):
        """Test full workflow of parsing then validating labels."""
        input_labels = 'xuyin_q1_rca, high priority, valid-label, label@invalid'

        # Parse labels
        parsed = parse_labels(input_labels)
        assert len(parsed) == 4

        # Validate each label
        valid_labels = [label for label in parsed if validate_single_label(label)]
        invalid_labels = [label for label in parsed if not validate_single_label(label)]

        assert valid_labels == ['xuyin_q1_rca', 'valid-label']
        assert invalid_labels == ['high priority', 'label@invalid']

    def test_parse_and_validate_combined(self):
        """Test combined parse and validate function."""
        valid, invalid = validate_labels('  xuyin_q1_rca  ,  my label  ,  rca-2026  ')

        assert valid == ['xuyin_q1_rca', 'rca-2026']
        assert invalid == ['my label']
