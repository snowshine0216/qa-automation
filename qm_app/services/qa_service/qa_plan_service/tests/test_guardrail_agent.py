"""
Unit tests for work relevance guardrail agent.

Tests for create_guardrail_agent and create_work_relevance_guardrail
functions defined in agents/work_relevance_guardrail.py.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
Stage 3 Update: Now uses SimpleModelFactory for model configuration.
"""

import pytest
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import patch, MagicMock

from qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail import (
    create_guardrail_agent,
    create_work_relevance_guardrail,
    GUARDRAIL_PROMPT,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_yaml_content():
    """Sample YAML content for testing with guardrail role."""
    return """
default: litellm

litellm:
  provider: openrouter
  base_url: https://openrouter.ai/api/v1
  api_key_setting: OPENROUTER_API_KEY
  default_model: meta-llama/llama-3.3-70b-instruct
  include_usage: true
  temperature: 0.0
  models:
    - draft: meta-llama/llama-3.3-70b-instruct
    - guardrail: anthropic/claude-sonnet-4.5
    - eval: openai/gpt-5.2
"""


@pytest.fixture
def temp_config_file(sample_yaml_content):
    """Create a temporary config file for testing."""
    with NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        f.write(sample_yaml_content)
        f.flush()
        yield Path(f.name)


@pytest.fixture(autouse=True)
def reset_factory_cache():
    """Reset factory cache before and after each test."""
    SimpleModelFactory.reset_cache()
    yield
    SimpleModelFactory.reset_cache()


@pytest.fixture
def mock_settings():
    """Mock Django settings for API key."""
    with patch(
        'qm_app.services.shared.models.agent_model_config.settings'
    ) as mock_settings:
        mock_settings.OPENROUTER_API_KEY = "test-api-key"
        mock_settings.BASE_DIR = "/tmp"
        yield mock_settings


# =============================================================================
# TestGuardrailPrompt
# =============================================================================


class TestGuardrailPrompt:
    """Tests for GUARDRAIL_PROMPT content."""

    def test_contains_microstrategy(self):
        """Prompt mentions MicroStrategy."""
        assert "MicroStrategy" in GUARDRAIL_PROMPT

    def test_contains_quality_assurance(self):
        """Prompt mentions Quality Assurance."""
        assert "Quality Assurance" in GUARDRAIL_PROMPT

    def test_contains_relevance_instruction(self):
        """Prompt instructs to mark irrelevant as is_relevant=False."""
        assert "is_relevant=False" in GUARDRAIL_PROMPT

    def test_contains_relevant_examples(self):
        """Prompt contains examples of relevant requests."""
        assert "Jira" in GUARDRAIL_PROMPT
        assert "GitHub" in GUARDRAIL_PROMPT
        assert "Confluence" in GUARDRAIL_PROMPT

    def test_contains_irrelevant_examples(self):
        """Prompt contains examples of irrelevant requests."""
        assert "poem" in GUARDRAIL_PROMPT.lower()
        assert "weather" in GUARDRAIL_PROMPT.lower()

    def test_is_strict(self):
        """Prompt emphasizes being strict."""
        assert "STRICT" in GUARDRAIL_PROMPT


# =============================================================================
# TestCreateGuardrailAgent
# =============================================================================


class TestCreateGuardrailAgent:
    """Tests for guardrail agent factory."""

    def test_creates_agent_with_correct_name(self, temp_config_file, mock_settings):
        """Happy path: Agent has correct name."""
        # Preload config into factory
        SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            agent = create_guardrail_agent()
        assert agent.name == "WorkRelevanceGuardrail"

            def test_creates_agent_with_model_from_factory(self, temp_config_file, mock_settings):
        """Happy path: Agent uses model from SimpleModelFactory (LitellmModel)."""
            # Preload config into factory
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            agent = create_guardrail_agent()

            # Agent's model should be a LitellmModel instance
            from agents.extensions.models.litellm_model import LitellmModel
            assert isinstance(agent.model, LitellmModel)

            def test_agent_model_has_provider_prefix(self, temp_config_file, mock_settings):
            """Happy path: Agent's model ID includes provider prefix."""
            # Preload config into factory
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            agent = create_guardrail_agent()

            # Model ID should have provider prefix
            assert "openrouter/" in agent.model.model

            def test_agent_has_instructions(self, temp_config_file, mock_settings):
            """Happy path: Agent has instructions set."""
            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            agent = create_guardrail_agent()
            assert agent.instructions == GUARDRAIL_PROMPT

            def test_agent_has_output_type(self, temp_config_file, mock_settings):
            """Happy path: Agent has output_type set."""
            from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
            WorkRelevanceOutput,
        )

            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o")"guardrail", config_path = temp_config_file)

            agent = create_guardrail_agent()
            assert agent.output_type == WorkRelevanceOutput

            def test_agent_has_model_settings(self, temp_config_file, mock_settings):
            """Happy path: Agent has model settings configured."""
            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            agent = create_guardrail_agent()

            # Agent should have model_settings
            assert agent.model_settings is not None


            # =============================================================================
            # TestCreateWorkRelevanceGuardrail
            # =============================================================================


            class TestCreateWorkRelevanceGuardrail:
            """Tests for guardrail factory function."""

            def test_returns_input_guardrail_object(self, temp_config_file, mock_settings):
            """Happy path: Factory returns InputGuardrail object."""
            from agents import InputGuardrail

            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            guardrail = create_work_relevance_guardrail()
            assert isinstance(guardrail, InputGuardrail)

            def test_guardrail_has_correct_name(self, temp_config_file, mock_settings):
            """Happy path: Guardrail has expected name."""
            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            guardrail = create_work_relevance_guardrail()
            assert guardrail.name == "work_relevance_guardrail"

            def test_guardrail_created_without_config_argument(self, temp_config_file, mock_settings):
            """Happy path: Guardrail is created without AgentModelsConfig argument (Stage 3 change)."""
            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            # Factory no longer requires config argument
            guardrail = create_work_relevance_guardrail()
            assert guardrail is not None


            # =============================================================================
            # TestGuardrailIntegration (with mocked LLM)
            # =============================================================================


            class TestGuardrailIntegrationMocked:
            """Integration tests with mocked LLM responses."""

            @ pytest.mark.asyncio
            async def test_guardrail_passes_relevant_input(self, temp_config_file, mock_settings):
            """
        Happy path: Relevant input passes guardrail.

        This test mocks the Runner.run to return a relevant response
        and tests the guardrail function directly by accessing it.
        """
            from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
            WorkRelevanceOutput,
        )

            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o"), config_path = temp_config_file)

            # Create guardrail (no config argument needed)
            guardrail = create_work_relevance_guardrail()

            # Mock the Runner.run to return relevant output
            mock_result = MagicMock()
            mock_result.final_output = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="Contains Jira ticket reference",
            confidence=0.95,
        )

            with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.Runner.run"
        ) as mock_run:
            mock_run.return_value= mock_result

            # Create mock context and agent
            mock_ctx= MagicMock()
            mock_ctx.context= None
            mock_agent= MagicMock()

            # Call the guardrail's internal function
            guardrail_func= guardrail.guardrail_function
            result= await guardrail_func(
                mock_ctx,
                mock_agent,
                "Generate QA plan for MSTR-12345",
        )

            # Verify result
            assert result.tripwire_triggered is False
            assert result.output_info.is_relevant is True

            @ pytest.mark.asyncio
            async def test_guardrail_blocks_irrelevant_input(self, temp_config_file, mock_settings):
            """
        Negative: Irrelevant input triggers tripwire.

        This test mocks the Runner.run to return an irrelevant response.
        """
            from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
            WorkRelevanceOutput,
        )

            # Preload config
            SimpleModelFactory.create_model_bundle_v2(name="azure/4o", config_path=temp_config_file)

            # Create guardrail (no config argument needed)
            guardrail = create_work_relevance_guardrail()

            # Mock the Runner.run to return irrelevant output
            mock_result = MagicMock()
            mock_result.final_output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="User asking about weather",
            confidence=0.9,
        )

            with patch(
            "qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.Runner.run"
        ) as mock_run:
            mock_run.return_value= mock_result

            # Create mock context and agent
            mock_ctx= MagicMock()
            mock_ctx.context= None
            mock_agent= MagicMock()

            # Call the guardrail's internal function
            guardrail_func= guardrail.guardrail_function
            result= await guardrail_func(
                mock_ctx,
                mock_agent,
                "What's the weather today?",
        )

            # Verify tripwire was triggered
            assert result.tripwire_triggered is True
            assert result.output_info.is_relevant is False


            # =============================================================================
            # TestGuardrailIntegrationWithRealConfig
            # =============================================================================


            class TestGuardrailIntegrationWithRealConfig:
            """Integration tests using the actual config file."""

            def test_create_guardrail_with_real_config(self):
            """Create guardrail using real openai_agent_config.yaml."""
            from agents import InputGuardrail

            guardrail = create_work_relevance_guardrail()

            assert isinstance(guardrail, InputGuardrail)
            assert guardrail.name == "work_relevance_guardrail"

            def test_create_agent_with_real_config(self):
            """Create guardrail agent using real config."""
            from agents.extensions.models.litellm_model import LitellmModel

            agent = create_guardrail_agent()

            assert agent.name == "WorkRelevanceGuardrail"
            assert isinstance(agent.model, LitellmModel)
            # Model should have provider prefix from config
            assert "/" in agent.model.model
