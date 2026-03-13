"""
Tests for Intent Classification Agent.

File: qa_plan_service/tests/test_intent_agent.py
Design Reference: 1_3_INTENT_CLASSIFICATION_AGENT_TDD_DESIGN.md
"""

import json
import pytest


# =============================================================================
# TEST HELPERS
# =============================================================================


async def invoke_tool(tool, **kwargs):
    """Helper to invoke a FunctionTool with proper JSON input."""
    return await tool.on_invoke_tool(ctx=None, input=json.dumps(kwargs))


# =============================================================================
# UNIT TESTS
# =============================================================================


class TestExtractUrlsTool:
    """Tests for extract_urls_tool function tool."""

    @pytest.mark.asyncio
    async def test_extract_urls_tool_single_url(self):
        """IA-01: Tool extracts single URL from text."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        result = await invoke_tool(
            extract_urls_tool,
            text="Check https://github.com/org/repo",
        )
        assert result == ["https://github.com/org/repo"]

    @pytest.mark.asyncio
    async def test_extract_urls_tool_multiple_urls(self):
        """Tool extracts multiple URLs from text."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        text = "See https://jira.com/browse/ABC-123 and https://figma.com/file/xyz"
        result = await invoke_tool(extract_urls_tool, text=text)

        assert len(result) == 2
        assert "https://jira.com/browse/ABC-123" in result
        assert "https://figma.com/file/xyz" in result

    @pytest.mark.asyncio
    async def test_extract_urls_tool_no_urls(self):
        """Tool returns empty list when no URLs found."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        result = await invoke_tool(extract_urls_tool, text="No URLs here")
        assert result == []

    @pytest.mark.asyncio
    async def test_extract_urls_tool_oversized(self):
        """IA-06: Tool returns error for oversized input."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            extract_urls_tool,
        )

        # Create massive input (>100KB)
        huge_text = "x" * (101 * 1024)

        # The SDK catches exceptions and returns error strings
        result = await invoke_tool(extract_urls_tool, text=huge_text)

        # Check that result contains error message about size limit
        assert isinstance(result, str)
        assert "exceeds maximum" in result.lower() or "too large" in result.lower()


class TestValidateUrlTool:
    """Tests for validate_url_tool function tool."""

    @pytest.mark.asyncio
    async def test_validate_url_tool_valid(self):
        """IA-02: Tool validates whitelisted URL."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = await invoke_tool(
            validate_url_tool,
            url="https://company.atlassian.net/wiki/spaces/QA/pages/123",
            whitelist=["*.atlassian.net", "github.com"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "confluence_url"
        assert result["metadata"]["space_key"] == "QA"
        assert result["metadata"]["page_id"] == "123"

    @pytest.mark.asyncio
    async def test_validate_url_tool_invalid(self):
        """IA-03: Tool rejects non-whitelisted URL."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = await invoke_tool(
            validate_url_tool,
            url="https://evil.com/malicious",
            whitelist=["*.atlassian.net"],
        )

        assert result["is_valid"] is False
        assert "not in allowed whitelist" in result["rejection_reason"]

    @pytest.mark.asyncio
    async def test_validate_url_tool_github_pr(self):
        """Tool validates GitHub PR URL with metadata."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = await invoke_tool(
            validate_url_tool,
            url="https://github.com/myorg/myrepo/pull/42",
            whitelist=["github.com"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "github_pr"
        assert result["metadata"]["owner"] == "myorg"
        assert result["metadata"]["repo"] == "myrepo"
        assert result["metadata"]["pr_number"] == "42"

    @pytest.mark.asyncio
    async def test_validate_url_tool_jira(self):
        """Tool validates Jira URL with metadata."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = await invoke_tool(
            validate_url_tool,
            url="https://company.atlassian.net/browse/FEAT-100",
            whitelist=["*.atlassian.net"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "jira_url"
        assert result["metadata"]["issue_key"] == "FEAT-100"

    @pytest.mark.asyncio
    async def test_validate_url_tool_figma(self):
        """Tool validates Figma URL with metadata."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            validate_url_tool,
        )

        result = await invoke_tool(
            validate_url_tool,
            url="https://figma.com/file/abc123/MyDesign?node-id=1:2",
            whitelist=["figma.com"],
        )

        assert result["is_valid"] is True
        assert result["material_type"] == "figma_url"
        assert result["metadata"]["file_key"] == "abc123"
        assert result["metadata"]["node_id"] == "1:2"


class TestCreateIntentAgent:
    """Tests for create_intent_agent factory."""

    def test_create_intent_agent_basic(self):
        """IA-04: Agent factory creates valid agent."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            create_intent_agent,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            IntentConfig,
            URLValidationConfig,
        )
        from qm_app.services.qa_service.qa_plan_service.models.intent import (
            QAPlanIntent,
        )

        intent_config = IntentConfig(model="gpt-4o-mini")
        url_config = URLValidationConfig(whitelist=("*.atlassian.net", "github.com"))

        agent = create_intent_agent(intent_config, url_config)

        assert agent.name == "QAPlanIntentAgent"
        assert agent.model == "gpt-4o-mini"
        assert agent.output_type == QAPlanIntent
        assert len(agent.tools) == 2

    def test_create_intent_agent_prompt_contains_whitelist(self):
        """IA-05: System prompt includes whitelist domains (via Jinja2)."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net, github.com, figma.com")

        assert "*.atlassian.net" in prompt
        assert "github.com" in prompt
        assert "figma.com" in prompt


class TestLoadIntentPrompt:
    """Tests for _load_intent_prompt helper using Jinja2PromptTemplateService."""

    def test_prompt_contains_intent_types(self):
        """Prompt includes all 4 intent types."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "CREATE_QA_PLAN" in prompt
        assert "EDIT_QA_PLAN" in prompt
        assert "UPDATE_TO_CONFLUENCE" in prompt
        assert "REJECT" in prompt

    def test_prompt_contains_focus_areas(self):
        """Prompt includes focus area detection guidance."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "Performance" in prompt
        assert "Security" in prompt
        assert "Mobile" in prompt

    def test_prompt_contains_examples(self):
        """Prompt includes classification examples."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        prompt = _load_intent_prompt("*.atlassian.net")

        assert "Example 1" in prompt
        assert "Example 2" in prompt

    def test_prompt_renders_whitelist_variable(self):
        """Prompt correctly renders the whitelist_str variable via Jinja2."""
        from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
            _load_intent_prompt,
        )

        whitelist = "custom-domain.com, another.org"
        prompt = _load_intent_prompt(whitelist)

        # Verify the Jinja2 variable was replaced
        assert "custom-domain.com" in prompt
        assert "another.org" in prompt
        # Ensure Jinja2 placeholder is not present
        assert "{{ whitelist_str }}" not in prompt
