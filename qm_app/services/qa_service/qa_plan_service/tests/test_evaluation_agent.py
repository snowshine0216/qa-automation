"""
Tests for Evaluation Agent and Related Components.

Tests the evaluation agent factory, load_artifact tool, and
the evaluation workflow.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.agents.evaluation_agent import (
    create_evaluation_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.refactor_agent import (
    create_refactor_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.base import (
    load_agent_prompt,
    create_qa_agent,
)
from qm_app.services.qa_service.qa_plan_service.models.evaluation_agent import (
    QualityDimension,
    RecommendationType,
    DimensionScore,
    EvaluationResult,
)
from qm_app.services.qa_service.qa_plan_service.models.refactor_agent import (
    ChangeType,
    RefactorChange,
    RefactorResult,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
)
from qm_app.services.shared.models.artifact import (
    LoadArtifactOutput,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_mcp_servers():
    """Create mock MCP servers."""
    github = MagicMock()
    github.name = "github"
    atlassian = MagicMock()
    atlassian.name = "atlassian"
    return [github, atlassian]


@pytest.fixture
def storage_service():
    """Create a real storage service for testing."""
    return LocalFileStorageService()


@pytest.fixture
def session_id():
    """Generate a test session ID."""
    return "test-evaluation-agent-001"


# =============================================================================
# Model Tests
# =============================================================================


class TestEvaluationModels:
    """Tests for evaluation agent models."""

    def test_dimension_score_valid(self):
        """Test creating a valid DimensionScore."""
        score = DimensionScore(
            dimension=QualityDimension.COMPLETENESS,
            score=8,
            reasoning="Good coverage of test scenarios",
            suggestions=["Add edge case for timeout"],
        )
        assert score.dimension == QualityDimension.COMPLETENESS
        assert score.score == 8
        assert "Good coverage" in score.reasoning
        assert len(score.suggestions) == 1

    def test_dimension_score_boundary_values(self):
        """Test DimensionScore with boundary score values."""
        min_score = DimensionScore(
            dimension=QualityDimension.CLARITY,
            score=1,
            reasoning="Needs significant improvement",
        )
        assert min_score.score == 1

        max_score = DimensionScore(
            dimension=QualityDimension.CLARITY,
            score=10,
            reasoning="Excellent clarity",
        )
        assert max_score.score == 10

    def test_dimension_score_invalid_score(self):
        """Test DimensionScore rejects invalid scores."""
        with pytest.raises(ValueError):
            DimensionScore(
                dimension=QualityDimension.RISK_COVERAGE,
                score=0,  # Below minimum
                reasoning="Invalid",
            )

        with pytest.raises(ValueError):
            DimensionScore(
                dimension=QualityDimension.RISK_COVERAGE,
                score=11,  # Above maximum
                reasoning="Invalid",
            )

    def test_evaluation_result_complete(self):
        """Test creating a complete EvaluationResult."""
        result = EvaluationResult(
            overall_score=7,
            dimension_scores=[
                DimensionScore(
                    dimension=QualityDimension.COMPLETENESS,
                    score=8,
                    reasoning="Good structure",
                ),
                DimensionScore(
                    dimension=QualityDimension.TECHNICAL_DEPTH,
                    score=6,
                    reasoning="Could be more detailed",
                    suggestions=["Add function references"],
                ),
            ],
            strengths=["Clear test scenarios", "Good risk table"],
            weaknesses=["Missing edge cases"],
            missing_elements=["Performance test scenarios"],
            recommendation=RecommendationType.MINOR_REVISIONS,
        )
        assert result.overall_score == 7
        assert len(result.dimension_scores) == 2
        assert result.recommendation == RecommendationType.MINOR_REVISIONS

    def test_evaluation_result_defaults(self):
        """Test EvaluationResult with default values."""
        result = EvaluationResult(
            overall_score=9,
            recommendation=RecommendationType.APPROVE,
        )
        assert result.dimension_scores == []
        assert result.strengths == []
        assert result.weaknesses == []
        assert result.missing_elements == []


class TestRefactorModels:
    """Tests for refactor agent models."""

    def test_refactor_change_valid(self):
        """Test creating a valid RefactorChange."""
        change = RefactorChange(
            section="Test Scenarios",
            change_type=ChangeType.ADDED,
            description="Added edge case for timeout handling",
        )
        assert change.section == "Test Scenarios"
        assert change.change_type == ChangeType.ADDED

    def test_refactor_result_complete(self):
        """Test creating a complete RefactorResult."""
        result = RefactorResult(
            changes_made=[
                RefactorChange(
                    section="Risk Table",
                    change_type=ChangeType.MODIFIED,
                    description="Updated mitigation strategy",
                ),
            ],
            issues_addressed=["Add specific function names"],
            remaining_issues=["Need design doc clarification"],
            confidence_score=8,
        )
        assert len(result.changes_made) == 1
        assert len(result.issues_addressed) == 1
        assert result.confidence_score == 8

    def test_refactor_result_no_remaining_issues(self):
        """Test RefactorResult when all issues are addressed."""
        result = RefactorResult(
            changes_made=[
                RefactorChange(
                    section="Summary",
                    change_type=ChangeType.MODIFIED,
                    description="Fixed typos",
                ),
            ],
            issues_addressed=["Fix formatting"],
            remaining_issues=[],
            confidence_score=10,
        )
        assert len(result.remaining_issues) == 0
        assert result.confidence_score == 10


# =============================================================================
# Load Artifact Tool Tests
# =============================================================================


class TestLoadArtifactOutput:
    """Tests for LoadArtifactOutput model."""

    def test_load_artifact_success(self):
        """Test successful load artifact output."""
        output = LoadArtifactOutput(
            success=True,
            content="# QA Plan\n\nTest content here",
            artifact_path="session-123/qa_plan.md",
            message="Loaded qa_plan successfully",
        )
        assert output.success is True
        assert "# QA Plan" in output.content
        assert "session-123" in output.artifact_path

    def test_load_artifact_not_found(self):
        """Test load artifact when not found."""
        output = LoadArtifactOutput(
            success=False,
            content="",
            artifact_path="",
            message="Artifact 'qa_plan' not found for session",
        )
        assert output.success is False
        assert output.content == ""
        assert "not found" in output.message


# =============================================================================
# Agent Factory Tests
# =============================================================================


class TestCreateEvaluationAgent:
    """Tests for evaluation agent factory."""

    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.SimpleModelFactory")
    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.Jinja2PromptTemplateService")
    def test_create_evaluation_agent_returns_agent(
        self,
        mock_template_service,
        mock_model_factory,
        mock_mcp_servers,
        storage_service,
        session_id,
    ):
        """Test that create_evaluation_agent returns a valid Agent."""
        # Setup mocks
        mock_bundle = MagicMock()
        mock_bundle.model = "gpt-4o"
        mock_bundle.temperature = 0.7
        mock_model_factory.create_model_bundle.return_value = mock_bundle
        mock_template_service.load_jinja2_template.return_value = "Test prompt"

        # Create agent
        agent = create_evaluation_agent(
            mcp_servers=mock_mcp_servers,
            storage_service=storage_service,
            session_id=session_id,
        )

        # Verify
        assert agent is not None
        assert agent.name == "QAPlanEvaluationAgent"
        assert len(agent.tools) == 2  # load_artifact and save_artifact

    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.SimpleModelFactory")
    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.Jinja2PromptTemplateService")
    def test_create_evaluation_agent_with_guardrails(
        self,
        mock_template_service,
        mock_model_factory,
        mock_mcp_servers,
        storage_service,
        session_id,
    ):
        """Test that create_evaluation_agent accepts guardrails."""
        mock_bundle = MagicMock()
        mock_bundle.model = "gpt-4o"
        mock_bundle.temperature = 0.7
        mock_model_factory.create_model_bundle.return_value = mock_bundle
        mock_template_service.load_jinja2_template.return_value = "Test prompt"

        mock_guardrail = MagicMock()

        agent = create_evaluation_agent(
            mcp_servers=mock_mcp_servers,
            storage_service=storage_service,
            session_id=session_id,
            input_guardrails=[mock_guardrail],
        )

        assert len(agent.input_guardrails) == 1


class TestCreateRefactorAgent:
    """Tests for refactor agent factory."""

    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.SimpleModelFactory")
    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.Jinja2PromptTemplateService")
    def test_create_refactor_agent_returns_agent(
        self,
        mock_template_service,
        mock_model_factory,
        mock_mcp_servers,
        storage_service,
        session_id,
    ):
        """Test that create_refactor_agent returns a valid Agent."""
        mock_bundle = MagicMock()
        mock_bundle.model = "gpt-4o"
        mock_bundle.temperature = 0.7
        mock_model_factory.create_model_bundle.return_value = mock_bundle
        mock_template_service.load_jinja2_template.return_value = "Test prompt"

        agent = create_refactor_agent(
            mcp_servers=mock_mcp_servers,
            storage_service=storage_service,
            session_id=session_id,
        )

        assert agent is not None
        assert agent.name == "QAPlanRefactorAgent"
        assert len(agent.tools) == 2  # load_artifact and save_artifact


# =============================================================================
# Base Utilities Tests
# =============================================================================


class TestLoadAgentPrompt:
    """Tests for load_agent_prompt utility."""

    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.Jinja2PromptTemplateService")
    def test_load_agent_prompt_basic(self, mock_template_service):
        """Test loading a prompt without context."""
        mock_template_service.load_jinja2_template.return_value = "System prompt content"

        result = load_agent_prompt(
            prompt_file="qa_plan_prompt/evaluation_agent.yaml",
            template_name="qa-plan-evaluation-system",
        )

        assert result == "System prompt content"
        mock_template_service.load_jinja2_template.assert_called_once()

    @patch("qm_app.services.qa_service.qa_plan_service.agents.base.Jinja2PromptTemplateService")
    def test_load_agent_prompt_with_context(self, mock_template_service):
        """Test loading a prompt with template context."""
        mock_template_service.load_jinja2_template.return_value = "Rendered prompt"

        context = {"project_name": "TestProject"}
        result = load_agent_prompt(
            prompt_file="qa_plan_prompt/evaluation_agent.yaml",
            template_name="qa-plan-evaluation-system",
            context=context,
        )

        assert result == "Rendered prompt"
        mock_template_service.load_jinja2_template.assert_called_once_with(
            prompt_file="qa_plan_prompt/evaluation_agent.yaml",
            template_name="qa-plan-evaluation-system",
            context=context,
        )


# =============================================================================
# Integration Tests (marked for selective running)
# =============================================================================


@pytest.mark.integration
class TestEvaluationAgentIntegration:
    """Integration tests for evaluation agent with real storage."""

    @pytest.mark.asyncio
    async def test_load_artifact_tool_with_real_storage(
        self,
        storage_service,
        session_id,
    ):
        """Test load_artifact tool with real LocalFileStorageService."""
        from qm_app.services.shared.tools.artifact_tools import (
            _create_load_artifact_handler,
        )

        # First, save an artifact
        await storage_service.save_artifact(
            session_id=session_id,
            stage="draft",
            document_type="qa_plan",
            content="# Test QA Plan\n\nThis is test content.",
            metadata={"filename": "qa_plan.md"},
        )

        # Create and test handler
        handler = _create_load_artifact_handler(storage_service, session_id)
        result = await handler("qa_plan")

        assert result.success is True
        assert "# Test QA Plan" in result.content

    @pytest.mark.asyncio
    async def test_load_artifact_not_found(
        self,
        storage_service,
    ):
        """Test load_artifact when artifact doesn't exist."""
        from qm_app.services.shared.tools.artifact_tools import (
            _create_load_artifact_handler,
        )

        handler = _create_load_artifact_handler(
            storage_service,
            "nonexistent-session-12345",
        )
        result = await handler("qa_plan")

        assert result.success is False
        assert "not found" in result.message.lower()
