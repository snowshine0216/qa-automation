"""
QA Agent Parser - LLM-based URL/Reference Extraction

This module tests the LLM's ability to parse natural language input and extract:
- Confluence page URLs (various formats)
- GitHub PR references (full URLs or short form like owner/repo#123)
- JIRA issue keys (like BCIN-7044, DE-12345)

Purpose: Evaluate LLM parsing accuracy against a test dataset.
"""

import asyncio
import json
import os
from typing import List

from pydantic import BaseModel, Field
from agents import Agent, Runner

# Import shared utilities
from qm_app.services.shared import SimpleModelFactory


# =============================================================================
# Data Models
# =============================================================================


class QAPlanInput(BaseModel):
    """Parsed references extracted from natural language input."""

    confluence_links: List[str] = Field(
        default_factory=list,
        description="Confluence page URLs extracted from input",
    )
    github_prs: List[str] = Field(
        default_factory=list,
        description="GitHub PR URLs or identifiers (e.g., owner/repo#123)",
    )
    jira_issue_keys: List[str] = Field(
        default_factory=list,
        description="JIRA issue keys (e.g., BCIN-1234)",
    )
    raw_input: str = Field(description="Original user input text")


# =============================================================================
# Agent Instructions
# =============================================================================
QA_ORCHESTRATOR_INSTRUCTION = """
You are a URL/Reference Parser specialized in extracting structured information from natural language.

## Your Task:
Parse the user's input and extract ALL references of the following types:

### 1. Confluence Page URLs
- Look for URLs containing "confluence" or "atlassian.net/wiki"
- Common patterns:
  * https://confluence.example.com/display/SPACE/Page+Title
  * https://confluence.example.com/wiki/spaces/SPACE/pages/12345/Page+Title
  * https://myteam.atlassian.net/wiki/spaces/ENG/pages/98765/API+Design
- Extract the COMPLETE URL including query parameters if present
- Remove trailing punctuation (commas, periods)

### 2. GitHub PR References
- Look for GitHub pull request references in two formats:
  * Full URL: https://github.com/owner/repo/pull/123
  * Short form: owner/repo#123
- ALWAYS normalize to short form: owner/repo#123
- Examples:
  * https://github.com/microstrategy/web-dossier/pull/4567 → microstrategy/web-dossier#4567
  * microstrategy/web-dossier#4567 → microstrategy/web-dossier#4567

### 3. JIRA Issue Keys
- Look for JIRA issue keys in format: PROJECT-NUMBER
- Pattern: 2-10 uppercase letters, hyphen, 1-6 digits
- Examples: BCIN-7044, DE-12345, PROJ-999
- Do NOT extract keys that appear inside URLs (like jira.example.com/browse/KEY-123)
- Only extract keys from plain text

## Important Rules:
1. **Deduplication**: If the same reference appears multiple times, include it only once
2. **Normalization**:
   - GitHub PRs: Always use short form (owner/repo#123)
   - URLs: Remove trailing punctuation
3. **Ignore non-relevant URLs**: Skip URLs that are not Confluence or GitHub PRs
4. **Case sensitivity**: JIRA keys are case-sensitive
5. **Sort output**: Sort each list alphabetically for consistency

## Output Format:
Return a structured JSON object with three arrays:
- confluence_links: List of Confluence URLs
- github_prs: List of GitHub PRs in short form (owner/repo#123)
- jira_issue_keys: List of JIRA issue keys

If no references of a type are found, return an empty array for that type.
"""


# =============================================================================
# Parser Agent
# =============================================================================


def create_qa_orchestrator_agent_parser(model) -> Agent:
    """
    Create the parser agent that extracts references from natural language input.

    Args:
        model: LLM model instance

    Returns:
        Agent configured for parsing
    """
    return Agent(
        name="QAOrchestrator",
        model=model,
        instructions=QA_ORCHESTRATOR_INSTRUCTION,
        output_type=QAPlanInput,
    )


# =============================================================================
# Main Parser Function
# =============================================================================


async def parse_qa_plan_input(
    user_input: str,
    model_name: str = "azure/5.1",
) -> QAPlanInput:
    """
    Parse natural language input to extract Confluence links, GitHub PRs, and JIRA keys.

    Args:
        user_input: Natural language input containing references
        model_name: LLM model name (default: 'azure/5.1')

    Returns:
        QAPlanInput with extracted references
    """
    # Create model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    # Create parser agent
    parser_agent = create_qa_orchestrator_agent_parser(model=bundle.model)

    # Run parser
    result = await Runner.run(parser_agent, user_input)

    # Extract output
    final_output = result.final_output

    if isinstance(final_output, QAPlanInput):
        return final_output
    elif isinstance(final_output, dict):
        return QAPlanInput(**final_output)
    elif isinstance(final_output, str):
        # Try to parse as JSON
        try:
            data = json.loads(final_output)
            return QAPlanInput(**data)
        except (json.JSONDecodeError, ValueError):
            pass

    raise TypeError(
        f"Unexpected output type: {type(final_output).__name__}. "
        f"Expected QAPlanInput."
    )


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import django
    from django.conf import settings

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    django.setup()

    # ========================================================================
    # Configuration
    # ========================================================================
    TEST_INPUTS = [
        "Create a QA plan based on https://confluence.example.com/display/PROJ/Feature for BCIN-7044",
        "PR: microstrategy/web-dossier#123 and https://github.com/org/repo/pull/456",
        "JIRA issues: BCIN-1234, DE-5678, PROJ-999",
    ]
    MODEL_NAME = "azure/5.1"

    # ========================================================================
    # Main Execution
    # ========================================================================
    async def main():
        """Run parser on sample inputs."""
        print("=" * 80)
        print("QA AGENT PARSER - Testing LLM URL/Reference Extraction")
        print("=" * 80)
        print(f"Model: {MODEL_NAME}\n")

        for i, test_input in enumerate(TEST_INPUTS, 1):
            print(f"\n{'─' * 80}")
            print(f"Test {i}/{len(TEST_INPUTS)}")
            print(f"{'─' * 80}")
            print(f"Input: {test_input}\n")

            try:
                result = await parse_qa_plan_input(
                    user_input=test_input,
                    model_name=MODEL_NAME,
                )

                print("✅ Parsed Successfully:")
                print(f"  Confluence Links: {result.confluence_links}")
                print(f"  GitHub PRs: {result.github_prs}")
                print(f"  JIRA Keys: {result.jira_issue_keys}")

            except Exception as e:
                print(f"❌ Error: {str(e)}")
                import traceback
                traceback.print_exc()

        print(f"\n{'=' * 80}")
        print("✅ All tests complete!")
        print(f"{'=' * 80}\n")

    # Run with asyncio
    asyncio.run(main())
