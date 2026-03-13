"""
QA Plan Orchestrator - Main Pipeline Controller.

Manages the high-level workflow: Guardrail → Draft → Eval → Refine → Publish.
Uses MCP servers for external context and draft agent for QA plan generation.

Design Reference: docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md
                 docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md

Stage: 6 - Orchestrator Refactoring
"""

import uuid
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, AsyncIterator, Optional

from agents import InputGuardrailTripwireTriggered, Runner

from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.evaluation_agent import (
    create_evaluation_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.refactor_agent import (
    create_refactor_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail import (
    create_work_relevance_guardrail,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    MCPConfig,
)
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    SessionConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    GuardrailRejection,
    WorkRelevanceOutput,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.factory import (
    dispose_shared_engine,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_scoped_session,
)

from qm_app.services.qa_service.qa_plan_service.orchestration.stream_handler import (
    process_stream_events,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventFilter,
    OrchestrationEvent,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    AgentType,
    OrchestratorPhase,
    OrchestratorState,
    PhaseResult,
    WorkflowContext,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    LocalFileStorageService,
)
from qm_app.services.shared.mcp_servers import (
    StdioRedirectContext,
    create_atlassian_mcp,
    create_github_mcp,
)
from qm_app.services.configuration_service import get_config_service
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import api_retry

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Result Types
# =============================================================================


class OrchestratorResult:
    """
    Result from orchestrator processing.

    Wraps either success (plan content) or failure (rejection) outcomes.
    Provides convenience properties for checking result status.

    Attributes:
        state: Final orchestrator state after processing
        rejection: GuardrailRejection if request was rejected
        plan_content: Generated QA plan content (draft)
        evaluation_content: Evaluation feedback from evaluation agent
        refined_content: Refined QA plan after refactoring
    """

    def __init__(
        self,
        state: OrchestratorState,
        rejection: Optional[GuardrailRejection] = None,
        plan_content: Optional[str] = None,
        evaluation_content: Optional[str] = None,
        refined_content: Optional[str] = None,
    ):
        self.state = state
        self.rejection = rejection
        self.plan_content = plan_content
        self.evaluation_content = evaluation_content
        self.refined_content = refined_content

    @property
    def is_rejected(self) -> bool:
        """Check if request was rejected by guardrail."""
        return self.rejection is not None

    @property
    def is_successful(self) -> bool:
        """Check if processing completed successfully."""
        return self.state.phase == OrchestratorPhase.COMPLETED

    @property
    def is_error(self) -> bool:
        """Check if processing failed with an error."""
        return self.state.error_message is not None

    @property
    def has_refined_plan(self) -> bool:
        """Check if refined plan was generated."""
        return self.refined_content is not None and len(self.refined_content) > 0


# =============================================================================
# Orchestrator Class
# =============================================================================


class QAPlanOrchestrator:
    """
    Main orchestrator for QA Plan generation pipeline.

    Manages the workflow: Guardrail → Draft → Eval → Refine → Publish.
    Uses immutable state transitions for predictable behavior.

    Design Principles:
    - Single Responsibility: Each private method handles one phase
    - Resource Safety: dispose_engine always called in finally block
    - Unified Entry Points: process_request and process_request_stream

    Attributes:
        state: Current orchestrator state (read-only)
        session_id: Unique session identifier

    Usage:
        config_service = get_config_service()
        orchestrator = create_orchestrator(config_service)
        result = await orchestrator.process_request("Generate QA plan for MSTR-12345")
    """

    def __init__(
        self,
        mcp_config: MCPConfig,
        session_config: Optional[SessionConfig] = None,
        session_id: Optional[str] = None,
    ):
        """Initialize orchestrator with configuration."""
        self._mcp_config = mcp_config
        self._session_config = session_config or SessionConfig.from_config(
            get_config_service()
        )
        self._session_id = session_id or str(uuid.uuid4())
        self._state = OrchestratorState(
            session_id=self._session_id,
            phase=OrchestratorPhase.GUARDRAIL,
        )
        self._guardrail = create_work_relevance_guardrail()
        self._storage_service = LocalFileStorageService()

        logger.info("QAPlanOrchestrator initialized", session_id=self._session_id)

    @property
    def state(self) -> OrchestratorState:
        """Current orchestrator state (read-only)."""
        return self._state

    @property
    def session_id(self) -> str:
        """Session ID for this orchestrator instance."""
        return self._session_id

    # =========================================================================
    # Resource Management (Private)
    # =========================================================================

    @asynccontextmanager
    async def _create_mcp_context(self) -> AsyncIterator[list]:
        """Create MCP servers in a managed context."""
        github_server = create_github_mcp()
        atlassian_server = create_atlassian_mcp()

        async with github_server as github, atlassian_server as atlassian:
            yield [github, atlassian]

    async def _dispose_engine(self) -> None:
        """
        Dispose shared engine to release resources.

        IMPORTANT: Must be called exactly once at the end of any workflow.
        """
        try:
            if self._session_config:
                await dispose_shared_engine(self._session_config)
                logger.debug("Disposed shared engine", session_id=self._session_id)
        except Exception as e:
            logger.warning(
                "Failed to dispose shared engine",
                session_id=self._session_id,
                error=str(e),
            )

    def _extract_rejection(
        self, e: InputGuardrailTripwireTriggered
    ) -> GuardrailRejection:
        """Extract GuardrailRejection from tripwire exception."""
        output_info = e.guardrail_result.output.output_info
        if isinstance(output_info, WorkRelevanceOutput):
            return GuardrailRejection.from_work_relevance(output_info)
        return GuardrailRejection(
            rejected=True,
            reasoning="Request did not pass relevance check",
            refusal_message="This request is outside the scope of QA Plan generation.",
        )

    # =========================================================================
    # Workflow Phases (Private)
    # =========================================================================

    async def _run_draft_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Draft phase: Generate initial QA plan.

        UPDATED (Stage 8): Creates isolated session for draft agent.
        Agent receives only the user's original input, no prior history.

        Args:
            ctx: Workflow context with shared resources
            user_input: Original user request

        Returns:
            PhaseResult with draft content
        """
        self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
        logger.info(
            "Phase 1: Starting Draft Agent with isolated session",
            session_id=self._session_id,
            agent_type=AgentType.DRAFT.value,
        )

        # Create isolated session for draft agent
        draft_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.DRAFT,
        )

        draft_agent = create_draft_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
            input_guardrails=[ctx.guardrail],
        )

        with StdioRedirectContext():
            result = await Runner.run(
                draft_agent,
                user_input,  # Original user input
                session=draft_session,  # Isolated session
            )

        content = result.final_output
        artifact_path = f"{ctx.session_id}/qa_plan.md"
        self._state = self._state.with_draft(artifact_path)

        logger.info(
            "Draft completed",
            session_id=self._session_id,
            output_length=len(content) if content else 0,
        )

        return PhaseResult(
            phase=OrchestratorPhase.DRAFT,
            content=content,
            artifact_path=artifact_path,
        )

    async def _run_evaluation_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Evaluation phase: Critique the draft QA plan.

        UPDATED (Stage 8): Creates isolated session for evaluation agent.
        Agent receives user input + evaluation instructions.
        Does NOT see draft agent's conversation history.

        Args:
            ctx: Workflow context with shared resources
            user_input: Original user request (for context)

        Returns:
            PhaseResult with evaluation feedback
        """
        self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
        logger.info(
            "Phase 2: Starting Evaluation Agent with isolated session",
            session_id=self._session_id,
            agent_type=AgentType.EVALUATION.value,
        )

        # Create isolated session for evaluation agent
        eval_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.EVALUATION,
        )

        eval_agent = create_evaluation_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
        )

        eval_prompt = (
            "Evaluate the QA plan that was just generated. "
            "Load it using load_artifact(document_type='qa_plan'). "
            "Provide detailed feedback and save using save_artifact(document_type='evaluation')."
        )

        with StdioRedirectContext():
            result = await Runner.run(
                eval_agent,
                f"{user_input}\n\n{eval_prompt}",  # Original user input + instructions
                session=eval_session,  # Isolated session
            )

        content = result.final_output

        # Explicitly save evaluation artifact (don't rely on agent tool calls)
        try:
            artifact_path = await ctx.storage_service.save_artifact(
                session_id=ctx.session_id,
                stage="evaluation",
                document_type="evaluation",
                content=content,
                metadata={"filename": "evaluation.md"},
            )
            logger.info(
                "Evaluation artifact saved",
                session_id=self._session_id,
                path=artifact_path,
            )
        except Exception as e:
            logger.warning(
                "Failed to save evaluation artifact",
                session_id=self._session_id,
                error=str(e),
            )
            artifact_path = f"{ctx.session_id}/evaluation.md"

        self._state = self._state.with_eval(artifact_path)

        logger.info(
            "Evaluation completed",
            session_id=self._session_id,
            output_length=len(content) if content else 0,
        )

        return PhaseResult(
            phase=OrchestratorPhase.EVALUATE,
            content=content,
            artifact_path=artifact_path,
        )

    async def _run_refactor_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Refactor phase: Apply feedback to improve QA plan.

        UPDATED (Stage 8): Creates isolated session for refactor agent.
        Agent receives user input + refactor instructions.
        Does NOT see draft or evaluation agent's conversation history.

        Args:
            ctx: Workflow context with shared resources
            user_input: Original user request (for context)

        Returns:
            PhaseResult with refined plan content
        """
        self._state = self._state.with_phase(OrchestratorPhase.REFINE)
        logger.info(
            "Phase 3: Starting Refactor Agent with isolated session",
            session_id=self._session_id,
            agent_type=AgentType.REFACTOR.value,
        )

        # Create isolated session for refactor agent
        refactor_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.REFACTOR,
        )

        refactor_agent = create_refactor_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
        )

        refactor_prompt = (
            "Refactor the QA plan based on the evaluation feedback. "
            "Load both qa_plan and evaluation using load_artifact. "
            "Apply all improvements and save using save_artifact(document_type='refined_plan')."
        )

        with StdioRedirectContext():
            result = await Runner.run(
                refactor_agent,
                f"{user_input}\n\n{refactor_prompt}",  # Original user input + instructions
                session=refactor_session,  # Isolated session
            )

        # Explicitly save refined plan artifact (don't rely on agent tool calls)
        refined_content = result.final_output
        try:
            artifact_path = await ctx.storage_service.save_artifact(
                session_id=ctx.session_id,
                stage="refine",
                document_type="refined_plan",
                content=refined_content,
                metadata={"filename": "refined_plan.md"},
            )
            logger.info(
                "Refined plan artifact saved",
                session_id=self._session_id,
                path=artifact_path,
            )
        except Exception as e:
            logger.warning(
                "Failed to save refined plan artifact",
                session_id=self._session_id,
                error=str(e),
            )
            artifact_path = f"{ctx.session_id}/refined_plan.md"
            # Try to load from storage as fallback (agent may have saved it)
            try:
                refined_content = await ctx.storage_service.load_artifact(
                    session_id=ctx.session_id,
                    document_type="refined_plan",
                )
            except Exception:
                pass  # Use final_output as-is

        self._state = self._state.with_refine(artifact_path)

        logger.info(
            "Refactor completed",
            session_id=self._session_id,
            plan_length=len(refined_content),
        )

        return PhaseResult(
            phase=OrchestratorPhase.REFINE,
            content=refined_content,
            artifact_path=artifact_path,
        )

    # =========================================================================
    # Core Workflow Execution (Private)
    # =========================================================================
    async def _execute_workflow(self, user_input: str) -> OrchestratorResult:
        """
        Execute the full workflow phases.

        UPDATED (Stage 8): No longer creates a shared session.
        Each phase creates its own agent-scoped session for isolation.

        This is the core orchestration logic, shared between
        process_request and process_request_stream.

        Args:
            user_input: User's request text

        Returns:
            OrchestratorResult with all generated content
        """
        # NOTE: Removed shared session creation
        # Each phase now creates its own isolated session

        async with self._create_mcp_context() as mcp_servers:
            ctx = WorkflowContext(
                session_id=self._session_id,
                mcp_servers=mcp_servers,
                db_session=None,  # No longer needed at workflow level
                storage_service=self._storage_service,
                guardrail=self._guardrail,
            )

            # Phase 1: Draft (always runs)
            draft_result = await self._run_draft_phase(ctx, user_input)
            ctx.draft_content = draft_result.content

            # Phase 2: Evaluation
            eval_result = await self._run_evaluation_phase(ctx, user_input)
            ctx.evaluation_content = eval_result.content

            # Phase 3: Refactor (now receives user_input)
            refactor_result = await self._run_refactor_phase(ctx, user_input)
            ctx.refined_content = refactor_result.content

            # Mark complete
            self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

            logger.info(
                "Workflow completed",
                session_id=self._session_id,
            )

            return OrchestratorResult(
                state=self._state,
                plan_content=ctx.draft_content,
                evaluation_content=ctx.evaluation_content,
                refined_content=ctx.refined_content,
            )

    # =========================================================================
    # Public API
    # =========================================================================

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request(
        self,
        user_input: str,
    ) -> OrchestratorResult:
        """
        Process a QA plan generation request.

        Main entry point for the pipeline. Runs through:
        1. Input Guardrail validation (via draft agent)
        2. Draft generation with MCP context
        3. Evaluation
        4. Refactor

        Args:
            user_input: User's request text

        Returns:
            OrchestratorResult with final state and all generated content

        Raises:
            Exception: Re-raises non-guardrail exceptions after logging
        """
        logger.info(
            "Processing QA plan request",
            session_id=self._session_id,
            input_length=len(user_input),
        )

        try:
            return await self._execute_workflow(user_input)

        except InputGuardrailTripwireTriggered as e:
            logger.info(
                "Guardrail rejected request",
                session_id=self._session_id,
                guardrail_result=str(e.guardrail_result),
            )
            rejection = self._extract_rejection(e)
            self._state = self._state.with_phase(OrchestratorPhase.REJECTED)
            return OrchestratorResult(state=self._state, rejection=rejection)

        except Exception as e:
            logger.error(
                "Orchestrator processing failed",
                session_id=self._session_id,
                error=str(e),
            )
            self._state = self._state.with_error(str(e))
            raise

        finally:
            await self._dispose_engine()

    async def process_request_stream(
        self,
        user_input: str,
        event_filter: StreamEventFilter = StreamEventFilter.default(),
    ) -> AsyncIterator[OrchestrationEvent]:
        """
        Process a QA plan generation request with streaming output.

        UPDATED (Stage 8): Each phase now creates its own agent-scoped session
        for isolated conversation history.

        Yields events/chunks as they are generated by each phase.
        Crucial for UI responsiveness during long-running plan generation.

        Args:
            user_input: User's request text
            event_filter: Filter for stream events

        Yields:
            Enriched OrchestrationEvent objects

        Raises:
            InputGuardrailTripwireTriggered: If guardrail rejects the request
            Exception: Re-raises other exceptions after logging
        """
        logger.info(
            "Processing QA plan request (streaming)",
            session_id=self._session_id,
            input_length=len(user_input),
        )

        try:
            # NOTE: Removed shared session creation
            # Each phase now creates its own isolated session
            sequence_counter = 0

            async with self._create_mcp_context() as mcp_servers:
                ctx = WorkflowContext(
                    session_id=self._session_id,
                    mcp_servers=mcp_servers,
                    db_session=None,  # No longer needed at workflow level
                    storage_service=self._storage_service,
                    guardrail=self._guardrail,
                )

                # Phase 1: Draft (streaming with isolated session)
                self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
                logger.info(
                    "Phase 1 (streaming): Starting Draft Agent with isolated session",
                    session_id=self._session_id,
                    agent_type=AgentType.DRAFT.value,
                )

                draft_session = create_agent_scoped_session(
                    workflow_session_id=self._session_id,
                    agent_type=AgentType.DRAFT,
                )
                draft_agent = create_draft_agent(
                    mcp_servers=ctx.mcp_servers,
                    storage_service=ctx.storage_service,
                    session_id=ctx.session_id,  # Artifact storage uses workflow session
                    input_guardrails=[ctx.guardrail],
                )

                draft_stream = Runner.run_streamed(
                    draft_agent, user_input, session=draft_session
                )
                async for event in process_stream_events(
                    stream=draft_stream.stream_events(),
                    phase=OrchestratorPhase.DRAFT,
                    session_id=self._session_id,
                    event_filter=event_filter,
                    sequence_start=sequence_counter,
                ):
                    sequence_counter = event.sequence
                    yield event

                # Phase 2: Evaluation (streaming with isolated session)
                self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
                logger.info(
                    "Phase 2 (streaming): Starting Evaluation Agent with isolated session",
                    session_id=self._session_id,
                    agent_type=AgentType.EVALUATION.value,
                )

                eval_session = create_agent_scoped_session(
                    workflow_session_id=self._session_id,
                    agent_type=AgentType.EVALUATION,
                )
                eval_agent = create_evaluation_agent(
                    mcp_servers=ctx.mcp_servers,
                    storage_service=ctx.storage_service,
                    session_id=ctx.session_id,  # Artifact storage uses workflow session
                )

                # eval_prompt = f"{user_input}\n\nEvaluate the QA plan that was generated."
                eval_stream = Runner.run_streamed(
                    eval_agent, user_input, session=eval_session
                )
                async for event in process_stream_events(
                    stream=eval_stream.stream_events(),
                    phase=OrchestratorPhase.EVALUATE,
                    session_id=self._session_id,
                    event_filter=event_filter,
                    sequence_start=sequence_counter,
                ):
                    sequence_counter = event.sequence
                    yield event

                # Phase 3: Refactor (streaming with isolated session)
                self._state = self._state.with_phase(OrchestratorPhase.REFINE)
                logger.info(
                    "Phase 3 (streaming): Starting Refactor Agent with isolated session",
                    session_id=self._session_id,
                    agent_type=AgentType.REFACTOR.value,
                )

                refactor_session = create_agent_scoped_session(
                    workflow_session_id=self._session_id,
                    agent_type=AgentType.REFACTOR,
                )
                refactor_agent = create_refactor_agent(
                    mcp_servers=ctx.mcp_servers,
                    storage_service=ctx.storage_service,
                    session_id=ctx.session_id,  # Artifact storage uses workflow session
                )

                # refactor_prompt = f"{user_input}\n\nRefactor the QA plan based on evaluation feedback."
                refactor_stream = Runner.run_streamed(
                    refactor_agent, user_input, session=refactor_session
                )
                async for event in process_stream_events(
                    stream=refactor_stream.stream_events(),
                    phase=OrchestratorPhase.REFINE,
                    session_id=self._session_id,
                    event_filter=event_filter,
                    sequence_start=sequence_counter,
                ):
                    sequence_counter = event.sequence
                    yield event

                self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)
                logger.info("Streaming completed", session_id=self._session_id)

                # Emit final phase completed event if filter allows
                # process_stream_events emits PHASE_STARTED and PHASE_COMPLETED for each run
                # If we want a global workflow completed event, we could add it here
                if event_filter.include_phase_events:
                    from qm_app.services.qa_service.qa_plan_service.orchestration.stream_handler import create_phase_event
                    from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import StreamEventType

                    phase_data = create_phase_event(OrchestratorPhase.COMPLETED, is_start=False)
                    sequence_counter += 1
                    yield OrchestrationEvent(
                        event_type=StreamEventType.PHASE_COMPLETED,
                        phase=OrchestratorPhase.COMPLETED,
                        session_id=self._session_id,
                        sequence=sequence_counter,
                        data=phase_data,
                    )

        except InputGuardrailTripwireTriggered:
            logger.info("Guardrail rejected (streaming)", session_id=self._session_id)
            self._state = self._state.with_phase(OrchestratorPhase.REJECTED)
            raise

        except Exception as e:
            logger.error("Streaming failed", session_id=self._session_id, error=str(e))
            self._state = self._state.with_error(str(e))
            raise

        finally:
            await self._dispose_engine()


# =============================================================================
# Factory Function
# =============================================================================


def create_orchestrator(
    config_service: "ConfigurationService",
    session_id: Optional[str] = None,
) -> QAPlanOrchestrator:
    """
    Factory function to create QAPlanOrchestrator.

    Usage:
        orchestrator = create_orchestrator(get_config_service())

        # Full workflow (default)
        result = await orchestrator.process_request("Generate QA plan for MSTR-12345")
    """
    mcp_config = MCPConfig.from_config(config_service)
    session_config = SessionConfig.from_config(config_service)

    return QAPlanOrchestrator(
        mcp_config=mcp_config,
        session_config=session_config,
        session_id=session_id,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "QAPlanOrchestrator",
    "OrchestratorResult",
    "create_orchestrator",
]
