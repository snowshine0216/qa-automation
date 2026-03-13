"""
RCA Pattern Analyzer - Spike Script

This script analyzes RCA (Root Cause Analysis) patterns from Jira defects to:
1. Search Jira issues using a specific JQL query
2. Fetch the first 10 issue keys
3. Read the "Latest Status[Paragraph]" field for each issue
4. Categorize issues by functionality/feature area using LLM and save to Weaviate
5. Save analysis report to Markdown
6. Search verification & evaluation using test cases

Usage:
    source .venv/bin/activate
    python -m qm_app.services.shared.spikes.rca_pattern_analyzer
"""

import os
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Optional


# Setup Django environment before imports
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
import django
django.setup()

from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
from agents import Agent, Runner
from pydantic import BaseModel, Field
from django.conf import settings
from langfuse import get_client
from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.shared import (
    create_atlassian_mcp,
    StdioRedirectContext,
)
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.storage.weaviate.tools import (
    batch_insert_documents_tool,
)
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (

    PropertyConfig,
    WeaviateDataType,
)
# =============================================================================
# Langfuse Setup
# =============================================================================

LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL

OpenAIAgentsInstrumentor().instrument()

langfuse = get_client()


# =============================================================================
# Constants
# =============================================================================

RCA_JQL_QUERY = '''
status = Done
AND type = Defect
AND "affected customers[paragraph]" IS NOT EMPTY
AND created >= "2025-01-01" AND created <= "2025-12-11"
AND resolution = Done
AND resolved >= "2025-09-23" AND resolved <= "2025-12-11"
AND ("Latest Status[Paragraph]" IS NOT EMPTY)
AND project IN (
    "BI-Framework CTC",
    "BI-Engine CTC",
    "BI-Modeling Editors CTC",
    "BI-Dashboards CTC",
    "BI-Visualizations CTC",
    "BI-Integrations CTC"
)
'''.strip().replace('\n', ' ')

LATEST_STATUS_FIELD_ID = "customfield_10050"
MAX_ISSUES_TO_ANALYZE = 10

OUTPUT_DIR = Path(__file__).parent / "output"

RCA_COLLECTION_NAME = "RCAReports"


# =============================================================================
# Pydantic Models for Structured Output
# =============================================================================

class RCAIssue(BaseModel):
    """Model for a single RCA issue."""
    key: str = Field(description="Jira issue key")
    latest_status: str = Field(description="Content of Latest Status[Paragraph] field")


class FunctionalityCategory(BaseModel):
    """Model for a functionality category with associated issues."""
    name: str = Field(description="Name of the functionality/feature area")
    description: str = Field(description="Brief description of this category")
    issue_keys: list[str] = Field(description="List of issue keys in this category")
    common_patterns: list[str] = Field(description="Common patterns identified in this category")


class CategorizationResult(BaseModel):
    """Model for the categorization output."""
    categories: list[FunctionalityCategory] = Field(description="List of functionality categories")
    summary: str = Field(description="Overall summary of RCA patterns")
    recommendations: list[str] = Field(description="Actionable recommendations for improvement")


class EvaluationCheckpoint(BaseModel):
    """Model for a single evaluation checkpoint."""
    name: str = Field(description="Name of the checkpoint")
    score: int = Field(ge=0, le=5, description="Score from 0-5, where 5 is the best")
    reasoning: str = Field(description="Reasoning for the score")


class EvaluationResult(BaseModel):
    """Model for the evaluation output."""
    checkpoints: list[EvaluationCheckpoint] = Field(description="List of evaluation checkpoints with scores")
    total_score: int = Field(description="Total score out of 25")
    overall_assessment: str = Field(description="Overall assessment of the summarization quality")


# =============================================================================
# Pure Helper Functions
# =============================================================================

def build_jql_query() -> str:
    """Return the predefined JQL query for RCA analysis."""
    return RCA_JQL_QUERY


def create_output_directory(output_dir: Path) -> Path:
    """Create output directory if it doesn't exist."""
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def generate_output_filename(timestamp: datetime) -> str:
    """Generate a timestamped output filename."""
    return f"rca_analysis_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"


def format_rca_issues_for_prompt(issues: list[RCAIssue]) -> str:
    """Format RCA issues into a string for LLM prompt."""
    formatted_parts = []
    for issue in issues:
        formatted_parts.append(f"## Issue: {issue.key}\n\n{issue.latest_status}\n")
    return "\n---\n\n".join(formatted_parts)


def build_categorization_prompt(issues_text: str) -> str:
    """Build the prompt for categorization."""
    return f"""You are a QA engineer analyzing Root Cause Analysis (RCA) reports from Jira defects.

Analyze the following RCA entries and categorize them by functionality/feature area.
For each category, identify common patterns and provide actionable recommendations.

## RCA Entries to Analyze:

{issues_text}

## Instructions:
### Step 1: Categorize Issues
1. Group issues by functionality/feature area (e.g., "Export", "Modern Grid", "Iterator Management", etc.)
2. Identify common patterns within each category
3. Provide a concise reason in 1-2 sentences for why they are in grouped together
4. Give actionable recommendations for preventing similar issues for each category

### Step 2: Save Results to Weaviate

After completing the analysis, you MUST save the categorized results to Weaviate storage using the following workflow:

#### Step 2.1: Save Categorized Results
- Use `batch_insert_documents_tool` to save results
- the target collection name is "RCAReports"
- **Context-Chunking Strategy**: Group items by category - issues in the same category should be stored in the same chunk
- One document per category

### Step 2.2: Document Structure for Each Category

For EACH category, create a document with the following SEPARATE fields (NOT as JSON metadata):

**IMPORTANT**: Each property must be passed as a SEPARATE field in extra_properties, NOT as a nested JSON object.

**Individual Properties:**
- **title**: str - Use the category name as the document title (e.g., "Export - Excel Performance")
- **content**: str - Include:
  - Common Pattern: The identified common pattern for this category
  - Category-Level Recommendations: Specific recommendations for this category
- **source_type**: str - Set to "RCA"
- **source_id**: str - Generate a unique ID like "RCA-{{CATEGORY}}-{{TIMESTAMP}}"
- **type**: str - Always set to "rca"
- **category**: List[str] - Hierarchical category path as a list/array
  - Example: ["export", "excel", "performance"]
  - NOT a JSON string, but an actual Python list
- **severity**: str - Severity level based on issue severity in this category
  - Values: "critical" | "high" | "medium" | "low"
- **related_issues**: List[str] - List of Jira issue keys in this category as an array
  - Example: ["BCDA-123", "BCDA-456"]
  - NOT a JSON string, but an actual Python list

**Example Tool Call Structure**:
```python
batch_insert_documents_tool(
    collection_name="RCAReports",
    documents=[
        {{
        "title": "Export - Excel Performance",
            "content": "Common Pattern: Memory leaks in Excel export...\\n\\nRecommendations: 1. Implement streaming...",
            "source_type": "RCA",
            "source_id": "RCA-EXPORT-EXCEL-001",
            "extra_properties": {{
            "type": "rca",
                "category": ["export", "excel", "performance"],  # ✅ Python list
                "severity": "high",
                "related_issues": ["BCDA-123", "BCDA-456"]  # ✅ Python list
            }}
        }}
    ]
)
```

### Failures Handling
- If you receive a pydantic serialization error or tool execution error, you MUST attempt to fix the input and RETRY the operation. 
- Do not give up immediately. Analyze the error payload and correct your tool arguments.
- Ensure category and related_issues are passed as Python lists, NOT JSON strings
- Maximum retry is 3 times

## Markdown Report Output Format

You must output a Markdown report following this EXACT structure:

## Category: [category name]
(Repeat this block for each category)

### Related Issues
[list of related issues]

### Common Pattern
[common pattern]

### Category-Level Recommendations
[category-level recommendations]

## Save To RAG Result
[MANDATORY: Output the result of the saving to Weaviate operation here. State clearly if the batch save was successful and how many documents were created.]

Be thorough and insightful in your analysis AND ensure results are persisted to Weaviate.
"""


def build_evaluation_prompt(categorization_summary: str) -> str:
    """Build the prompt for evaluating the summarization."""
    return f"""You are a senior quality assurance expert evaluating the quality of an RCA pattern summarization.

Evaluate the following summarization output against the 5-point checklist below.
Score each checkpoint from 0-5, where 5 is the best.

## Summarization to Evaluate:

{categorization_summary}

## Evaluation Checkpoints:

1. **Coverage Completeness**: Does the summarization cover all key RCA patterns from the input issues?
2. **Category Clarity**: Are the functionality categories clearly defined and mutually exclusive?
3. **Pattern Identification**: Does it accurately identify common patterns/trends across issues?
4. **Actionable Insights**: Does the summary provide actionable recommendations for improvement?
5. **Conciseness & Readability**: Is the summary concise, well-organized, and easy to understand?

Provide a score (0-5) and reasoning for each checkpoint."""


def write_markdown_report(content: str, output_path: Path) -> None:
    """Write the markdown report to file."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Report saved to: {output_path}")

# =============================================================================
# Async Functions for create collection if not existing
# =============================================================================


async def create_collection_if_not_existing():
    """Create the RCA collection. If it exists, delete and recreate it."""
    service = await get_weaviate_service()

    # Check if collection exists
    if await service.collection_exists(RCA_COLLECTION_NAME):
        print(f"Collection '{RCA_COLLECTION_NAME}' exists. Deleting...")
        await service.delete_collection(RCA_COLLECTION_NAME)
        print(f"Collection '{RCA_COLLECTION_NAME}' deleted.")

    # Create the collection
    print(f"Creating collection '{RCA_COLLECTION_NAME}'...")
    await service.create_collection(
        RCA_COLLECTION_NAME,
        [
            PropertyConfig(
                name="title",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Category name as title",
            ),
            PropertyConfig(
                name="content",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Main content including patterns and recommendations",
            ),
            PropertyConfig(
                name="source_type",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Source type identifier",
            ),
            PropertyConfig(
                name="source_id",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Source identifier",
            ),
            PropertyConfig(
                name="type",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Document type (rca)",
            ),
            PropertyConfig(
                name="category",
                data_type=WeaviateDataType.TEXT_ARRAY,
                vectorize=False,
                description="Hierarchical category path as array (e.g., ['export', 'excel', 'performance'])",
            ),
            PropertyConfig(
                name="severity",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Severity level: critical|high|medium|low",
            ),
            PropertyConfig(
                name="related_issues",
                data_type=WeaviateDataType.TEXT_ARRAY,
                vectorize=False,
                description="List of related Jira issue keys as array",
            ),
        ],
    )
    print(f"Collection '{RCA_COLLECTION_NAME}' created successfully.")


# =============================================================================
# Async Functions for Jira and LLM Operations
# =============================================================================

async def search_rca_issues(jql: str, max_results: int = MAX_ISSUES_TO_ANALYZE) -> list[str]:
    """Search for RCA issues using JQL and return issue keys."""
    search_service = JiraSearchService()
    try:
        result = await search_service.search_issues_async(
            custom_jql=jql,
            fields=["key"],
        )
        issue_keys = result.issue_keys[:max_results]
        print(f"Found {result.total} issues, using first {len(issue_keys)}: {issue_keys}")
        return issue_keys
    finally:
        search_service.close()


async def fetch_issue_latest_status(
    mcp_atlassian,
    issue_key: str,
) -> Optional[str]:
    """Fetch the Latest Status[Paragraph] field for a single issue."""
    try:
        result = await mcp_atlassian.call_tool(
            "jira_get_issue",
            {
                "issue_key": issue_key,
                "fields": LATEST_STATUS_FIELD_ID,
            }
        )
        # Parse the result to extract the field content
        if result and hasattr(result, 'content'):
            for content_item in result.content:
                if hasattr(content_item, 'text'):
                    return content_item.text
        return str(result) if result else None
    except Exception as e:
        print(f"Error fetching {issue_key}: {e}")
        return None


async def fetch_all_rca_issues(
    mcp_atlassian,
    issue_keys: list[str],
) -> list[RCAIssue]:
    """Fetch Latest Status for all issues."""
    issues = []
    for key in issue_keys:
        print(f"Fetching {key}...")
        latest_status = await fetch_issue_latest_status(mcp_atlassian, key)
        if latest_status:
            issues.append(RCAIssue(key=key, latest_status=latest_status))
        else:
            print(f"Warning: No latest status found for {key}")
    return issues


async def categorize_rca_issues(
    issues: list[RCAIssue],
    model_bundle,
) -> str:
    """Use LLM to categorize RCA issues by functionality and save to Weaviate."""
    issues_text = format_rca_issues_for_prompt(issues)
    prompt = build_categorization_prompt(issues_text)

    agent = Agent(
        name="RCA Categorizer",
        model=model_bundle.model,
        instructions="You are a QA engineer expert at analyzing Root Cause Analysis reports. After analysis, you MUST save results to Weaviate storage.",
        tools=[
            batch_insert_documents_tool,
        ],
    )

    with StdioRedirectContext():
        result = await Runner.run(agent, prompt)

    return result.final_output


async def evaluate_summarization(
    categorization: CategorizationResult,
    model_bundle,
) -> EvaluationResult:
    """Use LLM to evaluate the quality of the summarization."""
    # Build the summary text from categorization
    summary_parts = [
        f"## Summary\n{categorization.summary}",
        f"\n## Categories ({len(categorization.categories)} total)",
    ]
    for cat in categorization.categories:
        summary_parts.append(f"- **{cat.name}**: {cat.description}")
        summary_parts.append(f"  - Issues: {', '.join(cat.issue_keys)}")
        summary_parts.append(f"  - Patterns: {', '.join(cat.common_patterns[:3])}")

    summary_parts.append(f"\n## Recommendations")
    for rec in categorization.recommendations:
        summary_parts.append(f"- {rec}")

    categorization_summary = "\n".join(summary_parts)
    prompt = build_evaluation_prompt(categorization_summary)

    agent = Agent(
        name="Summarization Evaluator",
        model=model_bundle.model,
        instructions="You are a senior QA expert evaluating the quality of analysis reports.",
        output_type=EvaluationResult,
    )

    with StdioRedirectContext():
        result = await Runner.run(agent, prompt)

    return result.final_output


# =============================================================================
# Main Orchestration
# =============================================================================

async def run_rca_analysis() -> Path:
    """Main function to run the complete RCA analysis pipeline."""
    timestamp = datetime.now()
    output_dir = create_output_directory(OUTPUT_DIR)

    async def fetch_issue_workflow():
        # Step 1: Search for issues
        print("=" * 60)
        print("Step 1: Searching for RCA issues...")
        print("=" * 60)
        jql = build_jql_query()
        print(f"JQL: {jql[:100]}...")
        issue_keys = await search_rca_issues(jql)

        if not issue_keys:
            raise ValueError("No issues found matching the JQL query")

        # Step 2: Fetch issue details using MCP
        print("\n" + "=" * 60)
        print("Step 2: Fetching issue details...")
        print("=" * 60)

        atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)

        async with atlassian_server as mcp_atlassian:
            issues = await fetch_all_rca_issues(mcp_atlassian, issue_keys)

        print(f"Successfully fetched {len(issues)} issues")
        return issues

    async def categorization_workflow(issues):
        # Step 3: Create Collection if not exists
        print("\n" + "=" * 60)
        print("Step 3: Creating Collection (if needed)...")
        print("=" * 60)
        await create_collection_if_not_existing()

        # Step 4: Categorize issues by functionality using LLM
        print("\n" + "=" * 60)
        print("Step 4: Categorizing issues by functionality...")
        print("=" * 60)

        model_bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/5.1")
        rca_categorization_report = await categorize_rca_issues(issues, model_bundle)

        # # vertex_ai/gemini-2.5-pro
        # evaluation_bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/5.1")

        print("Step 4: Categorizing issues by functionality Result...")
        print("=" * 60)
        print(rca_categorization_report[:100] + '...')

        # Step 5: Generate and save report
        print("\n" + "=" * 60)
        print("Step 5: Saving report...")
        print("=" * 60)

        output_filename = generate_output_filename(timestamp)
        output_path = output_dir / output_filename

        write_markdown_report(rca_categorization_report, output_path)

        print(f"Step 5: Report saved to {output_path}")

    async def evaluation_categorization_workflow():
        pass

        # # Step 4: Evaluate the summarization quality - comment to skip for now
        # print("\n" + "=" * 60)
        # print("Step 4: Evaluating summarization quality...")
        # print("=" * 60)

        # evaluation = await evaluate_summarization(categorization, evaluation_bundle)

        # print(f"Evaluation complete. Total score: {evaluation.total_score}/25")
        # for checkpoint in evaluation.checkpoints:
        #     print(f"  - {checkpoint.name}: {checkpoint.score}/5")

        # Step 6. Evaluate - TODO

    issues = await fetch_issue_workflow()
    # await categorization_workflow(issues)


def main():
    """Entry point for the script."""
    # Apply nest_asyncio for Jupyter compatibility
    # nest_asyncio.apply()

    try:
        output_path = asyncio.run(run_rca_analysis())
        print(f"\nSuccess! Report saved to: {output_path}")
    except Exception as e:
        print(f"\nError during analysis: {e}")
        raise


if __name__ == "__main__":
    main()
