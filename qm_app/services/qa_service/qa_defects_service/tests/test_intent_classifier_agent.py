"""
Tests for IntentClassifierAgent.

File: qm_app/services/qa_service/qa_defects_service/tests/test_intent_classifier_agent.py

Tests for v3 design:
- Tests create_intent_classifier_agent factory
- Tests classify_user_intent helper function
- Tests agent configuration and tool attachment

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md - Section 6
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)


# =============================================================================
# IntentClassifierAgent Factory Tests
# =============================================================================


class TestIntentClassifierAgentFactory:
    """Tests for create_intent_classifier_agent factory function."""

    @pytest.fixture
    def mock_config_service(self):
        """Mock configuration service."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent.get_config_service"
        ) as mock:
            mock_service = MagicMock()
            mock_service.get_config.return_value = {
                "qa_defects": {
                    "intent": {"model": "meta-llama/llama-3.3-70b-instruct"}
                }
            }
            mock.return_value = mock_service
            yield mock

    @pytest.fixture
    def mock_template_service(self):
        """Mock Jinja2 template service."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent.Jinja2PromptTemplateService"
        ) as mock:
            mock.load_jinja2_template.return_value = "You are an Intent Classifier..."
            yield mock

    def test_create_intent_classifier_agent(
        self, mock_config_service, mock_template_service
    ):
        """Test agent factory creates valid agent."""
        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            create_intent_classifier_agent,
        )

        agent = create_intent_classifier_agent()

        assert agent.name == "IntentClassifierAgent"
        assert agent.output_type == UserIntent
        # Verify tool is attached
        assert len(agent.tools) == 1
        assert any(
            "extract_issue_key" in str(tool) for tool in agent.tools
        )

    def test_agent_uses_correct_model(
        self, mock_config_service, mock_template_service
    ):
        """Test agent uses model from config."""
        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            create_intent_classifier_agent,
        )

        agent = create_intent_classifier_agent()

        # Model should be loaded from config
        assert agent.model == "meta-llama/llama-3.3-70b-instruct"

    def test_agent_loads_template(
        self, mock_config_service, mock_template_service
    ):
        """Test agent loads system prompt from Jinja2 template."""
        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            create_intent_classifier_agent,
            PROMPT_FILE,
            TEMPLATE_NAME,
        )

        create_intent_classifier_agent()

        # Verify template was loaded with correct parameters
        mock_template_service.load_jinja2_template.assert_called_once_with(
            prompt_file=PROMPT_FILE,
            template_name=TEMPLATE_NAME,
            context={},
        )


# =============================================================================
# classify_user_intent Tests
# =============================================================================


class TestClassifyUserIntent:
    """Integration tests for classify_user_intent function."""

    @pytest.fixture
    def mock_agent_runner(self):
        """Mock the Agent Runner."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent.Runner"
        ) as mock:
            yield mock

    @pytest.fixture
    def mock_agent_factory(self):
        """Mock the agent factory."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent.create_intent_classifier_agent"
        ) as mock:
            mock.return_value = MagicMock()
            yield mock

    @pytest.mark.asyncio
    async def test_classify_feature_analysis_intent(
        self, mock_agent_runner, mock_agent_factory
    ):
        """Test classification of feature analysis intent."""
        # Setup mock response
        mock_result = MagicMock()
        mock_result.final_output = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            scenario="SCENARIO_1_FEATURE_LINK",
            jira_url="https://jira.company.com/browse/BCDA-7522",
            issue_keys=["BCDA-7522"],
            defect_scope="OPEN",
        )
        mock_agent_runner.run = AsyncMock(return_value=mock_result)

        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            classify_user_intent,
        )

        result = await classify_user_intent(
            "Analyze open defects under https://jira.company.com/browse/BCDA-7522"
        )

        assert result.intent_type == "FEATURE_ANALYSIS"
        assert result.issue_keys == ["BCDA-7522"]
        assert result.defect_scope == "OPEN"

    @pytest.mark.asyncio
    async def test_classify_issue_analysis_intent(
        self, mock_agent_runner, mock_agent_factory
    ):
        """Test classification of issue analysis intent."""
        mock_result = MagicMock()
        mock_result.final_output = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            scenario="SCENARIO_2_SINGLE_ISSUE",
            issue_keys=["ABC-123", "ABC-124"],
        )
        mock_agent_runner.run = AsyncMock(return_value=mock_result)

        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            classify_user_intent,
        )

        result = await classify_user_intent("Analyze ABC-123, ABC-124")

        assert result.intent_type == "ISSUE_ANALYSIS"
        assert result.issue_keys == ["ABC-123", "ABC-124"]

    @pytest.mark.asyncio
    async def test_classify_jql_analysis_intent(
        self, mock_agent_runner, mock_agent_factory
    ):
        """Test classification of JQL analysis intent."""
        mock_result = MagicMock()
        mock_result.final_output = UserIntent(
            intent_type="JQL_ANALYSIS",
            scenario="SCENARIO_3_JQL",
            raw_user_jql="project = ABC AND status = Open",
        )
        mock_agent_runner.run = AsyncMock(return_value=mock_result)

        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            classify_user_intent,
        )

        result = await classify_user_intent(
            "Analyze issues under jql: project = ABC AND status = Open"
        )

        assert result.intent_type == "JQL_ANALYSIS"
        assert result.raw_user_jql == "project = ABC AND status = Open"

    @pytest.mark.asyncio
    async def test_classify_reject_intent(
        self, mock_agent_runner, mock_agent_factory
    ):
        """Test classification of unsupported request."""
        mock_result = MagicMock()
        mock_result.final_output = UserIntent(
            intent_type="REJECT",
            reject_reason="I can help with QA defect analysis. Please provide a Jira feature link, issue keys, or JQL query.",
        )
        mock_agent_runner.run = AsyncMock(return_value=mock_result)

        from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
            classify_user_intent,
        )

        result = await classify_user_intent("What's the weather today?")

        assert result.intent_type == "REJECT"
        assert result.reject_reason is not None
        assert result.is_valid_intent() is False


# =============================================================================
# Extract Issue Key Tool Tests
# =============================================================================


async def invoke_tool(tool, **kwargs):
    """Helper to invoke a FunctionTool with proper JSON input."""
    import json
    return await tool.on_invoke_tool(ctx=None, input=json.dumps(kwargs))


class TestExtractIssueKeyFromUrlTool:
    """Tests for the URL extraction tool integration."""

    @pytest.mark.asyncio
    async def test_tool_extracts_key_from_browse_url(self):
        """Test extraction from standard browse URL."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://company.atlassian.net/browse/BCDA-7997"
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"

    @pytest.mark.asyncio
    async def test_tool_extracts_key_from_issues_url(self):
        """Test extraction from issues URL format."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://company.atlassian.net/issues/BCDA-7997"
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"

    @pytest.mark.asyncio
    async def test_tool_handles_invalid_url(self):
        """Test graceful handling of URL without issue key."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://google.com"
        )

        assert result.success is False
        assert result.issue_key is None

    @pytest.mark.asyncio
    async def test_tool_handles_query_parameter_url(self):
        """Test extraction from URL with issue key in query parameter."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://company.atlassian.net/browse?selectedIssue=BCDA-7997"
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"

    @pytest.mark.asyncio
    async def test_tool_normalizes_case(self):
        """Test that issue key is normalized to uppercase."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        # Even if URL has lowercase, result should be uppercase
        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://company.atlassian.net/browse/bcda-7997"
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"
