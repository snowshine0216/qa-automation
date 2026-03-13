"""
Enhanced QA Agent with Handoff-Based Multi-Agent Workflow

This module implements a handoff-based multi-agent workflow:
1. QA Lead Agent (Orchestrator): Fetches and categorizes Jira issues
2. Analysis Agent: Analyzes each category in parallel (spawned via async tool)
3. Report Writer Agent: Synthesizes analyses and saves markdown report

Key Features:
- Handoff-based agent transitions following OpenAI Agents SDK patterns
- Parallel analysis of categories using asyncio.gather
- MCP server integration for Atlassian and GitHub data access
- Single entry point for the complete workflow

Design Reference: https://openai.github.io/openai-agents-python/handoffs/
"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field
from agents import Agent, Runner, function_tool, handoff
from agents.extensions.handoff_prompt import RECOMMENDED_PROMPT_PREFIX

# Assuming Django setup is handled elsewhere or in notebook
from qm_app.services.jira_service.jira_base_service import JiraBaseService

# Import shared utilities
from qm_app.services.shared import (
    create_github_mcp,
    create_atlassian_mcp,
    StdioRedirectContext,
    SimpleModelFactory,
)


# =============================================================================
# Data Models
# =============================================================================


class JiraIssueSummary(BaseModel):
    """Summary of a Jira issue with key fields"""
    key: str
    summary: str
    priority: str
    status: str


class JiraIssuesCategory(BaseModel):
    """A single category grouping related issues"""
    category: str = Field(
        description="A clear, descriptive category name"
    )
    issue_keys: List[str] = Field(
        description="List of issue keys belonging to this category"
    )
    priority: str = Field(
        description="Priority of the category"
    )
    reason: str = Field(
        description="Explanation of why these issues are grouped together"
    )


class JiraIssuesCategories(BaseModel):
    """Container for multiple issue categories"""
    categories: List[JiraIssuesCategory] = Field(
        description="List of distinct categories grouping the issues"
    )


class TechnicalRisk(BaseModel):
    """A technical risk identified during analysis"""
    risk_id: str = Field(description="Short identifier, e.g. 'R1'")
    description: str = Field(description="Brief risk description", max_length=250)
    severity: str = Field(description="High or Medium")
    affected_issues: List[str] = Field(description="Issue keys affected")


class TestScenario(BaseModel):
    """A concrete exploratory test scenario targeting a specific defect"""
    title: str = Field(description="Short scenario title")
    target_defect: str = Field(description="Defect key this scenario targets")
    steps: List[str] = Field(description="Action steps (3-5 max)")
    verify: str = Field(description="Verification statement")


class DefectEntry(BaseModel):
    """A defect with its status and priority from JIRA"""
    defect_id: str = Field(description="Jira issue key")
    summary: str = Field(description="One-line summary")
    status: str = Field(description="Current status")
    priority: str = Field(description="Priority from JIRA")
    notes: str = Field(description="Brief note on fix/PR or concern")


class CategoryAnalysis(BaseModel):
    """Concise analysis result for a single category"""
    category_name: str = Field(description="Category name")
    defects: List[DefectEntry] = Field(description="Defects in this category")
    technical_risks: List[TechnicalRisk] = Field(
        description="Top 2-3 risks only",
        max_length=3,
    )
    test_scenarios: List[TestScenario] = Field(
        description="1-2 test scenarios",
        max_length=2,
    )
    summary: str = Field(description="2-3 sentence summary")


class AnalysisResultsInput(BaseModel):
    """Input model for handoff to Report Writer with analysis results"""
    analyses: List[CategoryAnalysis] = Field(
        description="List of category analyses to synthesize"
    )
    feature_key: str = Field(
        description="The original feature issue key"
    )


class ReportOutput(BaseModel):
    """Output from Report Writer Agent"""
    filepath: str = Field(description="Path to saved markdown report")
    summary: str = Field(description="Brief summary of the report")


# =============================================================================
# Tool Definitions - Shared Executor
# =============================================================================


@function_tool
def execute_analysis_script(script: str, data: str) -> str:
    """
    Execute a Python analysis script to offload heavy context processing.

    Use this tool when you have large amounts of data (many comments,
    issue descriptions) that need to be processed or summarized before
    analysis. This helps manage context window size.

    Args:
        script: Python code to execute. Modules are PRE-LOADED (no imports needed):
               - 'data': Your input data (the data argument)
               - 'json': json module for parsing/dumping
               - 're': regex module
               - 'Counter', 'defaultdict': from collections
               - 'statistics': statistics module
               Set 'result' variable for output. DO NOT use import statements.
        data: JSON string of data to process (e.g., issue details, comments)

    Returns:
        The 'result' variable from script execution as string

    Example script (NO IMPORTS - modules are pre-loaded in scope):
        '''
        issues = json.loads(data)
        total_comments = sum(len(i.get("comments", [])) for i in issues)
        result = json.dumps({
            "total_comments": total_comments,
            "key_themes": ["theme1", "theme2"]
        })
        '''
    """
    import json as json_module
    import re as re_module
    import collections as collections_module
    import statistics as statistics_module

    safe_globals = {
        "__builtins__": {
            "len": len, "sum": sum, "max": max, "min": min,
            "sorted": sorted, "enumerate": enumerate, "zip": zip,
            "map": map, "filter": filter, "list": list, "dict": dict,
            "set": set, "tuple": tuple, "str": str, "int": int,
            "float": float, "bool": bool, "range": range, "print": print,
            "abs": abs, "round": round, "any": any, "all": all,
            "isinstance": isinstance, "type": type,
        },
        "json": json_module,
        "re": re_module,
        "collections": collections_module,
        "statistics": statistics_module,
        "Counter": collections_module.Counter,
        "defaultdict": collections_module.defaultdict,
        "data": data,
        "result": None,
    }

    try:
        exec(script, safe_globals)
        result = safe_globals.get("result")
        return "No result set. Make sure to set the 'result' variable." if result is None else str(result)
    except Exception as e:
        return f"Execution error: {str(e)}"


# =============================================================================
# Tool Definitions - QA Lead Tools
# =============================================================================


@function_tool
async def jira_fetch_batch_summary(issue_key: str) -> List[JiraIssueSummary]:
    """
    Fetches a summary of defects linked to or parented by the given issue.

    Args:
        issue_key: The Jira issue key (e.g., 'BCIN-6518')

    Returns:
        List of JiraIssueSummary objects containing key, summary, priority, and status
    """
    try:
        jira_service = JiraBaseService().get_jira_service()
        jql_query = f'issuetype = Defect AND (parent = "{issue_key}" OR issue in linkedIssues("{issue_key}")) '
        print(f"Executing JQL: {jql_query}")

        issues = jira_service.search_issues(
            jql_str=jql_query,
            maxResults=False,
            fields=['summary', 'priority', 'status']
        )

        return [
            JiraIssueSummary(
                key=issue.key,
                summary=issue.fields.summary,
                priority=getattr(issue.fields.priority, 'name', 'None'),
                status=getattr(issue.fields.status, 'name', 'None'),
            )
            for issue in issues
        ]
    except Exception as e:
        print(f"Error fetching issues for {issue_key}: {str(e)}")
        raise Exception(f"Failed to fetch issues for {issue_key}: {str(e)}")


# =============================================================================
# Agent Instructions
# =============================================================================


QA_LEAD_INSTRUCTION = f"""{RECOMMENDED_PROMPT_PREFIX}

You are a QA Lead expert at analyzing feature quality by examining defects.

Your task is to:
1. Extract the issue key from the user's input
2. Call jira_fetch_batch_summary to fetch all related defects
3. Analyze the defects and group them into MULTIPLE meaningful categories
4. Call run_parallel_category_analysis to analyze all categories in parallel
5. Hand off to the Report Writer to generate the final report

## Categorization Guidelines:

- **Create MULTIPLE distinct categories** - do NOT put all issues in one category
- Group issues based on common patterns such as:
  * Functional area (e.g., "UI Layout", "Data Validation", "API Integration")
  * Root cause (e.g., "Configuration Issues", "Logic Errors", "Edge Cases")
  * Impact area (e.g., "Performance", "Security", "User Experience")
  * Component (e.g., "Grid Component", "Form Validation", "Authentication")

- Each category should contain issues that share similar characteristics
- Aim for 1-7 categories depending on the diversity of issues
- Provide a clear, concise reason for each grouping

## Category Naming:
- Use descriptive, specific names (Good: "Grid Column Sizing Issues", Bad: "Grid Problems")
- Be concise but informative
- Focus on what the issues have in common

## Workflow:
1. Fetch issues using jira_fetch_batch_summary
2. Categorize them into JiraIssuesCategories
3. Call run_parallel_category_analysis with the categories
4. Once analysis is complete, hand off to Report Writer with the results
"""


FEATURE_ANALYST_INSTRUCTION = """You are a Feature Analyst. Produce a CONCISE risk assessment.

## Your deliverables (CategoryAnalysis format):

### 1. Defect entries
For EACH issue in your category, produce a DefectEntry with:
- defect_id, one-line summary, current status
- priority: Use the EXACT priority value from the JIRA issue data (e.g., Critical, Major, Minor, Trivial).
  Do NOT invent or override the priority — always use the value fetched from JIRA.
- one-sentence note on fix/PR or remaining concern

### 2. Top 2-3 Technical Risks ONLY
Apply 20/80 rule — identify only the vital few risks. For each:
- **Description**: ONE SENTENCE ONLY, 20-50 words maximum. State what breaks, when, and user impact.
- **Severity**: High or Medium (skip Low)
- **Affected issues**: List issue keys

**CRITICAL:** If your description exceeds 50 words or uses multiple sentences, it will be REJECTED. Count your words.

Example (correct style):
```
description: "Users undo prompted reports in pause mode and prompts reappear unexpectedly, corrupting undo/redo expectations and causing data loss."
severity: "High"
affected_issues: ["BCIN-7287", "BCIN-6936"]
```

### 3. 1-2 Exploratory Test Scenarios
Each scenario targets a specific defect with:
- Short title
- 3-5 concrete action steps
- 1-2 verification points

### 4. Constraints
- Do NOT duplicate test scenarios from JIRA descriptions
- Focus on exploratory, edge-case testing
- Be concise — no padding prose


## Analysis Workflow:
1. Use Atlassian tools to fetch issue details (summary, description, comments, status, priority)
2. Look for related GitHub PRs in issue comments
3. Use GitHub tools to check PRs and fetch code changes (exclude .css, .html, .json, .yml, .yaml, .lock, .min.js, .min.css, .map)
4. Walk through PR changes to identify technical risks and e2e test scenarios
5. If data is large, use execute_analysis_script to extract key facts
6. Keep descriptions concise — 2-3 sentences per risk/mitigation

"""


REPORT_WRITER_INSTRUCTION = f"""{RECOMMENDED_PROMPT_PREFIX}

You are a QA Report Writer. Your job is to produce a **concise, scannable** risk report.

## IMPORTANT — Before writing the report:

You MUST use the `execute_analysis_script` tool to compute the Priority Summary statistics.
Pass the full analysis results JSON as data and use a script like this:

```
issues = json.loads(data)
priority_counts = defaultdict(lambda: {{"total": 0, "closed": 0, "open": 0}})
for cat in issues:
    for defect in cat.get("defects", []):
        p = defect.get("priority", "Unknown")
        s = defect.get("status", "")
        priority_counts[p]["total"] += 1
        if s.lower() in ("done", "closed", "resolved", "completed"):
            priority_counts[p]["closed"] += 1
        else:
            priority_counts[p]["open"] += 1
result = json.dumps(dict(priority_counts))
```

Use the output to populate the Priority Summary table in the report.

## CRITICAL — Priority Summary Table Rules:
- **ONLY include rows where Total > 0**
- Do NOT show rows with all zeros (e.g., "Critical | 0 | 0 | 0")
- If a priority has no defects, completely omit that row from the table

## STRICT FORMAT — Follow this exact structure:

```
# QA Risk Report: <FEATURE_KEY> (<Short Feature Title>)

**Date:** YYYY-MM-DD
**Feature:** [<FEATURE_KEY>](https://jira.link) "<feature summary>"

---

## 1. Executive Summary

<3-5 sentences MAX. State the overall risk level, list the top 2-3 concerns
as a numbered list, and end with a one-line verdict.>

### Priority Summary

| Priority | Total | Closed | Open |
| :--- | :---: | :---: | :---: |
| Critical | X | X | X |
| Major | X | X | X |
| Minor | X | X | X |
| Trivial | X | X | X |


---

## 2. Defect Analysis

### 2.1 Resolved Defects

| Defect ID | Summary | Priority | Status | Verification Notes |
| :--- | :--- | :---: | :---: | :--- |
| **<ID>** | <one-line> | <JIRA priority> | Done | <one-line note on fix/PR> |

### 2.2 Open / To Do Defects (Critical Attention Needed)

| Defect ID | Summary | Priority | Status | Notes |
| :--- | :--- | :---: | :---: | :--- |
| **<ID>** | <one-line> | <JIRA priority> | To Do | <one-line concern> |

---

## 3. Risk Assessment

### 🔴 High Risk: <Title>
- **Risk:** <Single sentence, 20-50 words. What breaks, when, and user impact.>
- **Affected:** <BCIN-1234, BCIN-5678>

**Example (follow this style exactly):**
```
### 🔴 High Risk: Template Undo Behavior in Pause Mode
- **Risk:** Users undo prompted reports in pause mode and prompts reappear unexpectedly, corrupting undo/redo state and causing data loss.
- **Affected:** BCIN-7287, BCIN-6936
```

### 🟡 Medium Risk: <Title>
- **Risk:** <Single sentence, 20-50 words. What breaks, when, and user impact.>
- **Affected:** <BCIN-1234>

---

## 4. Exploratory Testing Advice

#### Scenario 1: <Title> (Targeting <DEFECT_ID>)
1. <action step>
2. <action step>
3. <action step>
4. **Verify**: <expected outcome>

#### Scenario 2: ...
<Max 4 scenarios total.>
```

## HARD CONSTRAINTS:
- **Total report MUST be under 100 lines of markdown.**
- Use **tables** for defect listings, NOT prose paragraphs.
- The **Priority** column must reflect the JIRA priority exactly — do NOT invent priorities.
- The **Priority Summary** table MUST be computed using `execute_analysis_script` — do NOT guess the counts.
- **CRITICAL:** In the Priority Summary table, ONLY show rows where Total > 0. Do NOT include any priority levels with 0 defects.
- Use emoji risk indicators: 🔴 High, 🟡 Medium, 🟢 Low.
- Do NOT include a "Cross-Category Insights" section.
- Do NOT include a full "Risk Summary Table" section.
- Do NOT include a "Mitigation" field for risks - removed to reduce verbosity.
- Do NOT repeat information across sections.
- **CRITICAL:** Each risk's **Risk** field MUST be EXACTLY ONE SENTENCE, 20-50 words. NO EXCEPTIONS.
- Count words before writing. If >50 words, rewrite shorter.
- Each test scenario: max 4 numbered steps + 1 verify line.
- Ruthlessly cut verbosity. Single sentences only for risks.

## Workflow:
1. Parse the analysis results from the handoff input
2. Use execute_analysis_script to compute priority counts for the Priority Summary table
3. Generate markdown following the STRICT FORMAT above
4. Use save_report_to_file to save the report
5. Return the filepath and a brief summary
"""


# =============================================================================
# Analysis Agent Factory
# =============================================================================


def create_feature_analyst_agent(
    model,
    category: JiraIssuesCategory,
    github_mcp,
    atlassian_mcp,
) -> Agent:
    """
    Create a Feature Analyst agent for a specific category.

    Args:
        model: LLM model instance
        category: The category to analyze
        github_mcp: GitHub MCP server instance
        atlassian_mcp: Atlassian MCP server instance

    Returns:
        Configured Agent instance
    """
    category_context = f"""
## Category Assignment
- **Category**: {category.category}
- **Priority**: {category.priority}
- **Issues**: {', '.join(category.issue_keys)}
- **Initial Grouping Reason**: {category.reason}

Analyze these specific issues and provide your CategoryAnalysis.
"""
    return Agent(
        name=f"FeatureAnalyst_{category.category.replace(' ', '_')[:20]}",
        model=model,
        instructions=FEATURE_ANALYST_INSTRUCTION + category_context,
        tools=[execute_analysis_script],
        mcp_servers=[github_mcp, atlassian_mcp],
        output_type=CategoryAnalysis,
    )


# =============================================================================
# Parallel Analysis Runner
# =============================================================================


async def analyze_single_category(
    category: JiraIssuesCategory,
    model,
    github_mcp,
    atlassian_mcp,
) -> CategoryAnalysis:
    """Analyze a single category using Feature Analyst agent."""
    agent = create_feature_analyst_agent(
        model=model,
        category=category,
        github_mcp=github_mcp,
        atlassian_mcp=atlassian_mcp,
    )

    input_prompt = f"""
Analyze the following category of issues:

Category: {category.category}
Priority: {category.priority}
Issues: {', '.join(category.issue_keys)}
Grouping Reason: {category.reason}
"""
    with StdioRedirectContext():
        result = await Runner.run(agent, input_prompt)

    return result.final_output


async def run_parallel_analysis_internal(
    categories: List[JiraIssuesCategory],
    model,
) -> List[CategoryAnalysis]:
    """
    Run parallel analysis for all categories.

    Args:
        categories: List of categories to analyze
        model: LLM model instance

    Returns:
        List of CategoryAnalysis results
    """
    github_server = create_github_mcp(timeout_seconds=120.0)
    atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)

    async with github_server as github_mcp, atlassian_server as atlassian_mcp:
        tasks = [
            analyze_single_category(
                category=cat,
                model=model,
                github_mcp=github_mcp,
                atlassian_mcp=atlassian_mcp,
            )
            for cat in categories
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        successful_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"Error analyzing category {categories[i].category}: {result}")
            else:
                successful_results.append(result)

        return successful_results


# Global variable to hold model reference for tool access
_current_model = None


def _create_parallel_analysis_tool(model):
    """Factory to create the parallel analysis tool with model closure."""

    @function_tool
    async def run_parallel_category_analysis(categories_json: str) -> str:
        """
        Run parallel analysis for all categories.

        This tool spawns multiple Feature Analyst agents in parallel,
        each analyzing one category. The agents have access to MCP servers
        (Atlassian, GitHub) and the execute_analysis_script tool.

        Args:
            categories_json: JSON string of JiraIssuesCategories format
                Example: {"categories": [{"category": "...", "issue_keys": [...], ...}]}

        Returns:
            JSON string of List[CategoryAnalysis] results
        """
        try:
            data = json.loads(categories_json)
            categories = JiraIssuesCategories(**data)

            print(f"\n🔄 Starting parallel analysis for {len(categories.categories)} categories...")

            results = await run_parallel_analysis_internal(
                categories=categories.categories,
                model=model,
            )

            print(f"✅ Completed analysis for {len(results)} categories\n")

            # Serialize results for handoff
            return json.dumps(
                [r.model_dump() for r in results],
                indent=2
            )
        except Exception as e:
            return json.dumps({"error": str(e)})

    return run_parallel_category_analysis


# =============================================================================
# Report Writer Tools
# =============================================================================


def _create_save_report_tool(output_dir: str):
    """Factory to create the save report tool with output directory closure."""

    @function_tool
    def save_report_to_file(
        report_content: str,
        feature_key: str,
    ) -> str:
        """
        Save the markdown report to a file.

        Args:
            report_content: The markdown report content
            feature_key: The feature issue key for naming

        Returns:
            JSON with filepath and status
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"qa_risk_report_{feature_key}_{timestamp}.md"
            filepath = output_path / filename

            filepath.write_text(report_content)

            return json.dumps({
                "status": "success",
                "filepath": str(filepath),
                "message": f"Report saved successfully to {filepath}"
            })
        except Exception as e:
            return json.dumps({
                "status": "error",
                "error": str(e)
            })

    return save_report_to_file


# =============================================================================
# Agent Factory Functions
# =============================================================================


def create_report_writer_agent(model, output_dir: str) -> Agent:
    """Create Report Writer agent for synthesis and file output."""
    return Agent(
        name="ReportWriter",
        model=model,
        instructions=REPORT_WRITER_INSTRUCTION,
        tools=[execute_analysis_script, _create_save_report_tool(output_dir)],
        output_type=ReportOutput,
    )


def create_qa_lead_agent(
    model,
    report_writer_agent: Agent,
    output_dir: str,
) -> Agent:
    """
    Create QA Lead agent (orchestrator) with handoffs configured.

    Args:
        model: The LLM model to use
        report_writer_agent: The Report Writer agent for handoff
        output_dir: Directory for output files

    Returns:
        Configured Agent instance with handoffs
    """
    # Create the parallel analysis tool with model closure
    parallel_analysis_tool = _create_parallel_analysis_tool(model)

    # Create handoff to Report Writer
    report_writer_handoff = handoff(
        agent=report_writer_agent,
        tool_description_override=(
            "Hand off to Report Writer to synthesize the analysis results "
            "into a comprehensive markdown report. Call this after "
            "run_parallel_category_analysis completes with the analysis results."
        ),
    )

    return Agent(
        name="QALead",
        model=model,
        instructions=QA_LEAD_INSTRUCTION,
        tools=[jira_fetch_batch_summary, parallel_analysis_tool],
        handoffs=[report_writer_handoff],
        output_type=None,  # Final output comes from Report Writer
    )


# =============================================================================
# Main Entry Point
# =============================================================================


async def run_qa_analysis_workflow(
    issue_key: str,
    model_name: str = "azure/5.1",
    output_dir: str = "./output",
) -> ReportOutput:
    """
    Run the complete QA analysis workflow using handoff-based multi-agent system.

    Flow:
    1. QA Lead fetches and categorizes issues
    2. QA Lead calls parallel analysis tool to spawn Feature Analyst agents
    3. QA Lead hands off to Report Writer with results
    4. Report Writer generates and saves markdown report

    Args:
        issue_key: The feature issue key to analyze (e.g., 'BCIN-6634')
        model_name: LLM model name (default: 'azure/5.1')
        output_dir: Directory for output report (default: './output')

    Returns:
        ReportOutput with filepath and summary
    """
    # Create model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    print("=" * 80)
    print("QA ANALYSIS WORKFLOW - Handoff-Based Multi-Agent System")
    print("=" * 80)
    print(f"\nIssue Key: {issue_key}")
    print(f"Model: {model_name}")
    print(f"Output Dir: {output_dir}\n")

    # Create agents (Report Writer first, then QA Lead with handoff)
    report_writer = create_report_writer_agent(
        model=bundle.model,
        output_dir=output_dir,
    )

    qa_lead = create_qa_lead_agent(
        model=bundle.model,
        report_writer_agent=report_writer,
        output_dir=output_dir,
    )

    # Build input prompt
    input_prompt = f"""
Analyze all the defects under feature {issue_key}.

"""

    print("🚀 Starting QA Lead Agent...")
    print("-" * 40)

    # Run the workflow
    result = await Runner.run(qa_lead, input_prompt)

    print("-" * 40)
    print("✅ Workflow Complete!")

    final = result.final_output

    # Handoff chains may return str instead of ReportOutput — normalize
    if isinstance(final, ReportOutput):
        return final

    if isinstance(final, str):
        # Try to parse as JSON (ReportOutput shape)
        try:
            data = json.loads(final)
            if isinstance(data, dict) and "filepath" in data:
                return ReportOutput(**data)
        except (json.JSONDecodeError, ValueError):
            pass

        # Fall back: the report content was returned as raw text
        # Save it ourselves using the same naming convention
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"qa_risk_report_{issue_key}_{timestamp}.md"
        filepath = output_path / filename
        filepath.write_text(final)
        return ReportOutput(
            filepath=str(filepath),
            summary=f"Report saved (fallback) for {issue_key}",
        )

    raise TypeError(
        f"Unexpected final_output type: {type(final).__name__}. "
        f"Expected ReportOutput or str."
    )


# =============================================================================
# Utility Functions
# =============================================================================


def print_categorization_results(categories: JiraIssuesCategories):
    """Pretty print the categorization results"""
    print("\n" + "=" * 80)
    print(f"CATEGORIZATION RESULTS - {len(categories.categories)} Categories Found")
    print("=" * 80 + "\n")

    for i, cat in enumerate(categories.categories, 1):
        print(f"Category {i}: {cat.category}")
        print(f"  Issues ({len(cat.issue_keys)}): {', '.join(cat.issue_keys)}")
        print(f"  Reason: {cat.reason}")
        print()


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import sys
    import django
    from django.conf import settings
    from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
    from langfuse import get_client

    # ========================================================================
    # Configuration - Edit these values to customize
    # ========================================================================
    ISSUE_KEY = "BCIN-7044"  # Change this to analyze different issues
    MODEL_NAME = "azure/5.1"  # Change this to use different models
    OUTPUT_DIR = "./outputs"  # Change this to customize output location

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

    # Set up Django environment

    LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
    LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
    LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL
    OpenAIAgentsInstrumentor().instrument()
    langfuse = get_client()

    # ========================================================================
    # Main Execution Function
    # ========================================================================
    async def main():
        """Main execution function for the QA Lead agent workflow"""
        try:
            result = await run_qa_analysis_workflow(
                issue_key=ISSUE_KEY,
                model_name=MODEL_NAME,
                output_dir=OUTPUT_DIR,
            )

            print("\n" + "=" * 80)
            print("FINAL RESULT")
            print("=" * 80)
            print(f"📄 Report saved to: {result.filepath}")
            print(f"📝 Summary: {result.summary}")
            print("=" * 80)

        except KeyboardInterrupt:
            print("\n\nAnalysis interrupted by user.")
            sys.exit(1)
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    # ========================================================================
    # Run with asyncio
    # ========================================================================
    print("Starting async execution...")
    asyncio.run(main())
