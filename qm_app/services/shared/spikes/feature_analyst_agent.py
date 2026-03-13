"""
Feature Analyst Agent - Multi-Agent System for Issue Analysis

This spike implements a multi-agent workflow that:
1. Takes categorized Jira issues as input
2. Spawns parallel Feature Analyst agents (one per category)
3. Each analyst reads issue details, comments, priority, status
4. Analyzes technical risks and key checkpoints (20/80 rule)
5. Generates example test steps
6. Final WritePlan agent synthesizes all outputs into MD file

Design Reference: docs/feature_analyst_design.md
"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List

from pydantic import BaseModel, Field
from agents import Agent, Runner, function_tool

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
    risk_id: str = Field(description="Unique identifier for the risk")
    description: str = Field(description="Clear description of the technical risk")
    severity: str = Field(description="Critical, High, Medium, or Low")
    affected_issues: List[str] = Field(description="Issue keys affected by this risk")
    mitigation: str = Field(description="Recommended mitigation approach")


class KeyCheckpoint(BaseModel):
    """A key checkpoint requiring attention"""
    checkpoint_id: str = Field(description="Unique identifier")
    description: str = Field(description="What needs to be checked")
    priority: str = Field(description="Must-have, Should-have, or Nice-to-have")
    rationale: str = Field(description="Why this checkpoint is important (20/80 focus)")


class ExampleTestStep(BaseModel):
    """An example test step for verification"""
    step_number: int = Field(description="Step order number")
    action: str = Field(description="Action to perform")
    expected_result: str = Field(description="Expected outcome")
    related_issue: str = Field(description="Related issue key")


class CategoryAnalysis(BaseModel):
    """Analysis result for a single category"""
    category_name: str = Field(description="Name of the category analyzed")
    technical_risks: List[TechnicalRisk] = Field(
        description="Technical risks following 20/80 rule (top risks first)"
    )
    key_checkpoints: List[KeyCheckpoint] = Field(
        description="Key checkpoints for attention"
    )
    example_test_steps: List[ExampleTestStep] = Field(
        description="Example test steps for verification"
    )
    summary: str = Field(description="Brief summary of findings")


class FeatureAnalysisReport(BaseModel):
    """Complete feature analysis report"""
    categories: List[CategoryAnalysis] = Field(
        description="Analysis for each category"
    )
    executive_summary: str = Field(
        description="High-level summary following 20/80 rule"
    )
    generated_at: str = Field(description="Timestamp of generation")


# =============================================================================
# Code Executor Tool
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

    # Controlled globals for sandboxed execution
    # Modules are pre-loaded in scope, no import needed in script
    safe_globals = {
        "__builtins__": {
            "len": len,
            "sum": sum,
            "max": max,
            "min": min,
            "sorted": sorted,
            "enumerate": enumerate,
            "zip": zip,
            "map": map,
            "filter": filter,
            "list": list,
            "dict": dict,
            "set": set,
            "tuple": tuple,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "range": range,
            "print": print,
            "abs": abs,
            "round": round,
            "any": any,
            "all": all,
            "isinstance": isinstance,
            "type": type,
        },
        # Pre-loaded modules (use directly, no import needed)
        "json": json_module,
        "re": re_module,
        "collections": collections_module,
        "statistics": statistics_module,
        "Counter": collections_module.Counter,
        "defaultdict": collections_module.defaultdict,
        # Input data
        "data": data,
        "result": None,
    }

    try:
        exec(script, safe_globals)
        result = safe_globals.get("result")
        if result is None:
            return "No result set. Make sure to set the 'result' variable."
        return str(result)
    except Exception as e:
        return f"Execution error: {str(e)}"


# =============================================================================
# Agent Instructions
# =============================================================================

FEATURE_ANALYST_INSTRUCTION = """You are a Feature Analyst specializing in risk assessment and quality planning.

Your task is to analyze a category of Jira issues and provide:

## 1. Technical Risks (20/80 Rule)
Identify the TOP technical risks that represent 20% of issues causing 80% of potential problems.
- Focus on severity and impact
- Consider dependencies and ripple effects
- Provide clear mitigation strategies

## 2. Key Checkpoints
Identify the CRITICAL checkpoints that need focused attention:
- Must-have: Non-negotiable quality gates
- Should-have: Important but flexible
- Nice-to-have: Polish items if time permits

## 3. Example Test Steps
Provide ACTIONABLE test steps:
- Clear actions
- Expected results
- Linked to specific issues

## Analysis Workflow:
1. Use Atlassian tools to fetch full issue details (summary, description, comments, status)
2. Use GitHub tools to check related PRs or commits if available
3. If you have many comments/descriptions, use execute_analysis_script to summarize
4. Apply 20/80 thinking: what's the vital few vs trivial many?

## Output Format:
Provide your analysis in the CategoryAnalysis structured format.
"""

WRITE_PLAN_INSTRUCTION = """You are a QA Report Writer specializing in executive summaries.

Your task is to synthesize multiple category analyses into a cohesive markdown report.

## Report Structure:
1. Executive Summary (20/80 focus - what matters most)
2. Category-by-Category Analysis
3. Cross-Category Insights
4. Recommended Test Focus Areas
5. Risk Summary Table

## Guidelines:
- Lead with the most critical findings
- Use clear, actionable language
- Include issue references
- Apply 20/80 rule: highlight vital few risks

Generate a well-formatted markdown report.
"""

ORCHESTRATOR_INSTRUCTION = """You are an Analysis Orchestrator managing parallel feature analysis.

Your job is to:
1. Receive categorized issue data
2. Hand off each category to a Feature Analyst agent for parallel processing
3. Collect results and prepare for synthesis

For each category in the input, call the appropriate handoff to spawn analysis.
"""


# =============================================================================
# Agent Factory Functions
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
    # Prepare category context for the agent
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


def create_write_plan_agent(model) -> Agent:
    """
    Create a WritePlan agent for report synthesis.

    Args:
        model: LLM model instance

    Returns:
        Configured Agent instance
    """
    return Agent(
        name="WritePlanAgent",
        model=model,
        instructions=WRITE_PLAN_INSTRUCTION,
        output_type=None,  # Returns markdown string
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
    """
    Analyze a single category using Feature Analyst agent.

    Args:
        category: Category to analyze
        model: LLM model instance
        github_mcp: GitHub MCP server (context managed)
        atlassian_mcp: Atlassian MCP server (context managed)

    Returns:
        CategoryAnalysis result
    """
    agent = create_feature_analyst_agent(
        model=model,
        category=category,
        github_mcp=github_mcp,
        atlassian_mcp=atlassian_mcp,
    )

    # Build input prompt
    input_prompt = f"""
Analyze the following category of issues:

Category: {category.category}
Priority: {category.priority}
Issues: {', '.join(category.issue_keys)}
Grouping Reason: {category.reason}

Please:
1. Fetch details for each issue using Atlassian tools
2. Check for related GitHub activity if applicable
3. Identify technical risks (20/80 rule)
4. Define key checkpoints
5. Provide example test steps
"""

    with StdioRedirectContext():
        result = await Runner.run(agent, input_prompt)

    return result.final_output


async def run_parallel_analysis(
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
    # Create MCP servers
    github_server = create_github_mcp(timeout_seconds=120.0)
    atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)

    async with github_server as github_mcp, atlassian_server as atlassian_mcp:
        # Run all category analyses in parallel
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

        # Filter out exceptions and return successful results
        successful_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                print(f"Error analyzing category {categories[i].category}: {result}")
            else:
                successful_results.append(result)

        return successful_results


# =============================================================================
# Report Generation
# =============================================================================


async def generate_report(
    analyses: List[CategoryAnalysis],
    model,
) -> str:
    """
    Generate final markdown report from category analyses.

    Args:
        analyses: List of CategoryAnalysis results
        model: LLM model instance

    Returns:
        Markdown report string
    """
    # Serialize analyses for the write agent
    analyses_json = json.dumps(
        [a.model_dump() for a in analyses],
        indent=2
    )

    agent = create_write_plan_agent(model)

    input_prompt = f"""
Synthesize the following category analyses into a comprehensive markdown report:

```json
{analyses_json}
```

Generate a well-structured markdown report following the 20/80 rule.
"""

    result = await Runner.run(agent, input_prompt)
    return result.final_output


def save_report(report: str, output_dir: str) -> str:
    """
    Save the report to a markdown file.

    Args:
        report: Markdown report content
        output_dir: Directory to save the report

    Returns:
        Path to saved file
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"feature_analysis_{timestamp}.md"
    filepath = output_path / filename

    filepath.write_text(report)
    return str(filepath)


# =============================================================================
# Main Entry Point
# =============================================================================


async def run_feature_analysis(
    categories: JiraIssuesCategories,
    model_name: str = "azure/5.1",
    output_dir: str = "./output",
) -> str:
    """
    Run complete feature analysis workflow.

    Args:
        categories: Categorized Jira issues
        model_name: LLM model name
        output_dir: Directory for output report

    Returns:
        Path to generated markdown report
    """

    # Create model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    print(f"Starting feature analysis for {len(categories.categories)} categories...")
    print(f"Model: {model_name}")
    print()

    # Run parallel analysis
    print("Phase 1: Parallel category analysis...")
    analyses = await run_parallel_analysis(
        categories=categories.categories,
        model=bundle.model,
    )
    print(f"Completed analysis for {len(analyses)} categories")
    print()

    # Generate report
    print("Phase 2: Generating synthesis report...")
    report = await generate_report(analyses, bundle.model)
    print("Report generated")
    print()

    # Save report
    print("Phase 3: Saving report...")
    filepath = save_report(report, output_dir)
    print(f"Report saved to: {filepath}")

    return filepath


# =============================================================================
# CLI / Notebook Entry Point
# =============================================================================


if __name__ == "__main__":
    import sys
    import django

    # Django setup
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

    # Example usage with test data
    test_categories = JiraIssuesCategories(
        categories=[
            JiraIssuesCategory(
                category="Grid Layout Issues",
                issue_keys=["BCIN-6594", "BCIN-6577", "BCIN-6560"],
                priority="High",
                reason="Issues related to Modern Grid column sizing and FitToContent"
            ),
            JiraIssuesCategory(
                category="Export Engine Stability",
                issue_keys=["BCVE-5836", "BCVE-5784"],
                priority="Critical",
                reason="Crashes and iterator issues in Excel/PDF export"
            ),
        ]
    )

    async def main():
        try:
            output_path = await run_feature_analysis(
                categories=test_categories,
                model_name="azure/5.1",
                output_dir="./output",
            )
            print(f"\n✅ Analysis complete! Report: {output_path}")
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)

    asyncio.run(main())
