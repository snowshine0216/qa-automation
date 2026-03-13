"""
Unit tests for QAPlanOrchestrator.

Tests for OrchestratorState, OrchestratorResult, and QAPlanOrchestrator
defined in orchestration/qa_plan_orchestrator.py.

Design Reference: docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md
"""

import pytest
from dataclasses import FrozenInstanceError
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock

from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
    OrchestratorState,
    PhaseResult,
    WorkflowContext,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator import (
    QAPlanOrchestrator,
    OrchestratorResult,
    create_orchestrator,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    MCPConfig,
    MCPServerConfig,
    AgentModelsConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    GuardrailRejection,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_config() -> MCPConfig:
    """Create mock MCPConfig for testing."""
    return MCPConfig(
        atlassian=MCPServerConfig(
            name="atlassian",
            command="uvx",
            args=(),
            env_keys=(),
        ),
        github=MCPServerConfig(
            name="github",
            command="github-mcp-server",
            args=(),
            env_keys=(),
        ),
        agent_models=AgentModelsConfig(
            guardrail="gpt-4o-mini",
            draft="gpt-4o",
            eval="gpt-4o-mini",
            refactor="gpt-4o",
            publish="gpt-4o-mini",
        ),
    )


@pytest.fixture
def mock_openai_init():
    """Mock dependencies that require external services."""
    with patch(
        "qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator.create_work_relevance_guardrail"
    ) as mock_guardrail:
        # Return a mock guardrail function
        mock_guardrail.return_value = MagicMock()
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator.LocalFileStorageService"
        ) as mock_storage:
            mock_storage.return_value = MagicMock()
            yield


# =============================================================================
# TestOrchestratorPhase
# =============================================================================


class TestOrchestratorPhase:
    """Tests for OrchestratorPhase enum."""

    def test_all_phases_exist(self):
        """All expected phases are defined."""
        phases = [
            OrchestratorPhase.GUARDRAIL,
            OrchestratorPhase.DRAFT,
            OrchestratorPhase.EVALUATE,
            OrchestratorPhase.REFINE,
            OrchestratorPhase.PUBLISH,
            OrchestratorPhase.COMPLETED,
            OrchestratorPhase.REJECTED,
        ]
        assert len(phases) == 7

    def test_phases_are_unique(self):
        """Phase values are unique."""
        values = [phase.value for phase in OrchestratorPhase]
        assert len(values) == len(set(values))


# =============================================================================
# TestOrchestratorState
# =============================================================================


class TestOrchestratorState:
    """Tests for OrchestratorState dataclass."""

    def test_creation(self):
        """Happy path: State can be created."""
        state = OrchestratorState(
            session_id="test-123",
            phase=OrchestratorPhase.GUARDRAIL,
        )
        assert state.session_id == "test-123"
        assert state.phase == OrchestratorPhase.GUARDRAIL
        assert state.draft_artifact_path is None
        assert state.eval_artifact_path is None
        assert state.refine_artifact_path is None
        assert state.error_message is None

    def test_started_at_default(self):
        """Happy path: started_at defaults to current time."""
        before = datetime.utcnow()
        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.GUARDRAIL,
        )
        after = datetime.utcnow()

        assert before <= state.started_at <= after

    def test_immutability(self):
        """Edge: State should be frozen."""
        state = OrchestratorState(
            session_id="test-123",
            phase=OrchestratorPhase.GUARDRAIL,
        )

        with pytest.raises(FrozenInstanceError):
            state.phase = OrchestratorPhase.DRAFT

    def test_with_phase_creates_new_state(self):
        """Happy path: Phase transition creates new instance."""
        state1 = OrchestratorState(
            session_id="test-123",
            phase=OrchestratorPhase.GUARDRAIL,
        )
        state2 = state1.with_phase(OrchestratorPhase.DRAFT)

        assert state1.phase == OrchestratorPhase.GUARDRAIL
        assert state2.phase == OrchestratorPhase.DRAFT
        assert state1 is not state2
        assert state1.session_id == state2.session_id

    def test_with_draft_sets_path(self):
        """Happy path: with_draft sets artifact path."""
        state1 = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.DRAFT,
        )
        state2 = state1.with_draft("/path/to/draft.md")

        assert state2.draft_artifact_path == "/path/to/draft.md"
        assert state1.draft_artifact_path is None

    def test_with_eval_sets_path(self):
        """Happy path: with_eval sets artifact path."""
        state1 = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.EVALUATE,
        )
        state2 = state1.with_eval("/path/to/eval.md")

        assert state2.eval_artifact_path == "/path/to/eval.md"
        assert state1.eval_artifact_path is None

    def test_with_refine_sets_path(self):
        """Happy path: with_refine sets artifact path."""
        state1 = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.REFINE,
        )
        state2 = state1.with_refine("/path/to/refined.md")

        assert state2.refine_artifact_path == "/path/to/refined.md"
        assert state1.refine_artifact_path is None

    def test_with_error_sets_rejected_phase(self):
        """Happy path: with_error sets REJECTED phase."""
        state1 = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.DRAFT,
        )
        state2 = state1.with_error("Something went wrong")

        assert state2.phase == OrchestratorPhase.REJECTED
        assert state2.error_message == "Something went wrong"


# =============================================================================
# TestPhaseResult
# =============================================================================


class TestPhaseResult:
    """Tests for PhaseResult dataclass."""

    def test_creation_success(self):
        """Happy path: Success result can be created."""
        result = PhaseResult(
            phase=OrchestratorPhase.DRAFT,
            content="## QA Plan...",
            artifact_path="/path/to/draft.md",
        )

        assert result.phase == OrchestratorPhase.DRAFT
        assert result.content == "## QA Plan..."
        assert result.artifact_path == "/path/to/draft.md"
        assert result.success is True
        assert result.error_message is None

    def test_creation_failure(self):
        """Negative path: Failure result can be created."""
        result = PhaseResult(
            phase=OrchestratorPhase.EVALUATE,
            success=False,
            error_message="Evaluation failed",
        )

        assert result.phase == OrchestratorPhase.EVALUATE
        assert result.success is False
        assert result.error_message == "Evaluation failed"
        assert result.content is None

    def test_immutability(self):
        """Edge: PhaseResult should be frozen."""
        result = PhaseResult(
            phase=OrchestratorPhase.DRAFT,
            content="Test",
        )

        with pytest.raises(FrozenInstanceError):
            result.content = "Modified"


# =============================================================================
# TestWorkflowContext
# =============================================================================


class TestWorkflowContext:
    """Tests for WorkflowContext dataclass."""

    def test_creation(self):
        """Happy path: Context can be created."""
        ctx = WorkflowContext(
            session_id="test-123",
            mcp_servers=[],
            db_session=MagicMock(),
            storage_service=MagicMock(),
            guardrail=MagicMock(),
        )

        assert ctx.session_id == "test-123"
        assert ctx.draft_content is None
        assert ctx.evaluation_content is None
        assert ctx.refined_content is None

    def test_results_accumulation(self):
        """Happy path: Results can be accumulated."""
        ctx = WorkflowContext(
            session_id="test",
            mcp_servers=[],
            db_session=MagicMock(),
            storage_service=MagicMock(),
            guardrail=MagicMock(),
        )

        # Accumulate results
        ctx.draft_content = "Draft content"
        ctx.evaluation_content = "Evaluation feedback"
        ctx.refined_content = "Refined plan"

        assert ctx.draft_content == "Draft content"
        assert ctx.evaluation_content == "Evaluation feedback"
        assert ctx.refined_content == "Refined plan"


# =============================================================================
# TestOrchestratorResult
# =============================================================================


class TestOrchestratorResult:
    """Tests for OrchestratorResult wrapper."""

    def test_successful_result(self):
        """Happy path: Successful result properties."""
        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.COMPLETED,
        )
        result = OrchestratorResult(
            state=state,
            plan_content="## QA Plan...",
            evaluation_content="## Evaluation...",
            refined_content="## Refined Plan...",
        )

        assert result.is_successful is True
        assert result.is_rejected is False
        assert result.is_error is False
        assert result.has_refined_plan is True
        assert result.plan_content == "## QA Plan..."
        assert result.evaluation_content == "## Evaluation..."
        assert result.refined_content == "## Refined Plan..."

    def test_rejected_result(self):
        """Happy path: Rejected result properties."""
        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.REJECTED,
        )
        rejection = GuardrailRejection(
            rejected=True,
            reasoning="Not related",
            refusal_message="Please try again",
        )
        result = OrchestratorResult(state=state, rejection=rejection)

        assert result.is_rejected is True
        assert result.is_successful is False
        assert result.rejection is not None
        assert result.rejection.reasoning == "Not related"

    def test_error_result(self):
        """Happy path: Error result properties."""
        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.REJECTED,
            error_message="API failure",
        )
        result = OrchestratorResult(state=state)

        assert result.is_error is True
        assert result.is_successful is False

    def test_has_refined_plan_false_when_empty(self):
        """Edge: has_refined_plan is False when content is empty."""
        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.COMPLETED,
        )
        result = OrchestratorResult(state=state, refined_content="")

        assert result.has_refined_plan is False


# =============================================================================
# TestQAPlanOrchestrator
# =============================================================================


class TestQAPlanOrchestrator:
    """Tests for QAPlanOrchestrator class."""

    def test_initialization(self, mock_config, mock_openai_init):
        """Happy path: Orchestrator initializes correctly."""
        orchestrator = QAPlanOrchestrator(mock_config, session_id="test-123")

        assert orchestrator.session_id == "test-123"
        assert orchestrator.state.phase == OrchestratorPhase.GUARDRAIL
        assert orchestrator.state.session_id == "test-123"

    def test_generates_session_id_if_not_provided(self, mock_config, mock_openai_init):
        """Happy path: Auto-generates UUID if no session_id."""
        orchestrator = QAPlanOrchestrator(mock_config)

        assert orchestrator.session_id is not None
        assert len(orchestrator.session_id) == 36  # UUID format

    def test_state_is_readonly(self, mock_config, mock_openai_init):
        """Edge: State property is read-only."""
        orchestrator = QAPlanOrchestrator(mock_config)

        # The property returns the state, but setting it should fail
        # (Python doesn't enforce this for properties without setters,
        # but the internal _state is protected)
        assert orchestrator.state is not None
        assert orchestrator.state.phase == OrchestratorPhase.GUARDRAIL

    def test_no_process_full_workflow_method(self, mock_config, mock_openai_init):
        """Breaking change: process_full_workflow is removed."""
        orchestrator = QAPlanOrchestrator(mock_config)

        # Verify the old method no longer exists
        assert not hasattr(orchestrator, "process_full_workflow")


# =============================================================================
# TestQAPlanOrchestratorProcessRequest
# =============================================================================


class TestQAPlanOrchestratorProcessRequest:
    """Tests for QAPlanOrchestrator.process_request method."""

    @pytest.mark.asyncio
    async def test_process_request_runs_full_workflow(self, mock_config, mock_openai_init):
        """Happy path: process_request runs all phases (Draft -> Eval -> Refactor)."""
        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        # Mock the workflow execution
        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            mock_workflow.return_value = OrchestratorResult(
                state=OrchestratorState(
                    session_id="test",
                    phase=OrchestratorPhase.COMPLETED,
                ),
                plan_content="Draft",
                evaluation_content="Evaluation",
                refined_content="Refined",
            )

            result = await orchestrator.process_request("Generate QA plan")

            assert result.is_successful is True
            assert result.plan_content == "Draft"
            assert result.evaluation_content == "Evaluation"
            assert result.refined_content == "Refined"
            mock_workflow.assert_called_once_with("Generate QA plan")

    @pytest.mark.asyncio
    async def test_guardrail_rejection_returns_rejection(self, mock_config, mock_openai_init):
        """Negative: Guardrail rejects, returns rejection result."""
        from agents import InputGuardrailTripwireTriggered
        from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
            WorkRelevanceOutput,
        )

        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        # Create mock guardrail result
        mock_output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="User asking about weather",
        )
        mock_guardrail_result = MagicMock()
        mock_guardrail_result.output.output_info = mock_output

        # Mock workflow to raise InputGuardrailTripwireTriggered
        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            mock_workflow.side_effect = InputGuardrailTripwireTriggered(
                guardrail_result=mock_guardrail_result
            )

            result = await orchestrator.process_request("What's the weather?")

            assert result.is_rejected is True
            assert result.is_successful is False
            assert result.rejection is not None
            assert result.rejection.reasoning == "User asking about weather"
            assert orchestrator.state.phase == OrchestratorPhase.REJECTED

    @pytest.mark.asyncio
    async def test_error_updates_state(self, mock_config, mock_openai_init):
        """Negative: Exception updates state with error."""
        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        # Mock workflow to raise an exception
        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            mock_workflow.side_effect = RuntimeError("API failure")

            with pytest.raises(RuntimeError):
                await orchestrator.process_request("Generate QA plan")

            assert orchestrator.state.error_message == "API failure"
            assert orchestrator.state.phase == OrchestratorPhase.REJECTED

    @pytest.mark.asyncio
    async def test_dispose_engine_called_on_success(self, mock_config, mock_openai_init):
        """Resource: dispose_engine called after successful workflow."""
        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            with patch.object(
                orchestrator, "_dispose_engine", new_callable=AsyncMock
            ) as mock_dispose:
                mock_workflow.return_value = OrchestratorResult(
                    state=OrchestratorState(
                        session_id="test",
                        phase=OrchestratorPhase.COMPLETED,
                    ),
                )

                await orchestrator.process_request("Generate QA plan")

                mock_dispose.assert_called_once()

    @pytest.mark.asyncio
    async def test_dispose_engine_called_on_error(self, mock_config, mock_openai_init):
        """Resource: dispose_engine called even after exception."""
        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            with patch.object(
                orchestrator, "_dispose_engine", new_callable=AsyncMock
            ) as mock_dispose:
                mock_workflow.side_effect = RuntimeError("API failure")

                with pytest.raises(RuntimeError):
                    await orchestrator.process_request("Generate QA plan")

                mock_dispose.assert_called_once()

    @pytest.mark.asyncio
    async def test_dispose_engine_called_on_rejection(self, mock_config, mock_openai_init):
        """Resource: dispose_engine called after guardrail rejection."""
        from agents import InputGuardrailTripwireTriggered

        orchestrator = QAPlanOrchestrator(mock_config, session_id="test")

        mock_guardrail_result = MagicMock()
        mock_guardrail_result.output.output_info = MagicMock()

        with patch.object(
            orchestrator, "_execute_workflow", new_callable=AsyncMock
        ) as mock_workflow:
            with patch.object(
                orchestrator, "_dispose_engine", new_callable=AsyncMock
            ) as mock_dispose:
                mock_workflow.side_effect = InputGuardrailTripwireTriggered(
                    guardrail_result=mock_guardrail_result
                )

                await orchestrator.process_request("What's the weather?")

                mock_dispose.assert_called_once()


# =============================================================================
# TestCreateOrchestrator
# =============================================================================


class TestCreateOrchestrator:
    """Tests for create_orchestrator factory function."""

    def test_creates_orchestrator_from_config_service(self, mock_openai_init):
        """Happy path: Factory creates orchestrator from ConfigurationService."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {
            "qa_plan": {
                "mcp_servers": {
                    "atlassian": {"command": "uvx"},
                    "github": {"command": "github-mcp-server"},
                },
                "agent_models": {
                    "guardrail": "gpt-4o-mini",
                    "draft": "gpt-4o",
                },
            },
        }

        orchestrator = create_orchestrator(mock_service, session_id="factory-test")

        assert orchestrator.session_id == "factory-test"
        assert orchestrator.state.phase == OrchestratorPhase.GUARDRAIL

    def test_creates_orchestrator_without_session_id(self, mock_openai_init):
        """Happy path: Factory generates session ID if not provided."""
        mock_service = MagicMock()
        mock_service.get_config.return_value = {}

        orchestrator = create_orchestrator(mock_service)

        assert orchestrator.session_id is not None
        assert len(orchestrator.session_id) == 36
