"""
Tests for Phase 6: Report Generation

Tests cover:
- Sorting functions (get_priority_sort_key, get_risk_sort_key, sort_defects_by_priority_risk)
- Markdown escaping (escape_markdown_table_cell)
- Bullet rendering (render_list_as_bullets)
- Defect section rendering (render_defect_detail_section, render_category_section)
- Conditional output modes (flat vs categorized)
- File operations (generate_report_filename, write_report_to_file)
- Full phase integration (generate_report_phase)

Design Reference: docs/14_TDD_PHASE_6_REPORT_GENERATION.md - Section 6
"""

from datetime import datetime
from pathlib import Path

import pytest

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
    RiskAssessment,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    CategoryAnalysisResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsReportConfig,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.report_renderers.markdown_renderer import (
    get_priority_sort_key,
    get_risk_sort_key,
    sort_defects_by_priority_risk,
    escape_markdown_table_cell,
    render_list_as_bullets,
    render_defect_detail_section,
    render_category_section,
    render_feature_report_to_markdown,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_report import (
    generate_report_filename,
    resolve_output_path,
    write_report_to_file,
    generate_report_phase,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_defect_high_risk() -> DefectSummary:
    """High priority, high risk defect."""
    return DefectSummary(
        issue_key="BCDA-7991",
        issue_link="https://jira.example.com/browse/BCDA-7991",
        title="Duplicate page will show error",
        status="To Do",
        priority="High",
        assignee="developer@example.com",
        risk_level="HIGH",
        risk_reasoning="Crashes functionality with nested panels",
        issue_summary="JavaScript null reference error in page duplication",
        code_change_summary="PR adds panel duplication logic",
        areas_to_explore=["State cloning with nested panels", "Panel stack configurations"],
        test_suggestions=["Test page duplication with nested panels", "Verify property cloning"],
    )


@pytest.fixture
def sample_defect_medium_risk() -> DefectSummary:
    """Medium priority, medium risk defect."""
    return DefectSummary(
        issue_key="BCDA-7993",
        issue_link="https://jira.example.com/browse/BCDA-7993",
        title="Loading icon shows in consumption mode",
        status="To Do",
        priority="Medium",
        assignee="qa@example.com",
        risk_level="MEDIUM",
        risk_reasoning="Loading state handling differs based on context",
        issue_summary="UX inconsistency between modes",
        code_change_summary="No PRs linked",
        areas_to_explore=["Compare loading states authoring vs consumption"],
        test_suggestions=["Verify loading state consistency across modes"],
    )


@pytest.fixture
def sample_defect_low_risk() -> DefectSummary:
    """Low priority, low risk defect."""
    return DefectSummary(
        issue_key="BCDA-7994",
        issue_link="https://jira.example.com/browse/BCDA-7994",
        title="Minor UI alignment issue",
        status="In Progress",
        priority="Low",
        assignee="",
        risk_level="LOW",
        risk_reasoning="Cosmetic issue only",
        issue_summary="Pixel alignment in toolbar",
        code_change_summary="CSS adjustment",
        areas_to_explore=["Visual regression testing"],
        test_suggestions=["Check toolbar alignment"],
    )


@pytest.fixture
def sample_feature_report(
    sample_defect_high_risk: DefectSummary,
    sample_defect_medium_risk: DefectSummary,
) -> FeatureReport:
    """Sample FeatureReport for testing (flat mode)."""
    return FeatureReport(
        feature_id="BCDA-7522",
        feature_summary="Panel maximize feature for dashboards",
        current_status="In Progress",
        overall_risk=RiskAssessment(
            level="HIGH",
            reasoning="Systematic issues with state management",
        ),
        defects=[sample_defect_high_risk, sample_defect_medium_risk],
        categorized_defects=None,  # Flat mode
    )


@pytest.fixture
def sample_feature_report_categorized(
    sample_defect_high_risk: DefectSummary,
    sample_defect_medium_risk: DefectSummary,
) -> FeatureReport:
    """Sample FeatureReport for testing (categorized mode)."""
    category_1 = CategoryAnalysisResult(
        category_name="State Management",
        category_rationale="Issues related to state cloning and management",
        defects=[sample_defect_high_risk],
        category_risk_level="High",
        category_risk_rationale="Critical state management issues",
        category_summary="State management defects affecting panel duplication",
        key_testing_areas=["State cloning", "Panel stack operations"],
        high_risk_count=1,
        medium_risk_count=0,
        low_risk_count=0,
    )

    category_2 = CategoryAnalysisResult(
        category_name="UI/UX",
        category_rationale="Visual and user experience issues",
        defects=[sample_defect_medium_risk],
        category_risk_level="Medium",
        category_risk_rationale="UX inconsistency issues",
        category_summary="Loading state inconsistencies across modes",
        key_testing_areas=["Loading states", "Mode transitions"],
        high_risk_count=0,
        medium_risk_count=1,
        low_risk_count=0,
    )

    return FeatureReport(
        feature_id="BCDA-7522",
        feature_summary="Panel maximize feature for dashboards",
        current_status="In Progress",
        overall_risk=RiskAssessment(
            level="HIGH",
            reasoning="Systematic issues with state management",
        ),
        defects=[],  # Empty for categorized mode
        categorized_defects=[category_1, category_2],  # Categorized mode
    )


@pytest.fixture
def mock_report_config() -> QADefectsReportConfig:
    """Mock report configuration for testing."""
    return QADefectsReportConfig(
        output_format="markdown",
        output_directory="~/Downloads",
        include_risk_emoji=True,
        include_risk_matrix_table=True,
        include_grouped_recommendations=True,
        max_defects_in_flat_view=15,
        filename_prefix="qa_risk_report",
        include_timestamp_in_filename=True,
    )


# =============================================================================
# Test Classes: Sorting Functions
# =============================================================================


class TestPrioritySortKey:
    """Tests for get_priority_sort_key function."""

    def test_critical_is_first(self):
        assert get_priority_sort_key("Critical") == 1

    def test_highest_is_first(self):
        assert get_priority_sort_key("Highest") == 1

    def test_high_is_second(self):
        assert get_priority_sort_key("High") == 2

    def test_medium_is_third(self):
        assert get_priority_sort_key("Medium") == 3

    def test_normal_is_third(self):
        assert get_priority_sort_key("Normal") == 3

    def test_low_is_fourth(self):
        assert get_priority_sort_key("Low") == 4

    def test_lowest_is_fifth(self):
        assert get_priority_sort_key("Lowest") == 5

    def test_unknown_returns_99(self):
        assert get_priority_sort_key("Unknown") == 99


class TestRiskSortKey:
    """Tests for get_risk_sort_key function."""

    def test_high_is_first(self):
        # DefectSummary uses uppercase
        assert get_risk_sort_key("HIGH") == 1

    def test_medium_is_second(self):
        assert get_risk_sort_key("MEDIUM") == 2

    def test_low_is_third(self):
        assert get_risk_sort_key("LOW") == 3

    def test_unknown_returns_99(self):
        assert get_risk_sort_key("UNKNOWN") == 99

    def test_case_insensitive(self):
        """Risk sort key should be case-insensitive."""
        assert get_risk_sort_key("high") == 1
        assert get_risk_sort_key("Medium") == 2
        assert get_risk_sort_key("low") == 3


class TestSortDefects:
    """Tests for sort_defects_by_priority_risk function."""

    def test_empty_list_returns_empty(self):
        """NP-1: Empty list returns empty."""
        result = sort_defects_by_priority_risk([])
        assert result == []

    def test_single_item_unchanged(self, sample_defect_high_risk: DefectSummary):
        result = sort_defects_by_priority_risk([sample_defect_high_risk])
        assert len(result) == 1
        assert result[0].issue_key == sample_defect_high_risk.issue_key

    def test_sorts_by_priority_first(
        self,
        sample_defect_high_risk: DefectSummary,
        sample_defect_medium_risk: DefectSummary,
    ):
        """HP-1: Verify correct two-level sorting."""
        # Input: Medium first, High second
        defects = [sample_defect_medium_risk, sample_defect_high_risk]
        result = sort_defects_by_priority_risk(defects)

        # Expect: High first, Medium second
        assert result[0].priority == "High"
        assert result[1].priority == "Medium"

    def test_immutability(
        self,
        sample_defect_high_risk: DefectSummary,
        sample_defect_medium_risk: DefectSummary,
    ):
        """Sorting should not mutate the original list."""
        original = [sample_defect_medium_risk, sample_defect_high_risk]
        original_order = [d.issue_key for d in original]

        result = sort_defects_by_priority_risk(original)

        # Original unchanged
        assert [d.issue_key for d in original] == original_order
        # Result is different list
        assert result is not original


# =============================================================================
# Test Classes: Escape Functions
# =============================================================================


class TestEscapeMarkdownTableCell:
    """Tests for escape_markdown_table_cell function.

    Review Requirement: Aggressive edge case testing for special characters
    including pipes, backticks, newlines, and emojis to prevent table breakage.
    """

    def test_escapes_pipe_character(self):
        """NP-5: Escape pipe character in table cells."""
        result = escape_markdown_table_cell("foo | bar")
        assert result == "foo \\| bar"

    def test_escapes_multiple_pipes(self):
        """Multiple pipes in single cell."""
        result = escape_markdown_table_cell("a | b | c")
        assert result == "a \\| b \\| c"

    def test_escapes_backticks(self):
        """NP-6: Escape backticks to prevent markdown code formatting."""
        result = escape_markdown_table_cell("Use `console.log` for debugging")
        assert result == "Use \\`console.log\\` for debugging"

    def test_escapes_triple_backticks(self):
        """Triple backticks should be escaped."""
        result = escape_markdown_table_cell("```code block```")
        assert result == "\\`\\`\\`code block\\`\\`\\`"

    def test_replaces_newlines(self):
        """NP-7: Replace newlines with spaces in defect summaries."""
        result = escape_markdown_table_cell("line1\nline2")
        assert result == "line1 line2"

    def test_replaces_multiple_newlines(self):
        """Multiple newlines replaced with single spaces."""
        result = escape_markdown_table_cell("line1\n\nline2\nline3")
        assert result == "line1  line2 line3"

    def test_preserves_emojis(self):
        """NP-8: Emojis should be preserved without table breakage."""
        result = escape_markdown_table_cell("Bug 🐛 in panel 📊")
        assert result == "Bug 🐛 in panel 📊"

    def test_combined_special_chars(self):
        """NP-9: Cell with pipe + backtick + newline + emoji escapes correctly."""
        input_text = "Use `method()` | returns 🔴\nSee docs"
        result = escape_markdown_table_cell(input_text)

        # Pipes escaped
        assert "\\|" in result
        # Backticks escaped
        assert "\\`" in result
        # Newline replaced
        assert "\n" not in result
        # Emoji preserved
        assert "🔴" in result

    def test_handles_empty_string(self):
        result = escape_markdown_table_cell("")
        assert result == ""

    def test_handles_none(self):
        result = escape_markdown_table_cell(None)  # type: ignore
        assert result == ""


class TestRenderListAsBullets:
    """Tests for render_list_as_bullets function (FR-8)."""

    def test_renders_items_as_bullets(self):
        items = ["Item 1", "Item 2", "Item 3"]
        result = render_list_as_bullets(items)

        assert "- Item 1" in result
        assert "- Item 2" in result
        assert "- Item 3" in result

    def test_empty_list_returns_na(self):
        """EC-6, EC-7: Empty list renders 'N/A'."""
        result = render_list_as_bullets([])
        assert result == "N/A"

    def test_indent_parameter(self):
        items = ["Nested item"]
        result = render_list_as_bullets(items, indent=4)
        assert result == "    - Nested item"


# =============================================================================
# Test Classes: Section Rendering
# =============================================================================


class TestRenderDefectDetailSection:
    """Tests for render_defect_detail_section function."""

    def test_includes_all_required_fields(self, sample_defect_high_risk: DefectSummary):
        """HP-4: Verify markdown structure."""
        result = render_defect_detail_section(sample_defect_high_risk)

        assert f"### {sample_defect_high_risk.issue_key}:" in result
        assert "**Status**:" in result
        assert "**Priority**:" in result
        assert "**Assignee**:" in result
        assert "**Risk Level**:" in result
        assert "**Why Risky**:" in result

    def test_areas_to_explore_as_bullets(self, sample_defect_high_risk: DefectSummary):
        """HP-10: Verify areas_to_explore renders as bullet list."""
        result = render_defect_detail_section(sample_defect_high_risk)

        assert "**Areas to Explore:**" in result
        assert "- State cloning with nested panels" in result
        assert "- Panel stack configurations" in result

    def test_test_suggestions_as_bullets(self, sample_defect_high_risk: DefectSummary):
        """HP-11: Verify test_suggestions renders as bullet list."""
        result = render_defect_detail_section(sample_defect_high_risk)

        assert "**Test Suggestions:**" in result
        assert "- Test page duplication with nested panels" in result
        assert "- Verify property cloning" in result

    def test_empty_areas_renders_na(self):
        """EC-6: Empty areas_to_explore renders N/A."""
        defect = DefectSummary(
            issue_key="TEST-1",
            issue_link="https://jira.example.com/browse/TEST-1",
            title="Test issue",
            status="To Do",
            priority="Medium",
            risk_level="LOW",
            risk_reasoning="Low risk",
            issue_summary="Summary",
            code_change_summary="No changes",
            areas_to_explore=[],  # Empty
            test_suggestions=["One suggestion"],
        )

        result = render_defect_detail_section(defect)

        # Should have N/A for empty areas
        lines = result.split("\n")
        areas_idx = next(i for i, l in enumerate(lines) if "Areas to Explore" in l)
        assert lines[areas_idx + 1] == "- N/A"

    def test_unassigned_defect(self, sample_defect_low_risk: DefectSummary):
        """Defect with no assignee shows 'Unassigned'."""
        result = render_defect_detail_section(sample_defect_low_risk)
        assert "Unassigned" in result


class TestRenderCategorySection:
    """Tests for render_category_section function."""

    def test_includes_category_header(self, sample_feature_report_categorized: FeatureReport):
        """Verify category header rendering."""
        category = sample_feature_report_categorized.categorized_defects[0]
        result = render_category_section(category)

        assert f"### {category.category_name}" in result

    def test_includes_defect_count(self, sample_feature_report_categorized: FeatureReport):
        """Verify defect count in category section."""
        category = sample_feature_report_categorized.categorized_defects[0]
        result = render_category_section(category)

        assert "**Defect Count**:" in result
        assert "High: 1" in result

    def test_includes_key_testing_areas(self, sample_feature_report_categorized: FeatureReport):
        """Verify key testing areas as bullets."""
        category = sample_feature_report_categorized.categorized_defects[0]
        result = render_category_section(category)

        assert "**Key Testing Areas:**" in result
        assert "- State cloning" in result


# =============================================================================
# Test Classes: Conditional Output Mode
# =============================================================================


class TestConditionalOutputMode:
    """Tests for FR-7: Conditional output mode (flat vs categorized)."""

    def test_flat_mode_when_no_categories(
        self,
        sample_feature_report: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        """HP-8: Verify flat output when is_categorized is False (now table format)."""
        result = render_feature_report_to_markdown(sample_feature_report, mock_report_config)

        # Should NOT contain "Categorized" in section title
        assert "## 2. QA Risk & Exploration Matrix\n" in result
        assert "(Categorized)" not in result
        # Should render as a table with header and issue key in row
        assert "| Issue Key | Summary | Status | Risk Level | Why Risky? | Area to Explore |" in result
        assert "| BCDA-7991 |" in result

    def test_categorized_mode_when_categories_exist(
        self,
        sample_feature_report_categorized: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        """HP-9: Verify category-grouped output when is_categorized is True."""
        result = render_feature_report_to_markdown(
            sample_feature_report_categorized,
            mock_report_config,
        )

        # Should contain "Categorized" in section title
        assert "(Categorized)" in result
        # Should render category sections
        assert "### State Management" in result


class TestRenderMarkdown:
    """Tests for render_feature_report_to_markdown function."""

    def test_includes_feature_header(
        self,
        sample_feature_report: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        """HP-4: Verify markdown structure."""
        result = render_feature_report_to_markdown(
            sample_feature_report,
            mock_report_config,
        )

        assert "# QA Risk & Exploration Matrix: BCDA-7522" in result

    def test_includes_total_defect_count(
        self,
        sample_feature_report: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        result = render_feature_report_to_markdown(
            sample_feature_report,
            mock_report_config,
        )

        assert "**Total Defects**:" in result

    def test_includes_risk_legend(
        self,
        sample_feature_report: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        """HP-5: Verify emoji rendering in risk legend."""
        result = render_feature_report_to_markdown(
            sample_feature_report,
            mock_report_config,
        )

        assert "**Risk Legend:**" in result
        assert "🔴 **High**" in result

    def test_includes_generated_timestamp(
        self,
        sample_feature_report: FeatureReport,
        mock_report_config: QADefectsReportConfig,
    ):
        result = render_feature_report_to_markdown(
            sample_feature_report,
            mock_report_config,
        )

        assert "**Generated**:" in result


# =============================================================================
# Test Classes: Filename Generation
# =============================================================================


class TestFilenameGeneration:
    """Tests for generate_report_filename function.

    Review Improvement: Added optional timestamp parameter for deterministic testing.
    """

    def test_filename_with_deterministic_timestamp(self, mock_report_config: QADefectsReportConfig):
        """Timestamp determinism: Pass explicit timestamp for exact filename assertion."""
        # Use fixed timestamp for deterministic test
        fixed_timestamp = datetime(2026, 1, 20, 14, 30, 45)

        result = generate_report_filename(
            feature_id="BCDA-7522",
            config=mock_report_config,
            format_extension="md",
            timestamp=fixed_timestamp,
        )

        # Can assert exact filename without mocking datetime.now()
        assert result == "qa_risk_report_BCDA-7522_20260120_143045.md"

    def test_filename_without_timestamp_config(self):
        """Filename without timestamp when config disables it."""
        config = QADefectsReportConfig(
            output_format="markdown",
            output_directory="~/Downloads",
            include_risk_emoji=True,
            include_risk_matrix_table=True,
            include_grouped_recommendations=True,
            max_defects_in_flat_view=15,
            filename_prefix="qa_risk_report",
            include_timestamp_in_filename=False,  # Disabled
        )

        result = generate_report_filename(
            feature_id="BCDA-7522",
            config=config,
            format_extension="md",
        )

        # No timestamp in filename
        assert result == "qa_risk_report_BCDA-7522.md"
        assert "_2026" not in result

    def test_different_extensions(self, mock_report_config: QADefectsReportConfig):
        """Support different file extensions."""
        fixed_timestamp = datetime(2026, 1, 20, 14, 30, 45)

        md_result = generate_report_filename(
            feature_id="BCDA-7522",
            config=mock_report_config,
            format_extension="md",
            timestamp=fixed_timestamp,
        )
        html_result = generate_report_filename(
            feature_id="BCDA-7522",
            config=mock_report_config,
            format_extension="html",
            timestamp=fixed_timestamp,
        )

        assert md_result.endswith(".md")
        assert html_result.endswith(".html")


class TestResolveOutputPath:
    """Tests for resolve_output_path function."""

    def test_expands_tilde(self, mock_report_config: QADefectsReportConfig):
        """Output path should expand ~ to user home."""
        result = resolve_output_path("test.md", mock_report_config)

        assert "~" not in str(result)
        assert str(result).startswith("/")  # Absolute path

    def test_returns_path_object(self, mock_report_config: QADefectsReportConfig):
        result = resolve_output_path("test.md", mock_report_config)
        assert isinstance(result, Path)


# =============================================================================
# Test Classes: File Writer
# =============================================================================


class TestWriteReportToFile:
    """Tests for write_report_to_file function."""

    def test_writes_content_to_file(self, tmp_path: Path):
        """HP-6: Verify file write."""
        output_path = tmp_path / "test_report.md"
        content = "# Test Report\n\nContent here."

        result = write_report_to_file(content, output_path)

        assert result == output_path
        assert output_path.read_text() == content

    def test_creates_parent_directories(self, tmp_path: Path):
        """Creates parent directories if they don't exist."""
        output_path = tmp_path / "subdir" / "nested" / "report.md"
        content = "# Test Report"

        result = write_report_to_file(content, output_path)

        assert result.exists()
        assert output_path.parent.is_dir()

    def test_atomic_rename_overwrites_existing(self, tmp_path: Path):
        """EC-10: File that already exists should be overwritten."""
        target_file = tmp_path / "report.md"
        target_file.write_text("Original content")

        # Write new content via atomic write
        write_report_to_file("New content", target_file)

        # Only one file should exist (no .bak or collision file)
        md_files = list(tmp_path.glob("*.md"))
        assert len(md_files) == 1
        assert md_files[0].read_text() == "New content"


# =============================================================================
# Test Classes: Full Phase Integration
# =============================================================================


class TestGenerateReportPhase:
    """Tests for generate_report_phase function."""

    @pytest.mark.asyncio
    async def test_generate_report_phase_success(
        self,
        sample_feature_report: FeatureReport,
        tmp_path: Path,
    ):
        """HP-7: Full phase happy path."""
        result = await generate_report_phase(
            sample_feature_report,
            output_directory=str(tmp_path),
        )

        assert result.success is True
        assert result.markdown is not None
        assert result.file_path is not None
        assert result.file_path.exists()
        assert "# QA Risk & Exploration Matrix" in result.markdown

    @pytest.mark.asyncio
    async def test_generate_report_phase_creates_file(
        self,
        sample_feature_report: FeatureReport,
        tmp_path: Path,
    ):
        """Verify file is created with correct content."""
        result = await generate_report_phase(
            sample_feature_report,
            output_directory=str(tmp_path),
        )

        assert result.success
        file_content = result.file_path.read_text()
        assert file_content == result.markdown

    @pytest.mark.asyncio
    async def test_generate_report_phase_categorized_mode(
        self,
        sample_feature_report_categorized: FeatureReport,
        tmp_path: Path,
    ):
        """Verify categorized mode output."""
        result = await generate_report_phase(
            sample_feature_report_categorized,
            output_directory=str(tmp_path),
        )

        assert result.success
        assert "(Categorized)" in result.markdown


# =============================================================================
# Test Classes: Empty Categories (Edge Cases)
# =============================================================================


class TestEmptyCategories:
    """Tests for EC-8, EC-11: Empty category handling.

    Review Requirement: Verify behavior when categorized_defects exists 
    but some categories are empty (defensive handling).
    """

    def test_category_with_empty_defects_list(self, mock_report_config: QADefectsReportConfig):
        """EC-8: Category with empty defects list renders gracefully."""
        empty_category = CategoryAnalysisResult(
            category_name="Empty Category",
            category_rationale="Should handle gracefully",
            defects=[],  # Empty defects list
            category_risk_level="Low",
            category_risk_rationale="No defects",
            category_summary="This category has no defects",
            key_testing_areas=["Area 1"],
            high_risk_count=0,
            medium_risk_count=0,
            low_risk_count=0,
        )

        # Should not raise, should render without defect section
        result = render_category_section(empty_category)

        assert "### Empty Category" in result
        assert "**Defect Count**: 0" in result

    def test_report_with_mixed_empty_and_populated_categories(
        self,
        sample_defect_high_risk: DefectSummary,
        mock_report_config: QADefectsReportConfig,
    ):
        """EC-11: Report with some empty and some populated categories."""
        populated_category = CategoryAnalysisResult(
            category_name="State Management",
            category_rationale="Has defects",
            defects=[sample_defect_high_risk],
            category_risk_level="High",
            category_risk_rationale="Critical issues",
            category_summary="State issues",
            key_testing_areas=["State cloning"],
            high_risk_count=1,
            medium_risk_count=0,
            low_risk_count=0,
        )

        empty_category = CategoryAnalysisResult(
            category_name="UI/UX",
            category_rationale="Currently empty",
            defects=[],  # Empty
            category_risk_level="Low",
            category_risk_rationale="No issues",
            category_summary="No UI defects",
            key_testing_areas=[],
            high_risk_count=0,
            medium_risk_count=0,
            low_risk_count=0,
        )

        report = FeatureReport(
            feature_id="BCDA-7522",
            feature_summary="Test feature",
            current_status="In Progress",
            overall_risk=RiskAssessment(level="HIGH", reasoning="Has issues"),
            defects=[],
            categorized_defects=[populated_category, empty_category],
        )

        result = render_feature_report_to_markdown(report, mock_report_config)

        # Both categories should render
        assert "### State Management" in result
        assert "### UI/UX" in result
        # Populated category has defect details
        assert "BCDA-7991" in result
