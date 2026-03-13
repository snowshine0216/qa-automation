"""
Debug Playground for URL Validation Service.

Interactive testing sandbox for:
- URL extraction from messy user copy-pastes
- Whitelist validation testing
- Metadata extraction verification

Usage:
    cd qm_app/services/qa_service/qa_plan_service/tools
    python debug_playground_url_validation.py

Or from project root:
    source .venv/bin/activate
    python -m qm_app.services.qa_service.qa_plan_service.tools.debug_playground_url_validation
"""

from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    extract_urls_from_text,
    validate_url,
    extract_metadata,
    categorize_url_by_domain,
    MaterialType,
)


def demo_extract_urls_messy_input() -> None:
    """
    Test URL extraction with messy, real-world user inputs.

    Covers:
    - Mixed markdown formatting
    - Weird whitespace characters
    - Rich text artifacts
    - URLs embedded in sentences
    """
    test_cases = [
        # Standard markdown links
        "Check [this page](https://company.atlassian.net/wiki/spaces/QA/pages/123)",

        # Multiple URLs with line breaks
        """URLs to review:
        - https://jira.atlassian.net/browse/TEAM-456
        - https://github.com/org/repo/pull/99
        """,

        # URLs with trailing punctuation (common in emails)
        "Please see https://figma.com/file/abc123. Thanks!",

        # URLs embedded in parentheses
        "Reference (see https://docs.example.com/api for details).",

        # Rich text artifacts (copy from Slack/Teams)
        "From @john: check\u00a0https://company.atlassian.net/wiki/spaces/DEV/pages/789\u00a0asap",

        # URL with query params and fragments
        "https://figma.com/design/xyz/MyDesign?node-id=10:20&mode=design#comment-12345",
    ]

    print("=" * 60)
    print("URL EXTRACTION TEST CASES")
    print("=" * 60)

    for i, text in enumerate(test_cases, 1):
        urls = extract_urls_from_text(text)
        display_text = text[:60].replace('\n', ' ')
        print(f"\n[Test {i}] Input (first 60 chars): {display_text}...")
        print(f"  Extracted URLs: {urls}")


def demo_metadata_extraction() -> None:
    """
    Test metadata extraction from various URL types.
    """
    test_urls: list[tuple[str, MaterialType]] = [
        ("https://company.atlassian.net/wiki/spaces/QA/pages/12345/My-Page", "confluence_url"),
        ("https://jira.company.net/browse/PROJ-999", "jira_url"),
        ("https://github.com/tensorflow/tensorflow/pull/60123", "github_pr"),
        ("https://www.figma.com/file/aBcDeF123/Design?node-id=1:5", "figma_url"),
        ("https://docs.python.org/3/library/re.html", "external_url"),
    ]

    print("\n" + "=" * 60)
    print("METADATA EXTRACTION TEST")
    print("=" * 60)

    for url, material_type in test_urls:
        metadata = extract_metadata(url, material_type)
        display_url = url[:50] + "..." if len(url) > 50 else url
        print(f"\n[{material_type}] {display_url}")
        print(f"  Metadata: {metadata}")


def demo_url_categorization() -> None:
    """
    Test URL categorization for different URL types.
    """
    test_urls = [
        "https://company.atlassian.net/wiki/spaces/QA/pages/123",
        "https://company.atlassian.net/browse/ABC-123",
        "https://company.atlassian.net/issues/DEF-456",
        "https://github.com/org/repo/pull/99",
        "https://www.figma.com/file/abc123/Design",
        "https://figma.com/design/xyz/MyDesign",
        "https://docs.python.org/3/library/re.html",
    ]

    print("\n" + "=" * 60)
    print("URL CATEGORIZATION TEST")
    print("=" * 60)

    for url in test_urls:
        category = categorize_url_by_domain(url)
        display_url = url[:50] + "..." if len(url) > 50 else url
        print(f"\n  {display_url}")
        print(f"    -> {category}")


def demo_validation_pipeline() -> None:
    """
    Test full validation pipeline with sample whitelist.
    """
    whitelist = (
        "*.atlassian.net",
        "github.com",
        "*.figma.com",
        "figma.com",
    )

    test_urls = [
        "https://company.atlassian.net/wiki/spaces/QA/pages/111",
        "https://github.com/org/repo/pull/42",
        "https://figma.com/file/abc123/Design",
        "https://evil-site.com/malicious",
        "not-a-url",
    ]

    print("\n" + "=" * 60)
    print("VALIDATION PIPELINE TEST")
    print(f"Whitelist: {whitelist}")
    print("=" * 60)

    for url in test_urls:
        result = validate_url(url, whitelist)
        status = "✓ VALID" if result.is_valid else "✗ BLOCKED"
        display_url = url[:50] + "..." if len(url) > 50 else url
        print(f"\n{status}: {display_url}")
        if result.is_valid:
            print(f"  Type: {result.material_type}")
            print(f"  Metadata: {result.metadata}")
        else:
            print(f"  Reason: {result.rejection_reason}")


def interactive_mode() -> None:
    """
    Interactive mode for testing custom inputs.
    """
    print("\n" + "=" * 60)
    print("Interactive mode: Paste URLs or text below to test")
    print("Type 'quit' to exit")
    print("=" * 60)

    whitelist = ("*.atlassian.net", "github.com", "figma.com", "*.figma.com")

    while True:
        try:
            user_input = input("\n> ").strip()
            if user_input.lower() == "quit":
                break

            urls = extract_urls_from_text(user_input)
            if not urls:
                print("No URLs found in input.")
                continue

            for url in urls:
                result = validate_url(url, whitelist)
                print(f"\n  URL: {url}")
                print(f"  Valid: {result.is_valid}")
                print(f"  Type: {result.material_type}")
                print(f"  Metadata: {result.metadata}")
                if not result.is_valid:
                    print(f"  Rejection: {result.rejection_reason}")
        except EOFError:
            break
        except KeyboardInterrupt:
            break

    print("\nGoodbye!")


def main() -> None:
    """Main entry point for debug playground."""
    demo_extract_urls_messy_input()
    demo_url_categorization()
    demo_metadata_extraction()
    demo_validation_pipeline()

    # Comment out interactive mode for automated testing
    # interactive_mode()

    print("\n" + "=" * 60)
    print("All demos completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
