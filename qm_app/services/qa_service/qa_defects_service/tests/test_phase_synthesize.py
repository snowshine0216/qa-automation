"""
Phase 5: Synthesis - Unit Tests (v1.1 - Category-Aware)

Tests for the two-tier category-aware synthesis architecture.

Design Reference: docs/10_TDD_PHASE_5_SYNTHESIZE.md (v1.1)
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
    PartialSynthesis,
    CategorySynthesis,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
    RiskAssessment,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize import (
    chunk_summaries,
    group_summaries_by_category,
    has_categories,
    merge_partial_reports,
    # Combine functions (v1.2 - Token Optimization)
    combine_to_feature_report_category,
    combine_to_feature_report_direct,
    compute_risk_distribution_from_summaries,
    # Synthesis functions
    synthesize_chunk,
    synthesize_chunks_parallel,
    synthesize_single_category,
    synthesize_report_phase,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    FinalSynthesisLLMOutput,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def sample_defect_summary() -> DefectSummary:
    """Create a sample DefectSummary for testing."""
    return DefectSummary(
        issue_key="BCDA-7997",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        title="Fix critical performance issue in API",
        status="In Progress",
        priority="High",
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.1"],
        labels=["performance"],
        resolution="",
        issue_type="Bug",
        components=["API"],
        risk_level="HIGH",
        risk_reasoning="Critical path with large code changes",
        issue_summary="API experiencing slow response times",
        code_change_summary="Optimized database queries",
        areas_to_explore=["Load testing", "Query optimization"],
        test_suggestions=["Test under 1000 concurrent users"],
        pr_count=2,
        has_failed_prs=False,
        category=None,
    )


@pytest.fixture
def sample_defect_summaries(sample_defect_summary) -> List[DefectSummary]:
    """Create a list of sample DefectSummary for testing."""
    summaries = []
    risk_levels = ["HIGH", "MEDIUM", "LOW"]
    for i in range(15):
        summaries.append(
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": f"BCDA-{7997 + i}",
                    "risk_level": risk_levels[i % 3],
                }
            )
        )
    return summaries


@pytest.fixture
def sample_summaries_with_categories(sample_defect_summary) -> List[DefectSummary]:
    """Create sample DefectSummary with categories for testing (v1.1)."""
    categories = [
        "API Issues",
        "State Management",
        "API Issues",
        "UI Bugs",
        "State Management",
    ]
    summaries = []
    for i, category in enumerate(categories):
        summaries.append(
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": f"BCDA-{7997 + i}",
                    "category": category,
                }
            )
        )
    return summaries


@pytest.fixture
def sample_partial_synthesis() -> PartialSynthesis:
    """Create a sample PartialSynthesis for testing."""
    return PartialSynthesis(
        category_name="API Issues",
        high_risk_keys=["BCDA-7997", "BCDA-7999"],
        medium_risk_keys=["BCDA-7998", "BCDA-8000"],
        low_risk_keys=["BCDA-8001"],
        risk_themes=["State Management", "API Stability"],
        critical_test_areas=["Load Testing", "Data Integrity"],
        common_components=["API", "Database"],
        chunk_summary="Performance-related defects in API layer",
        defect_count=5,
    )


@pytest.fixture
def sample_category_synthesis() -> CategorySynthesis:
    """Create a sample CategorySynthesis for testing (v1.1)."""
    return CategorySynthesis(
        category_name="API Issues",
        category_priority=1,
        category_risk_level="HIGH",
        category_risk_reasoning="Multiple critical issues in API layer",
        defect_count=5,
        high_risk_keys=["BCDA-7997", "BCDA-7999"],
        medium_risk_keys=["BCDA-7998", "BCDA-8000"],
        low_risk_keys=["BCDA-8001"],
        category_summary="Performance and stability issues in API layer",
        key_risk_themes=["Response Time", "Error Handling"],
        critical_test_areas=["Load Testing", "Error Scenarios"],
        test_recommendations=["Test under 1000 concurrent users", "Test API timeouts"],
        affected_components=["API", "Database"],
    )


@pytest.fixture
def default_orch_config():
    """Create QADefectsOrchestrationConfig mock with default values."""
    config = MagicMock()
    config.synthesis_chunk_size = 10
    config.synthesis_max_chunks = 20
    config.synthesis_max_categories_parallel = 5
    return config


# =============================================================================
# Pure Function Tests
# =============================================================================


class TestChunkSummaries:
    """Tests for chunk_summaries pure function."""

    def test_chunk_summaries_splits_correctly(self, sample_defect_summaries):
        """Test that 15 summaries with chunk_size=5 yields 3 chunks of 5."""
        chunks = chunk_summaries(sample_defect_summaries, chunk_size=5)
        assert len(chunks) == 3
        assert all(len(chunk) == 5 for chunk in chunks)

    def test_chunk_summaries_handles_remainder(self, sample_defect_summaries):
        """Test that 15 summaries with chunk_size=7 yields chunks with remainder."""
        summaries = sample_defect_summaries[:12]  # 12 summaries
        chunks = chunk_summaries(summaries, chunk_size=5)
        assert len(chunks) == 3
        assert len(chunks[0]) == 5
        assert len(chunks[1]) == 5
        assert len(chunks[2]) == 2

    def test_chunk_summaries_single(self, sample_defect_summary):
        """Test that 1 summary yields 1 chunk of 1."""
        chunks = chunk_summaries([sample_defect_summary], chunk_size=10)
        assert len(chunks) == 1
        assert len(chunks[0]) == 1

    def test_chunk_summaries_exact_size(self, sample_defect_summaries):
        """Test that 10 summaries with chunk_size=10 yields 1 chunk of 10."""
        summaries = sample_defect_summaries[:10]
        chunks = chunk_summaries(summaries, chunk_size=10)
        assert len(chunks) == 1
        assert len(chunks[0]) == 10

    def test_chunk_summaries_empty(self):
        """Test that empty list yields empty chunks."""
        chunks = chunk_summaries([], chunk_size=10)
        assert len(chunks) == 0


class TestGroupSummariesByCategory:
    """Tests for group_summaries_by_category pure function."""

    def test_group_by_category_multiple_categories(self, sample_summaries_with_categories):
        """Test grouping 5 summaries with 3 categories."""
        groups = group_summaries_by_category(sample_summaries_with_categories)
        assert len(groups) == 3
        assert "API Issues" in groups
        assert "State Management" in groups
        assert "UI Bugs" in groups
        assert len(groups["API Issues"]) == 2
        assert len(groups["State Management"]) == 2
        assert len(groups["UI Bugs"]) == 1

    def test_group_by_category_single_category(self, sample_defect_summary):
        """Test grouping items with all same category."""
        summaries = [
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": f"TEST-{i}", "category": "API"})
            for i in range(5)
        ]
        groups = group_summaries_by_category(summaries)
        assert len(groups) == 1
        assert "API" in groups
        assert len(groups["API"]) == 5

    def test_group_by_category_uncategorized(self, sample_defect_summaries):
        """Test that items without category are grouped under 'Uncategorized'."""
        # sample_defect_summaries have category=None
        groups = group_summaries_by_category(sample_defect_summaries[:5])
        assert len(groups) == 1
        assert "Uncategorized" in groups
        assert len(groups["Uncategorized"]) == 5


class TestHasCategories:
    """Tests for has_categories pure function."""

    def test_has_categories_true(self, sample_summaries_with_categories):
        """Test returns True when summaries have categories."""
        assert has_categories(sample_summaries_with_categories) is True

    def test_has_categories_false(self, sample_defect_summaries):
        """Test returns False when summaries don't have categories."""
        assert has_categories(sample_defect_summaries) is False

    def test_has_categories_mixed(self, sample_defect_summary):
        """Test returns True when at least one summary has a category."""
        summaries = [
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-1", "category": None}),
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-2", "category": "API"}),
        ]
        assert has_categories(summaries) is True

    def test_has_categories_empty(self):
        """Test returns False for empty list."""
        assert has_categories([]) is False


class TestMergePartialReports:
    """Tests for merge_partial_reports pure function."""

    def test_merge_two_partials(self, sample_partial_synthesis):
        """Test merging 2 PartialSynthesis objects."""
        partial1 = sample_partial_synthesis
        partial2 = PartialSynthesis(
            category_name="API Issues",
            high_risk_keys=["BCDA-8002"],
            medium_risk_keys=["BCDA-8003"],
            low_risk_keys=[],
            risk_themes=["Concurrency Issues"],
            critical_test_areas=["Thread Safety"],
            common_components=["API"],
            chunk_summary="Concurrency defects in API",
            defect_count=2,
        )

        merged = merge_partial_reports([partial1, partial2])

        assert "BCDA-7997" in merged.high_risk_keys
        assert "BCDA-8002" in merged.high_risk_keys
        assert "BCDA-7998" in merged.medium_risk_keys
        assert "BCDA-8003" in merged.medium_risk_keys
        assert "State Management" in merged.risk_themes
        assert "Concurrency Issues" in merged.risk_themes
        assert merged.defect_count == 7

    def test_merge_single_partial(self, sample_partial_synthesis):
        """Test merging 1 partial returns same partial."""
        merged = merge_partial_reports([sample_partial_synthesis])
        assert merged == sample_partial_synthesis

    def test_merge_empty_list_raises(self):
        """Test merging empty list raises ValueError."""
        with pytest.raises(ValueError, match="Cannot merge empty list"):
            merge_partial_reports([])

    def test_merge_multiple_partials(self, sample_partial_synthesis):
        """Test merging 5 PartialSynthesis objects."""
        partials = [
            PartialSynthesis(
                high_risk_keys=[f"TEST-{i}"],
                medium_risk_keys=[],
                low_risk_keys=[],
                risk_themes=[f"Theme-{i}"],
                critical_test_areas=[],
                common_components=[],
                chunk_summary=f"Chunk {i}",
                defect_count=1,
            )
            for i in range(5)
        ]

        merged = merge_partial_reports(partials)

        assert len(merged.high_risk_keys) == 5
        assert len(merged.risk_themes) == 5
        assert merged.defect_count == 5


# =============================================================================
# Model Property Tests
# =============================================================================


class TestPartialSynthesisModel:
    """Tests for PartialSynthesis model properties."""

    def test_total_count_property(self, sample_partial_synthesis):
        """Test total_count returns sum of all risk keys."""
        assert sample_partial_synthesis.total_count == 5

    def test_merge_preserves_category_name(self):
        """Test merge preserves category_name."""
        p1 = PartialSynthesis(
            category_name="API",
            high_risk_keys=[],
            medium_risk_keys=[],
            low_risk_keys=[],
            risk_themes=[],
            critical_test_areas=[],
            common_components=[],
            chunk_summary="First",
            defect_count=0,
        )
        p2 = PartialSynthesis(
            category_name=None,
            high_risk_keys=[],
            medium_risk_keys=[],
            low_risk_keys=[],
            risk_themes=[],
            critical_test_areas=[],
            common_components=[],
            chunk_summary="Second",
            defect_count=0,
        )

        merged = p1.merge(p2)
        assert merged.category_name == "API"


class TestCategorySynthesisModel:
    """Tests for CategorySynthesis model properties and methods."""

    def test_risk_distribution_property(self, sample_category_synthesis):
        """Test risk_distribution returns correct counts."""
        dist = sample_category_synthesis.risk_distribution
        assert dist["HIGH"] == 2
        assert dist["MEDIUM"] == 2
        assert dist["LOW"] == 1

    def test_to_category_analysis_result(self, sample_category_synthesis):
        """Test conversion to CategoryAnalysisResult without defects."""
        result = sample_category_synthesis.to_category_analysis_result()

        assert result.category_name == "API Issues"
        assert result.category_risk_level == "High"  # Mapped from "HIGH"
        assert result.high_risk_count == 2
        assert result.medium_risk_count == 2
        assert result.low_risk_count == 1
        assert result.category_summary == sample_category_synthesis.category_summary
        assert result.defects == []  # No defects when not provided

    def test_to_category_analysis_result_with_defects(
        self, sample_category_synthesis, sample_defect_summary
    ):
        """Test conversion to CategoryAnalysisResult with defects populated."""
        defects = [
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": "BCDA-7997",
                    "category": "API Issues",
                }
            ),
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": "BCDA-7998",
                    "category": "API Issues",
                }
            ),
        ]

        result = sample_category_synthesis.to_category_analysis_result(defects=defects)

        assert result.category_name == "API Issues"
        assert len(result.defects) == 2
        assert result.defects[0].issue_key == "BCDA-7997"
        assert result.defects[1].issue_key == "BCDA-7998"
        assert result.total_defects == 2


# =============================================================================
# Async Function Tests (with mocks)
# =============================================================================


class TestSynthesizeChunk:
    """Tests for synthesize_chunk async function."""

    @pytest.mark.asyncio
    async def test_synthesize_chunk_happy_path(self, sample_defect_summaries):
        """Test synthesizing a chunk returns PartialSynthesis."""
        expected_partial = PartialSynthesis(
            high_risk_keys=["BCDA-7997"],
            medium_risk_keys=["BCDA-7998"],
            low_risk_keys=["BCDA-7999"],
            risk_themes=["API Issues"],
            critical_test_areas=["Load Testing"],
            common_components=["API"],
            chunk_summary="Test chunk",
            defect_count=3,
        )

        mock_result = MagicMock()
        mock_result.final_output = expected_partial

        with (
            patch("agents.Runner") as mock_runner,
            patch(
                "qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent.create_chunk_synthesis_agent"
            ) as mock_create_agent,
            patch(
                "qm_app.services.qa_service.qa_defects_service.sub_agents.synthesis_agent.render_chunk_user_message"
            ) as mock_render,
        ):
            mock_runner.run = AsyncMock(return_value=mock_result)
            mock_create_agent.return_value = MagicMock()
            mock_render.return_value = "test message"

            result = await synthesize_chunk(
                sample_defect_summaries[:3],
                category_name="API Issues",
                focus_context="performance",
            )

            assert result == expected_partial
            mock_runner.run.assert_called_once()


class TestSynthesizeChunksParallel:
    """Tests for synthesize_chunks_parallel async function."""

    @pytest.mark.asyncio
    async def test_synthesize_chunks_parallel_success(self, sample_defect_summaries):
        """Test parallel chunk synthesis with all succeeding."""
        chunks = chunk_summaries(sample_defect_summaries[:10], chunk_size=5)

        partial1 = PartialSynthesis(
            high_risk_keys=["BCDA-7997"],
            medium_risk_keys=[],
            low_risk_keys=[],
            risk_themes=[],
            critical_test_areas=[],
            common_components=[],
            chunk_summary="Chunk 1",
            defect_count=5,
        )
        partial2 = PartialSynthesis(
            high_risk_keys=["BCDA-8002"],
            medium_risk_keys=[],
            low_risk_keys=[],
            risk_themes=[],
            critical_test_areas=[],
            common_components=[],
            chunk_summary="Chunk 2",
            defect_count=5,
        )

        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_chunk"
        ) as mock_synth:
            mock_synth.side_effect = [partial1, partial2]

            results = await synthesize_chunks_parallel(
                chunks=chunks,
                category_name="API",
                max_concurrency=5,
            )

            assert len(results) == 2
            assert partial1 in results
            assert partial2 in results

    @pytest.mark.asyncio
    async def test_synthesize_chunks_parallel_partial_fail(self, sample_defect_summaries):
        """Test parallel synthesis with partial failures."""
        chunks = chunk_summaries(sample_defect_summaries[:15], chunk_size=5)  # 3 chunks

        partial1 = PartialSynthesis(
            high_risk_keys=[],
            medium_risk_keys=[],
            low_risk_keys=[],
            risk_themes=[],
            critical_test_areas=[],
            common_components=[],
            chunk_summary="Chunk 1",
            defect_count=5,
        )

        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_chunk"
        ) as mock_synth:
            mock_synth.side_effect = [partial1, RuntimeError("Mock failure"), partial1]

            results = await synthesize_chunks_parallel(
                chunks=chunks,
                category_name="API",
                max_concurrency=5,
            )

            # Should get 2 successes
            assert len(results) == 2

    @pytest.mark.asyncio
    async def test_synthesize_chunks_parallel_all_fail(self, sample_defect_summaries):
        """Test parallel synthesis raises when all fail."""
        chunks = chunk_summaries(sample_defect_summaries[:10], chunk_size=5)

        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_chunk"
        ) as mock_synth:
            mock_synth.side_effect = RuntimeError("Mock failure")

            with pytest.raises(RuntimeError, match="All chunk syntheses failed"):
                await synthesize_chunks_parallel(
                    chunks=chunks,
                    category_name="API",
                    max_concurrency=5,
                )


class TestSynthesizeSingleCategory:
    """Tests for synthesize_single_category async function."""

    @pytest.mark.asyncio
    async def test_single_category_direct_path(
        self, sample_defect_summaries, default_orch_config, sample_category_synthesis
    ):
        """Test direct synthesis when items <= chunk_size."""
        summaries = sample_defect_summaries[:5]  # 5 items, chunk_size=10

        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_category_direct"
        ) as mock_direct:
            mock_direct.return_value = sample_category_synthesis

            result = await synthesize_single_category(
                summaries=summaries,
                category_name="API",
                category_priority=1,
                orch_config=default_orch_config,
            )

            assert result == sample_category_synthesis
            mock_direct.assert_called_once()

    @pytest.mark.asyncio
    async def test_single_category_chunk_reduce_path(
        self, sample_defect_summaries, sample_category_synthesis, sample_partial_synthesis
    ):
        """Test chunk-reduce path when items > chunk_size."""
        config = MagicMock()
        config.synthesis_chunk_size = 5  # Force chunking
        config.synthesis_max_chunks = 10

        summaries = sample_defect_summaries[:12]  # 12 items > 5

        with (
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_chunks_parallel"
            ) as mock_chunks,
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_category_from_partial"
            ) as mock_from_partial,
        ):
            mock_chunks.return_value = [sample_partial_synthesis, sample_partial_synthesis]
            mock_from_partial.return_value = sample_category_synthesis

            result = await synthesize_single_category(
                summaries=summaries,
                category_name="API",
                category_priority=1,
                orch_config=config,
            )

            assert result == sample_category_synthesis
            mock_chunks.assert_called_once()
            mock_from_partial.assert_called_once()


class TestSynthesizeReportPhase:
    """Tests for synthesize_report_phase entry point."""

    @pytest.mark.asyncio
    async def test_empty_summaries_returns_error(self):
        """Test that empty summaries returns error result."""
        result = await synthesize_report_phase(
            summaries=[],
            feature_id="TEST-001",
            focus_context=None,
        )

        assert result.success is False
        assert "No summaries to synthesize" in result.error

    @pytest.mark.asyncio
    async def test_category_aware_path(self, sample_summaries_with_categories):
        """Test category-aware path is used when summaries have categories."""
        mock_report = FeatureReport(
            feature_id="TEST-001",
            feature_summary="Test feature",
            current_status="In Progress",
            overall_risk=RiskAssessment(level="HIGH", reasoning="Test"),
            defects=[],
            categorized_defects=[],
            critical_risk_areas=[],
            recommended_strategy_phases=[],
        )

        with (
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize._get_orchestration_config"
            ) as mock_config,
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_all_categories"
            ) as mock_cats,
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_final_from_categories"
            ) as mock_final,
        ):
            config = MagicMock()
            config.synthesis_chunk_size = 10
            config.synthesis_max_chunks = 20
            config.synthesis_max_categories_parallel = 5
            mock_config.return_value = config

            mock_cats.return_value = []
            mock_final.return_value = mock_report

            result = await synthesize_report_phase(
                summaries=sample_summaries_with_categories,
                feature_id="TEST-001",
                focus_context=None,
            )

            assert result.success is True
            mock_cats.assert_called_once()
            mock_final.assert_called_once()

    @pytest.mark.asyncio
    async def test_fallback_direct_path(self, sample_defect_summaries):
        """Test fallback to direct synthesis when no categories."""
        mock_report = FeatureReport(
            feature_id="TEST-001",
            feature_summary="Test feature",
            current_status="In Progress",
            overall_risk=RiskAssessment(level="MEDIUM", reasoning="Test"),
            defects=[],
            categorized_defects=None,
            critical_risk_areas=[],
            recommended_strategy_phases=[],
        )

        with (
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize._get_orchestration_config"
            ) as mock_config,
            patch(
                "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize.synthesize_direct"
            ) as mock_direct,
        ):
            config = MagicMock()
            mock_config.return_value = config
            mock_direct.return_value = mock_report

            result = await synthesize_report_phase(
                summaries=sample_defect_summaries[:5],  # No categories
                feature_id="TEST-001",
                focus_context=None,
            )

            assert result.success is True
            mock_direct.assert_called_once()

    @pytest.mark.asyncio
    async def test_exception_handling(self, sample_defect_summaries):
        """Test that exceptions are caught and returned as error."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize._get_orchestration_config"
        ) as mock_config:
            mock_config.side_effect = RuntimeError("Config error")

            result = await synthesize_report_phase(
                summaries=sample_defect_summaries[:5],
                feature_id="TEST-001",
                focus_context=None,
            )

            assert result.success is False
            assert "Synthesis failed" in result.error


# =============================================================================
# Combine Functions Tests (v1.2 - Token Optimization)
# =============================================================================


@pytest.fixture
def sample_llm_output() -> FinalSynthesisLLMOutput:
    """Create a sample FinalSynthesisLLMOutput for testing."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
        RiskArea,
        TestPhase,
    )

    # Rebuild model to resolve forward references
    FinalSynthesisLLMOutput.model_rebuild_if_needed()

    return FinalSynthesisLLMOutput(
        feature_summary="Test feature with multiple defects requiring focused testing.",
        overall_risk=RiskAssessment(level="HIGH", reasoning="Multiple critical defects"),
        critical_risk_areas=[
            RiskArea(
                area_name="API Performance",
                risk_level="High",
                details="Performance issues in API layer",
                related_defects=["BCDA-7997", "BCDA-7998"],
                test_scenarios=["Load test with 1000 users"],
            )
        ],
        recommended_strategy_phases=[
            TestPhase(
                phase_number=1,
                name="Critical Path Testing",
                description="Test critical paths first",
                tasks=["Smoke test API endpoints"],
            )
        ],
    )


class TestComputeRiskDistributionFromSummaries:
    """Tests for compute_risk_distribution_from_summaries pure function."""

    def test_mixed_risk_levels(self, sample_defect_summary):
        """Test computing distribution with mixed risk levels."""
        summaries = [
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-1", "risk_level": "HIGH"}),
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-2", "risk_level": "HIGH"}),
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-3", "risk_level": "MEDIUM"}),
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": "TEST-4", "risk_level": "LOW"}),
        ]

        result = compute_risk_distribution_from_summaries(summaries)

        assert result.high_count == 2
        assert result.medium_count == 1
        assert result.low_count == 1
        assert "TEST-1" in result.high_issue_keys
        assert "TEST-2" in result.high_issue_keys
        assert "TEST-3" in result.medium_issue_keys
        assert "TEST-4" in result.low_issue_keys

    def test_empty_list(self):
        """Test computing distribution with empty list."""
        result = compute_risk_distribution_from_summaries([])

        assert result.high_count == 0
        assert result.medium_count == 0
        assert result.low_count == 0
        assert result.high_issue_keys == []

    def test_all_high_risk(self, sample_defect_summary):
        """Test computing distribution with all high risk."""
        summaries = [
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": f"TEST-{i}", "risk_level": "HIGH"})
            for i in range(3)
        ]

        result = compute_risk_distribution_from_summaries(summaries)

        assert result.high_count == 3
        assert result.medium_count == 0
        assert result.low_count == 0


class TestCombineToFeatureReportCategory:
    """Tests for combine_to_feature_report_category pure function."""

    def test_happy_path(self, sample_llm_output, sample_category_synthesis):
        """Test combining LLM output with category syntheses."""
        result = combine_to_feature_report_category(
            llm_output=sample_llm_output,
            category_syntheses=[sample_category_synthesis],
            feature_id="TEST-001",
            focus_context="performance",
        )

        assert result.feature_id == "TEST-001"
        assert result.feature_summary == sample_llm_output.feature_summary
        assert result.overall_risk.level == "HIGH"
        assert result.defects == []  # Empty for categorized mode
        assert len(result.categorized_defects) == 1
        assert result.categorized_defects[0].category_name == "API Issues"
        assert result.focus_context_used == "performance"
        assert result.generated_at is not None  # Timestamp should be set

    def test_with_category_groups(
        self, sample_llm_output, sample_category_synthesis, sample_defect_summary
    ):
        """Test combining with category_groups populates defects in CategoryAnalysisResult."""
        # Create defect summaries for the category
        defects = [
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": "BCDA-7997",
                    "category": "API Issues",
                }
            ),
            DefectSummary(
                **{
                    **sample_defect_summary.model_dump(),
                    "issue_key": "BCDA-7998",
                    "category": "API Issues",
                }
            ),
        ]
        category_groups = {"API Issues": defects}

        result = combine_to_feature_report_category(
            llm_output=sample_llm_output,
            category_syntheses=[sample_category_synthesis],
            feature_id="TEST-001",
            focus_context="performance",
            category_groups=category_groups,
        )

        assert len(result.categorized_defects) == 1
        # Verify defects are populated in the CategoryAnalysisResult
        assert len(result.categorized_defects[0].defects) == 2
        assert result.categorized_defects[0].defects[0].issue_key == "BCDA-7997"
        assert result.categorized_defects[0].defects[1].issue_key == "BCDA-7998"
        assert result.categorized_defects[0].total_defects == 2

    def test_multiple_categories(self, sample_llm_output, sample_category_synthesis):
        """Test combining with multiple category syntheses."""
        cat2 = CategorySynthesis(
            category_name="UI Bugs",
            category_priority=2,
            category_risk_level="MEDIUM",
            category_risk_reasoning="Minor UI issues",
            defect_count=3,
            high_risk_keys=[],
            medium_risk_keys=["TEST-10"],
            low_risk_keys=["TEST-11", "TEST-12"],
            category_summary="UI-related defects",
            key_risk_themes=["Rendering"],
            critical_test_areas=["Browser compatibility"],
            test_recommendations=["Test on multiple browsers"],
            affected_components=["Frontend"],
        )

        result = combine_to_feature_report_category(
            llm_output=sample_llm_output,
            category_syntheses=[sample_category_synthesis, cat2],
            feature_id="TEST-001",
        )

        assert len(result.categorized_defects) == 2
        # Risk distribution should aggregate from all categories
        assert result.risk_distribution.high_count == 2  # From sample_category_synthesis
        assert result.risk_distribution.medium_count == 3  # 2 from sample + 1 from cat2

    def test_multiple_categories_with_category_groups(
        self, sample_llm_output, sample_category_synthesis, sample_defect_summary
    ):
        """Test multiple categories with category_groups populates defects correctly."""
        cat2 = CategorySynthesis(
            category_name="UI Bugs",
            category_priority=2,
            category_risk_level="MEDIUM",
            category_risk_reasoning="Minor UI issues",
            defect_count=2,
            high_risk_keys=[],
            medium_risk_keys=["TEST-10"],
            low_risk_keys=["TEST-11"],
            category_summary="UI-related defects",
            key_risk_themes=["Rendering"],
            critical_test_areas=["Browser compatibility"],
            test_recommendations=["Test on multiple browsers"],
            affected_components=["Frontend"],
        )

        # Create defects for both categories
        api_defects = [
            DefectSummary(
                **{**sample_defect_summary.model_dump(), "issue_key": "BCDA-7997", "category": "API Issues"}
            ),
        ]
        ui_defects = [
            DefectSummary(
                **{**sample_defect_summary.model_dump(), "issue_key": "TEST-10", "category": "UI Bugs"}
            ),
            DefectSummary(
                **{**sample_defect_summary.model_dump(), "issue_key": "TEST-11", "category": "UI Bugs"}
            ),
        ]
        category_groups = {"API Issues": api_defects, "UI Bugs": ui_defects}

        result = combine_to_feature_report_category(
            llm_output=sample_llm_output,
            category_syntheses=[sample_category_synthesis, cat2],
            feature_id="TEST-001",
            category_groups=category_groups,
        )

        assert len(result.categorized_defects) == 2
        # Find each category and check defects
        api_cat = next(c for c in result.categorized_defects if c.category_name == "API Issues")
        ui_cat = next(c for c in result.categorized_defects if c.category_name == "UI Bugs")

        assert len(api_cat.defects) == 1
        assert api_cat.defects[0].issue_key == "BCDA-7997"
        assert len(ui_cat.defects) == 2
        assert ui_cat.defects[0].issue_key == "TEST-10"

    def test_empty_category_syntheses_raises(self, sample_llm_output):
        """Test that empty category_syntheses raises ValueError."""
        with pytest.raises(ValueError, match="category_syntheses must not be empty"):
            combine_to_feature_report_category(
                llm_output=sample_llm_output,
                category_syntheses=[],
                feature_id="TEST-001",
            )

    def test_empty_feature_id_raises(self, sample_llm_output, sample_category_synthesis):
        """Test that empty feature_id raises ValueError."""
        with pytest.raises(ValueError, match="feature_id must be a non-empty string"):
            combine_to_feature_report_category(
                llm_output=sample_llm_output,
                category_syntheses=[sample_category_synthesis],
                feature_id="",
            )


class TestCombineToFeatureReportDirect:
    """Tests for combine_to_feature_report_direct pure function."""

    def test_happy_path(self, sample_llm_output, sample_defect_summary):
        """Test combining LLM output with defect summaries."""
        summaries = [sample_defect_summary]

        result = combine_to_feature_report_direct(
            llm_output=sample_llm_output,
            summaries=summaries,
            feature_id="TEST-001",
            focus_context="security",
        )

        assert result.feature_id == "TEST-001"
        assert result.feature_summary == sample_llm_output.feature_summary
        assert result.overall_risk.level == "HIGH"
        assert len(result.defects) == 1
        assert result.defects[0].issue_key == "BCDA-7997"
        assert result.categorized_defects is None  # None for direct mode
        assert result.focus_context_used == "security"
        assert result.generated_at is not None

    def test_empty_summaries(self, sample_llm_output):
        """Test combining with empty summaries (generates report with 0 defects)."""
        result = combine_to_feature_report_direct(
            llm_output=sample_llm_output,
            summaries=[],
            feature_id="TEST-001",
        )

        assert result.defects == []
        assert result.risk_distribution.high_count == 0
        assert result.risk_distribution.medium_count == 0
        assert result.risk_distribution.low_count == 0

    def test_multiple_summaries(self, sample_llm_output, sample_defect_summary):
        """Test combining with multiple defect summaries."""
        summaries = [
            DefectSummary(**{**sample_defect_summary.model_dump(), "issue_key": f"TEST-{i}", "risk_level": level})
            for i, level in enumerate(["HIGH", "HIGH", "MEDIUM", "LOW"])
        ]

        result = combine_to_feature_report_direct(
            llm_output=sample_llm_output,
            summaries=summaries,
            feature_id="TEST-001",
        )

        assert len(result.defects) == 4
        assert result.risk_distribution.high_count == 2
        assert result.risk_distribution.medium_count == 1
        assert result.risk_distribution.low_count == 1

    def test_empty_feature_id_raises(self, sample_llm_output, sample_defect_summary):
        """Test that empty feature_id raises ValueError."""
        with pytest.raises(ValueError, match="feature_id must be a non-empty string"):
            combine_to_feature_report_direct(
                llm_output=sample_llm_output,
                summaries=[sample_defect_summary],
                feature_id="",
            )
