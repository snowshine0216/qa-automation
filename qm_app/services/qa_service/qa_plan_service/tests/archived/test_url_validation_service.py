"""
Tests for URL Validation Service.

File: qa_plan_service/tests/test_url_validation_service.py
Design Reference: 1_1_1_2_URL_VALIDATION_INTENT_MODELS_TDD_DESIGN.md
"""

import pytest


class TestExtractDomain:
    """Tests for extract_domain function."""

    def test_extract_domain_valid_https(self):
        """UV-01: Extract domain from valid HTTPS URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("https://company.atlassian.net/wiki/spaces/QA")
        assert result == "company.atlassian.net"

    def test_extract_domain_valid_http(self):
        """Extract domain from HTTP URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("http://github.com/org/repo/pull/123")
        assert result == "github.com"

    def test_extract_domain_invalid_url(self):
        """UV-12: Extract from malformed URL returns None."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("not-a-url")
        assert result is None

    def test_extract_domain_empty_string(self):
        """Extract from empty string returns None."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("")
        assert result is None

    def test_extract_domain_with_port(self):
        """Extract domain from URL with port number."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_domain,
        )

        result = extract_domain("https://localhost:8080/api/v1")
        assert result == "localhost:8080"


class TestMatchDomainPattern:
    """Tests for match_domain_pattern function."""

    def test_wildcard_subdomain_match(self):
        """UV-24: Wildcard pattern matches subdomain."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("company.atlassian.net", "*.atlassian.net") is True

    def test_exact_match(self):
        """Exact domain matches exact pattern."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("github.com", "github.com") is True

    def test_case_insensitive_match(self):
        """Pattern matching is case insensitive."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("GITHUB.COM", "github.com") is True

    def test_no_match(self):
        """Non-matching domain returns False."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("evil.com", "*.atlassian.net") is False

    def test_wildcard_single_level(self):
        """Wildcard matches single level subdomain."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            match_domain_pattern,
        )

        assert match_domain_pattern("www.figma.com", "*.figma.com") is True


class TestIsDomainWhitelisted:
    """Tests for is_domain_whitelisted function."""

    def test_domain_in_whitelist(self):
        """Domain in whitelist returns True."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            is_domain_whitelisted,
        )

        whitelist = ("*.atlassian.net", "github.com", "figma.com")
        assert is_domain_whitelisted("company.atlassian.net", whitelist) is True

    def test_domain_not_in_whitelist(self):
        """Domain not in whitelist returns False."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            is_domain_whitelisted,
        )

        whitelist = ("*.atlassian.net",)
        assert is_domain_whitelisted("evil.com", whitelist) is False

    def test_empty_whitelist(self):
        """Empty whitelist blocks all domains."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            is_domain_whitelisted,
        )

        assert is_domain_whitelisted("github.com", ()) is False


class TestCategorizeUrl:
    """Tests for categorize_url_by_domain function."""

    def test_categorize_confluence_url(self):
        """UV-02: Confluence URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/wiki/spaces/QA/pages/123")
        assert result == "confluence_url"

    def test_categorize_jira_browse_url(self):
        """UV-03: Jira browse URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/browse/ABC-123")
        assert result == "jira_url"

    def test_categorize_jira_issues_url(self):
        """Jira issues URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://company.atlassian.net/issues/ABC-123")
        assert result == "jira_url"

    def test_categorize_github_pr_url(self):
        """UV-04: GitHub PR URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://github.com/org/repo/pull/123")
        assert result == "github_pr"

    def test_categorize_figma_url(self):
        """UV-05: Figma URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://www.figma.com/file/abc123/Design")
        assert result == "figma_url"

    def test_categorize_figma_design_url(self):
        """Figma design URL categorized correctly."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://figma.com/design/abc123/MyDesign")
        assert result == "figma_url"

    def test_categorize_external_url(self):
        """Unknown URL categorized as external."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            categorize_url_by_domain,
        )

        result = categorize_url_by_domain("https://docs.python.org/3/library/re.html")
        assert result == "external_url"


class TestExtractUrlsFromText:
    """Tests for extract_urls_from_text function."""

    def test_extract_single_url(self):
        """Extract single URL from text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("Check out https://github.com/org/repo")
        assert result == ["https://github.com/org/repo"]

    def test_extract_multiple_urls(self):
        """UV-06: Extract multiple URLs from text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = "See https://jira.com/browse/ABC-123 and https://figma.com/file/xyz"
        result = extract_urls_from_text(text)
        assert len(result) == 2
        assert "https://jira.com/browse/ABC-123" in result
        assert "https://figma.com/file/xyz" in result

    def test_extract_no_urls(self):
        """UV-14: Extract from text without URLs returns empty."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("No URLs here, just plain text.")
        assert result == []

    def test_extract_url_with_trailing_punctuation(self):
        """UV-22: Trailing punctuation stripped from URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        result = extract_urls_from_text("Visit https://example.com.")
        assert result == ["https://example.com"]

    def test_extract_deduplicated(self):
        """UV-23: Duplicate URLs deduplicated."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = "See https://example.com and also https://example.com again"
        result = extract_urls_from_text(text)
        assert result == ["https://example.com"]

    def test_extract_url_with_query_params(self):
        """UV-21: URL with query parameters correctly parsed."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = "Check https://figma.com/file/abc?node-id=1:2&mode=design"
        result = extract_urls_from_text(text)
        assert len(result) == 1
        assert "node-id=1:2" in result[0]

    def test_extract_urls_multiline(self):
        """Extract URLs from multiline text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text,
        )

        text = """URLs to review:
        - https://jira.atlassian.net/browse/TEAM-456
        - https://github.com/org/repo/pull/99
        """
        result = extract_urls_from_text(text)
        assert len(result) == 2


class TestValidateUrl:
    """Tests for validate_url function."""

    def test_validate_whitelisted_url(self):
        """Whitelisted URL validated successfully."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net", "github.com", "figma.com")
        result = validate_url("https://company.atlassian.net/wiki/page", whitelist)

        assert result.is_valid is True
        assert result.domain == "company.atlassian.net"
        assert result.material_type == "confluence_url"
        assert result.rejection_reason is None

    def test_validate_non_whitelisted_url(self):
        """UV-11: Non-whitelisted URL rejected."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url("https://evil.com/malicious", whitelist)

        assert result.is_valid is False
        assert result.domain == "evil.com"
        assert result.material_type is None
        assert "not in allowed whitelist" in result.rejection_reason

    def test_validate_invalid_url_format(self):
        """Invalid URL format rejected."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url("not-a-url", whitelist)

        assert result.is_valid is False
        assert "could not extract domain" in result.rejection_reason

    def test_validate_empty_url(self):
        """UV-13: Empty string URL rejected."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url("", whitelist)

        assert result.is_valid is False


class TestValidateUrls:
    """Tests for validate_urls function (batch validation)."""

    def test_validate_multiple_urls(self):
        """Validate multiple URLs at once."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_urls,
        )

        whitelist = ("*.atlassian.net", "github.com")
        urls = [
            "https://company.atlassian.net/wiki/page",
            "https://github.com/org/repo/pull/1",
            "https://evil.com/bad",
        ]

        results = validate_urls(urls, whitelist)

        assert len(results) == 3
        assert results[0].is_valid is True
        assert results[1].is_valid is True
        assert results[2].is_valid is False

    def test_validate_empty_list(self):
        """Validate empty URL list returns empty results."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_urls,
        )

        whitelist = ("*.atlassian.net",)
        results = validate_urls([], whitelist)

        assert results == []


class TestExtractMetadata:
    """Tests for extract_metadata function and helpers."""

    def test_extract_confluence_metadata(self):
        """UM-01: Extract Confluence space_key and page_id."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/wiki/spaces/QA/pages/12345/Page-Title",
            "confluence_url",
        )

        assert metadata["space_key"] == "QA"
        assert metadata["page_id"] == "12345"

    def test_extract_jira_metadata_browse(self):
        """UM-02: Extract Jira issue_key from /browse/ URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/browse/ABC-123",
            "jira_url",
        )

        assert metadata["issue_key"] == "ABC-123"

    def test_extract_jira_metadata_issues(self):
        """Extract Jira issue_key from /issues/ URL."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/issues/xyz-456",
            "jira_url",
        )

        # Should normalize to uppercase
        assert metadata["issue_key"] == "XYZ-456"

    def test_extract_github_pr_metadata(self):
        """UM-03: Extract GitHub PR owner, repo, and pr_number."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://github.com/myorg/myrepo/pull/42",
            "github_pr",
        )

        assert metadata["owner"] == "myorg"
        assert metadata["repo"] == "myrepo"
        assert metadata["pr_number"] == "42"

    def test_extract_figma_metadata_basic(self):
        """UM-04: Extract Figma file_key."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://www.figma.com/file/abc123XYZ/Design-System",
            "figma_url",
        )

        assert metadata["file_key"] == "abc123XYZ"

    def test_extract_figma_metadata_with_node_id(self):
        """UM-05: Extract Figma file_key and node-id query param."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://figma.com/design/abc123/MyDesign?node-id=1:2&mode=design",
            "figma_url",
        )

        assert metadata["file_key"] == "abc123"
        assert metadata["node_id"] == "1:2"

    def test_extract_external_url_empty_metadata(self):
        """UM-06: External URL returns empty metadata."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://docs.python.org/3/library/re.html",
            "external_url",
        )

        assert metadata == {}

    def test_validate_url_includes_metadata(self):
        """UM-07: validate_url result includes extracted metadata."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_url,
        )

        whitelist = ("*.atlassian.net",)
        result = validate_url(
            "https://company.atlassian.net/browse/TEST-999",
            whitelist,
        )

        assert result.is_valid is True
        assert result.metadata["issue_key"] == "TEST-999"

    def test_confluence_partial_metadata(self):
        """UM-08: Confluence URL with only space (no page_id)."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://company.atlassian.net/wiki/spaces/TEAM/overview",
            "confluence_url",
        )

        assert metadata["space_key"] == "TEAM"
        assert "page_id" not in metadata

    def test_figma_design_url_metadata(self):
        """Extract metadata from figma.com/design/ URL format."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://www.figma.com/design/XyZ123/My-Design?node-id=10:20",
            "figma_url",
        )

        assert metadata["file_key"] == "XyZ123"
        assert metadata["node_id"] == "10:20"

    def test_github_pr_metadata_no_match(self):
        """GitHub URL without /pull/ returns empty metadata."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        metadata = extract_metadata(
            "https://github.com/org/repo/issues/42",
            "github_pr",
        )

        assert metadata == {}


class TestInputLimits:
    """Tests for input size limits (IL-01 to IL-05)."""

    def test_input_within_limit(self):
        """IL-01: Input under limit extracted normally."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
        )

        text = "Check https://example.com for details."
        result = extract_urls_from_text_safe(text)

        assert result == ["https://example.com"]

    def test_input_exceeds_limit(self):
        """IL-02: Large input raises InputTooLargeError."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
            InputTooLargeError,
        )

        # Create 200KB of text
        large_text = "x" * (200 * 1024)

        with pytest.raises(InputTooLargeError) as exc_info:
            extract_urls_from_text_safe(large_text)

        assert exc_info.value.input_size == 200 * 1024
        assert exc_info.value.max_size == 100 * 1024

    def test_url_count_limit(self):
        """IL-03: URL count limited to max_urls."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
        )

        # Generate 100 unique URLs
        urls = [f"https://example.com/{i}" for i in range(100)]
        text = " ".join(urls)

        result = extract_urls_from_text_safe(text, max_urls=50)

        assert len(result) == 50
        assert result[0] == "https://example.com/0"
        assert result[49] == "https://example.com/49"

    def test_custom_limits(self):
        """IL-04: Custom limits override defaults."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
            InputTooLargeError,
        )

        # 10KB text should pass default but fail with 5KB limit
        text = "https://example.com " + "x" * (10 * 1024)

        # Default limit (100KB) - should pass
        result = extract_urls_from_text_safe(text)
        assert len(result) == 1

        # Custom limit (5KB) - should fail
        with pytest.raises(InputTooLargeError):
            extract_urls_from_text_safe(text, max_bytes=5 * 1024)

    def test_unicode_size_calculation(self):
        """IL-05: Size calculated correctly for unicode text."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_input_size,
            InputTooLargeError,
        )

        # Chinese characters: 3 bytes each in UTF-8
        # 10000 characters * 3 bytes = 30KB
        unicode_text = "中" * 10000

        # Should pass 50KB limit
        validate_input_size(unicode_text, max_bytes=50 * 1024)  # No error

        # Should fail 20KB limit
        with pytest.raises(InputTooLargeError):
            validate_input_size(unicode_text, max_bytes=20 * 1024)

    def test_validate_input_size_exact_boundary(self):
        """Test exact boundary condition for input size."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            validate_input_size,
            InputTooLargeError,
        )

        # Create text exactly at limit (100 bytes)
        text_at_limit = "x" * 100

        # Should pass at exactly the limit
        validate_input_size(text_at_limit, max_bytes=100)  # No error

        # Should fail at one byte over
        text_over_limit = "x" * 101
        with pytest.raises(InputTooLargeError):
            validate_input_size(text_over_limit, max_bytes=100)

    def test_input_too_large_error_message(self):
        """Test that InputTooLargeError provides informative message."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            InputTooLargeError,
        )

        error = InputTooLargeError(input_size=200_000, max_size=100_000)

        assert "200,000 bytes" in str(error)
        assert "100,000 bytes" in str(error)
        assert "97KB" in str(error)  # 100_000 // 1024 = 97

    def test_empty_input_within_limit(self):
        """Empty string should be within any limit."""
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_urls_from_text_safe,
        )

        result = extract_urls_from_text_safe("")
        assert result == []
