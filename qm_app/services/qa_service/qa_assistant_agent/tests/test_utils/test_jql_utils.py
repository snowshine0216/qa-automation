"""Tests for JQL utility functions."""

from qm_app.services.qa_service.qa_assistant_agent.utils.jql_utils import (
    build_jql_from_template,
)


class TestBuildJqlFromTemplate:
    """Test suite for build_jql_from_template function."""

    def test_simple_template_substitution(self):
        """Test basic placeholder substitution."""
        template = "status = Done AND resolved >= {resolved_start}"
        result = build_jql_from_template(template, "2025-12-01", "2025-12-07")

        assert result == "status = Done AND resolved >= 2025-12-01"

    def test_both_placeholders(self):
        """Test template with both start and end placeholders."""
        template = "resolved >= {resolved_start} AND resolved <= {resolved_end}"
        result = build_jql_from_template(template, "2025-12-01", "2025-12-07")

        assert result == "resolved >= 2025-12-01 AND resolved <= 2025-12-07"

    def test_multiline_template_normalization(self):
        """Test that newlines are replaced with spaces."""
        template = """status = Done
        AND type = Defect
        AND resolved >= {resolved_start}
        AND resolved <= {resolved_end}"""

        result = build_jql_from_template(template, "2025-12-01", "2025-12-07")

        # Should be single line
        assert "\n" not in result
        assert "status = Done" in result
        assert "type = Defect" in result
        assert "2025-12-01" in result
        assert "2025-12-07" in result

    def test_whitespace_trimming(self):
        """Test that leading/trailing whitespace is removed."""
        template = "  status = Done AND resolved >= {resolved_start}  "
        result = build_jql_from_template(template, "2025-12-01", "2025-12-07")

        # Should not have leading/trailing spaces
        assert not result.startswith(" ")
        assert not result.endswith(" ")

    def test_complex_jql_with_projects(self):
        """Test complex JQL with project list."""
        template = """
        status = Done
        AND type = Defect
        AND resolved >= {resolved_start} AND resolved <= {resolved_end}
        AND project IN ("BI-Framework CTC", "BI-Engine CTC")
        """

        result = build_jql_from_template(template, "2025-12-01", "2025-12-07")

        # Should be normalized
        assert "\n" not in result
        assert "2025-12-01" in result
        assert "2025-12-07" in result
        assert 'project IN ("BI-Framework CTC"' in result
