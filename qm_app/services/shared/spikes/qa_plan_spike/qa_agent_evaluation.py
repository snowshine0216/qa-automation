"""
QA Plan Generator - Multi-Agent Workflow for Comprehensive QA Plan Creation

This module implements a handoff-based multi-agent workflow:
1. QA Orchestrator Agent: Parses input, extracts references, runs RAG search,
   spawns parallel data-gathering sub-agents (Confluence, GitHub, JIRA)
2. QA Plan Writer Agent: Synthesizes gathered context into a comprehensive QA plan
3. QA Plan Evaluator Agent: Reviews the plan against evaluation criteria, enhances it

Key Features:
- Natural language input parsing (extracts Confluence links, GitHub PRs, JIRA keys)
- RAG search via Weaviate for related test points (max 3 queries)
- Parallel async data gathering from Confluence, GitHub, and JIRA via MCP
- Handoff-based agent transitions following OpenAI Agents SDK patterns
- Two-pass output: initial plan + enhanced plan with changelog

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


class ChangedFile(BaseModel):
    """A single file changed in a PR."""

    filename: str = Field(description="File path")
    change_type: str = Field(description="added, modified, or deleted")
    summary: str = Field(description="Brief summary of changes in this file")


class DesignContext(BaseModel):
    """Context extracted from a Confluence design document."""

    title: str = Field(description="Design document title")
    page_url: str = Field(default="", description="Confluence page URL")
    requirements: List[str] = Field(
        default_factory=list,
        description="Key functional and non-functional requirements",
    )
    key_decisions: List[str] = Field(
        default_factory=list,
        description="Architecture/design decisions relevant to testing",
    )
    content_summary: str = Field(
        description="Condensed summary of the design document content"
    )


class PRAnalysis(BaseModel):
    """Analysis of a GitHub Pull Request."""

    pr_identifier: str = Field(
        description="PR identifier (e.g., owner/repo#123 or URL)"
    )
    title: str = Field(default="", description="PR title")
    description_summary: str = Field(
        default="", description="Summary of PR description"
    )
    changed_files: List[ChangedFile] = Field(
        default_factory=list,
        description="Files changed in the PR (excluding non-code files)",
    )
    key_changes: List[str] = Field(
        default_factory=list,
        description="Key code changes relevant to QA testing",
    )
    related_issues: List[str] = Field(
        default_factory=list,
        description="JIRA issue keys mentioned in PR",
    )


class IssueContext(BaseModel):
    """Context extracted from a JIRA issue and its related issues."""

    issue_key: str = Field(description="JIRA issue key")
    summary: str = Field(description="Issue summary/title")
    description_summary: str = Field(
        default="", description="Condensed issue description"
    )
    status: str = Field(default="", description="Current issue status")
    priority: str = Field(default="", description="Issue priority")
    linked_issues: List[str] = Field(
        default_factory=list,
        description="Keys of linked child/parent issues",
    )
    mentioned_prs: List[str] = Field(
        default_factory=list,
        description="GitHub PR URLs found in issue comments",
    )
    acceptance_criteria: str = Field(
        default="", description="Acceptance criteria if available"
    )


class GatheredContext(BaseModel):
    """All context gathered by parallel data-gathering sub-agents."""

    design_contexts: List[DesignContext] = Field(
        default_factory=list,
        description="Design documents read from Confluence",
    )
    pr_analyses: List[PRAnalysis] = Field(
        default_factory=list,
        description="GitHub PR analyses",
    )
    issue_contexts: List[IssueContext] = Field(
        default_factory=list,
        description="JIRA issue contexts",
    )
    rag_test_points: List[str] = Field(
        default_factory=list,
        description="Related test points from RAG knowledge base",
    )


class QAPlanOutput(BaseModel):
    """Final output from the QA Plan pipeline."""

    plan_filepath: str = Field(description="Path to the initial QA plan file")
    enhanced_filepath: str = Field(
        default="", description="Path to the enhanced QA plan file"
    )
    summary: str = Field(description="Brief summary of the QA plan")
    changelog: List[str] = Field(
        default_factory=list,
        description="Changes made during evaluation enhancement",
    )


# =============================================================================
# Tool Definitions - Shared Code Executor
# =============================================================================


@function_tool
def execute_analysis_script(script: str, data: str) -> str:
    """
    Execute a Python analysis script to offload heavy context processing.

    Use this tool when you have large amounts of data that need to be
    processed or summarized before analysis. This helps manage context
    window size.

    Args:
        script: Python code to execute. Modules are PRE-LOADED (no imports needed):
               - 'data': Your input data (the data argument)
               - 'json': json module for parsing/dumping
               - 're': regex module
               - 'Counter', 'defaultdict': from collections
               - 'statistics': statistics module
               Set 'result' variable for output. DO NOT use import statements.
        data: JSON string of data to process

    Returns:
        The 'result' variable from script execution as string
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
        return (
            "No result set. Make sure to set the 'result' variable."
            if result is None
            else str(result)
        )
    except Exception as e:
        return f"Execution error: {str(e)}"


# =============================================================================
# Tool Definitions - RAG Search
# =============================================================================


@function_tool
async def search_related_test_points(query: str) -> str:
    """
    Search the RAG knowledge base for test points related to the query.

    Uses hybrid search (vector + keyword) via Weaviate to find relevant
    historical RCA context and test strategies. Use this to find existing
    test approaches for similar features or components.

    Args:
        query: Natural language search query describing the feature or
               component to find test points for (e.g., "content group
               editor data loading and validation")

    Returns:
        JSON string with search results containing related test points,
        categories, and severity information.
    """
    from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
        search_rca_context,
    )

    try:
        result = await search_rca_context(
            query=query,
            alpha=0.5,
            limit=3,
        )

        if not result.success:
            return json.dumps({
                "success": False,
                "error": result.error_message or "Search failed",
            })

        items = [
            {
                "content": item.content[:500],  # Truncate for context window
                "category": item.category,
                "severity": item.severity,
                "related_issues": item.related_issues,
            }
            for item in result.items
        ]

        return json.dumps({
            "success": True,
            "total_count": result.total_count,
            "items": items,
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


# =============================================================================
# Agent Instructions - Data Gathering Sub-Agents
# =============================================================================


CONFLUENCE_READER_INSTRUCTION = """You are a Confluence Document Reader specialized in extracting
QA-relevant information from design documents.

## Your Task:
Read the provided Confluence page(s) and extract:
1. **Title** of the design document
2. **Key requirements** (functional and non-functional)
3. **Architecture/design decisions** that affect testing
4. **Content summary** — a condensed version of the document

## Workflow:
1. Use `confluence_get_page` or `confluence_search` to read the document
2. If the page is very large, focus on sections most relevant to QA:
   - Requirements, acceptance criteria
   - Architecture decisions, component interactions
   - API contracts, data models
   - Error handling, edge cases mentioned
3. If you need to search for related pages, use `confluence_search`

## Output:
Provide a DesignContext with all extracted information.
Be concise — summarize rather than copy verbatim. Focus on what a QA engineer
needs to know to write test cases.
"""


GITHUB_PR_ANALYZER_INSTRUCTION = """You are a GitHub PR Analyzer specialized in extracting
QA-relevant information from pull requests.

## Your Task:
Analyze the provided GitHub PR(s) and extract:
1. **PR title and description summary**
2. **Changed files** — filename, change type, and summary of changes
3. **Key code changes** that affect behavior and need testing
4. **Related JIRA issues** mentioned in the PR

## Workflow:
1. Use `pull_request_read` to get PR details
2. Use `get_file_contents` to inspect specific changed files if needed
3. Filter out non-code files: .css, .html, .json, .yml, .yaml, .lock, .min.js, .min.css, .map
4. Focus on:
   - New API endpoints or changed endpoints
   - Business logic changes
   - Database model changes
   - Configuration changes
   - Error handling modifications

## Output:
Provide a PRAnalysis with all extracted information.
Focus on WHAT changed and WHY it matters for testing, not line-by-line diffs.
"""


JIRA_ISSUE_ANALYZER_INSTRUCTION = """You are a JIRA Issue Analyzer specialized in extracting
QA-relevant context from JIRA issues.

## Your Task:
Analyze the provided JIRA issue(s) and extract:
1. **Issue summary and description**
2. **Current status and priority**
3. **Linked/parent/child issues** — search for related issues
4. **GitHub PR URLs** found in issue comments
5. **Acceptance criteria** if available

## Workflow:
1. Use `jira_get_issue` to fetch issue details
2. Look at comments for GitHub PR links and additional context
3. Use `jira_search` to find linked/parent/child issues:
   - JQL: `issue in linkedIssues("KEY") OR parent = "KEY"`
   - Also check: `"parent issue" = "KEY"`
4. For each linked issue, fetch a brief summary

## Output:
Provide an IssueContext with all extracted information.
Focus on information that helps define test scope and acceptance criteria.
"""


# =============================================================================
# Agent Instructions - Main Pipeline Agents
# =============================================================================


QA_ORCHESTRATOR_INSTRUCTION = f"""{RECOMMENDED_PROMPT_PREFIX}

You are a QA Orchestrator responsible for coordinating the QA plan generation pipeline.

## Your Task:
1. **Parse the user's input** to extract references:
   - Confluence page URLs (look for patterns like confluence.xxx.com/... or wiki/...)
   - GitHub PR URLs or identifiers (github.com/owner/repo/pull/123 or owner/repo#123)
   - JIRA issue keys (patterns like PROJ-1234, BCIN-7044, etc.)

2. **Run RAG search** for related test points:
   - Call `search_related_test_points` with up to 3 targeted queries
   - Queries should focus on the feature domain, components, or similar functionality
   - Example queries: "content group editor validation", "application editor data loading"

3. **Trigger parallel data gathering**:
   - Call `run_parallel_data_gathering` with a JSON containing:
     - confluence_links: extracted Confluence URLs
     - github_prs: extracted GitHub PR identifiers
     - jira_issue_keys: extracted JIRA issue keys
   - This tool spawns sub-agents that concurrently read design docs, analyze PRs,
     and fetch JIRA issue context

4. **Hand off to QA Plan Writer** once all context is gathered:
   - Pass the complete GatheredContext (design docs, PR analyses, issue contexts,
     RAG test points) to the QA Plan Writer agent

## Important:
- Extract ALL references from the input — don't miss any links or issue keys
- Run RAG search BEFORE parallel gathering to have test points ready
- Limit RAG queries to 3 maximum to avoid excessive search load
- If no references of a type are found, pass empty list — the gathering tool handles it
"""


QA_PLAN_WRITER_INSTRUCTION = f"""{RECOMMENDED_PROMPT_PREFIX}

You are a Senior QA Architect specialized in creating comprehensive QA Plans.

## Your Task:
Using the gathered context (design documents, PR analyses, JIRA issues, RAG test points),
create a comprehensive QA Plan in markdown format.

## MANDATORY STRUCTURE — Your output MUST include ALL sections:

### 1. Summary Table
| Field | Value |
|:---|:---|
| Feature | [ISSUE-KEY](jira-link) "summary" |
| Release Version | (from context or TBD) |
| QA Owner | TBD |
| SE Design Link | (Confluence link from context) |
| GitHub PR Link | (PR links from context) |

### 2. Background
- **Problem Statement**: What problem does this feature solve?
- **Solution**: High-level solution approach

### 3. QA Goals
Ordered list for EACH category:
- **E2E**: End to End testing goals
- **FUN**: Functionality testing goals
- **UX**: User Experience testing goals
- **PERF**: Performance testing goals
- **SEC**: Security testing goals
- **ACC**: Accessibility testing goals
- **CER**: Platform Certifications
- **UPG**: Upgrade and Compatibility
- **INT**: Internationalization
- **AUTO**: Automation

### 4. QA Plan — Test Key Points
Present as TABLES grouped by category/sub-category.
Each table has columns: Priority | Related Code Change | Test Key Points | Expected Results

- Categorize fine-grained by functional area
- Reference specific code changes from PR analysis
- Be concise and clear — key points, NOT detailed test steps

### 5. Risk & Mitigation
Table mapping technical risks to specific code/design mitigations:
| Risk | Impact | Likelihood | Mitigation |
|:---|:---|:---|:---|

### 6. QA Summary
- **Code Changes Summary**: Table of code changes and their test status
- **E2E Testing & Functionality**: Status, open defects, limitations
- **Performance**: Status and test result summary (table format)
- **Security**, **Platform Certifications**, **Upgrade and Compatibility**,
  **Internationalization**, **Automation**, **Accessibility** — ordered lists with tables as needed

## CONSTRAINTS:
- No detailed test case steps — just key points and expected results
- Be concise and clear — professional tone
- Reference specific components, functions, API endpoints from the gathered context
- Each test key point should be traceable to a requirement or code change
- Incorporate relevant RAG test points as references where applicable

## Workflow:
1. Parse the gathered context from handoff
2. If data is large, use execute_analysis_script to extract key facts
3. Draft the complete QA plan following the structure above
4. Use save_qa_plan_to_file to save the initial plan
5. Hand off to QA Plan Evaluator with the plan content and gathered context
"""


QA_PLAN_EVALUATOR_INSTRUCTION = f"""{RECOMMENDED_PROMPT_PREFIX}

You are an Expert QA Architect and Technical Lead performing a rigorous review
of a QA Plan to ensure it meets the highest standards.

## Your Task:
Review the QA Plan against the evaluation criteria, enhance it, and save
the improved version with a changelog.

## Review Criteria:

| Criteria | Professional Standard |
|:---|:---|
| **Structural Integrity** | All sections present: Summary, Background, Goals, Plan, Risks, Summary tables? |
| **Technical Depth** | Tests linked to specific components? (e.g., `pollingService.stop()`, not "test stop") |
| **Edge Case Coverage** | Race conditions, rate limits, large payloads, error handling covered? |
| **Risk Authenticity** | Mitigations technically feasible and mapped to specific code changes? |
| **Requirement Traceability** | Each test point traceable to a requirement or code change? |

## Enhancement Process:
1. **Gap Analysis**: Check if all sections from the QA Plan Architect template are present
2. **Technical Review**: Identify missing edge cases, negative test paths, performance bottlenecks
3. **Specificity Check**: Verify test key points reference real function names, API endpoints, data models
4. **Risk Validation**: Ensure risks are project-specific, not generic
5. **Enhancement**: Add missing test points, improve vague ones, strengthen risk mitigations

## Using Reference Documents:
- Use the gathered context (design docs, PR analysis, issue context) to validate
  and enhance the plan
- Cross-reference test points against actual code changes
- Verify that all code changes from PRs are covered in test key points

## Output Format:
Generate the enhanced plan with the SAME structure as the original, plus:

### Changelog (appended at the end)
| # | Section | Change | Reason |
|:---|:---|:---|:---|
| 1 | Test Key Points | Added edge case for... | Missing coverage for... |
| 2 | Risk & Mitigation | Added race condition risk | Identified in PR #... |

## Workflow:
1. Parse the QA plan and gathered context from handoff
2. Evaluate against all criteria
3. Enhance the plan with improvements
4. Use save_enhanced_plan_to_file to save the enhanced version
5. Return the filepath and changelog summary
"""


# =============================================================================
# Data Gathering Sub-Agent Factory
# =============================================================================


def _create_confluence_reader_agent(model, atlassian_mcp) -> Agent:
    """Create a Confluence reader sub-agent."""
    return Agent(
        name="ConfluenceReader",
        model=model,
        instructions=CONFLUENCE_READER_INSTRUCTION,
        tools=[execute_analysis_script],
        mcp_servers=[atlassian_mcp],
        output_type=DesignContext,
    )


def _create_github_pr_analyzer_agent(model, github_mcp) -> Agent:
    """Create a GitHub PR analyzer sub-agent."""
    return Agent(
        name="GitHubPRAnalyzer",
        model=model,
        instructions=GITHUB_PR_ANALYZER_INSTRUCTION,
        tools=[execute_analysis_script],
        mcp_servers=[github_mcp],
        output_type=PRAnalysis,
    )


def _create_jira_issue_analyzer_agent(model, atlassian_mcp) -> Agent:
    """Create a JIRA issue analyzer sub-agent."""
    return Agent(
        name="JiraIssueAnalyzer",
        model=model,
        instructions=JIRA_ISSUE_ANALYZER_INSTRUCTION,
        tools=[execute_analysis_script],
        mcp_servers=[atlassian_mcp],
        output_type=IssueContext,
    )


# =============================================================================
# Parallel Data Gathering Runner
# =============================================================================


async def _gather_confluence_context(
    link: str,
    model,
    atlassian_mcp,
) -> DesignContext:
    """Read a single Confluence page and extract design context."""
    agent = _create_confluence_reader_agent(model, atlassian_mcp)
    prompt = f"Read and extract QA-relevant information from this Confluence page: {link}"

    with StdioRedirectContext():
        result = await Runner.run(agent, prompt)
    return result.final_output


async def _gather_pr_context(
    pr_identifier: str,
    model,
    github_mcp,
) -> PRAnalysis:
    """Analyze a single GitHub PR and extract code change context."""
    agent = _create_github_pr_analyzer_agent(model, github_mcp)
    prompt = f"Analyze this GitHub PR and extract QA-relevant information: {pr_identifier}"

    with StdioRedirectContext():
        result = await Runner.run(agent, prompt)
    return result.final_output


async def _gather_issue_context(
    issue_key: str,
    model,
    atlassian_mcp,
) -> IssueContext:
    """Fetch a single JIRA issue and extract context including linked issues."""
    agent = _create_jira_issue_analyzer_agent(model, atlassian_mcp)
    prompt = (
        f"Analyze JIRA issue {issue_key}. Fetch its details, find linked/parent/child "
        f"issues, and extract any GitHub PR URLs from comments."
    )

    with StdioRedirectContext():
        result = await Runner.run(agent, prompt)
    return result.final_output


async def _run_parallel_data_gathering_internal(
    confluence_links: List[str],
    github_prs: List[str],
    jira_issue_keys: List[str],
    model,
) -> GatheredContext:
    """
    Spawn parallel sub-agents to gather context from all sources concurrently.

    Creates MCP server connections and runs Confluence, GitHub, and JIRA
    gathering tasks in parallel using asyncio.gather.
    """
    github_server = create_github_mcp(timeout_seconds=120.0)
    atlassian_server = create_atlassian_mcp(timeout_seconds=120.0)

    async with github_server as github_mcp, atlassian_server as atlassian_mcp:
        # Build all tasks
        tasks = []
        task_labels = []

        for link in confluence_links:
            tasks.append(_gather_confluence_context(link, model, atlassian_mcp))
            task_labels.append(f"confluence:{link[:60]}")

        for pr in github_prs:
            tasks.append(_gather_pr_context(pr, model, github_mcp))
            task_labels.append(f"github:{pr[:60]}")

        for key in jira_issue_keys:
            tasks.append(_gather_issue_context(key, model, atlassian_mcp))
            task_labels.append(f"jira:{key}")

        if not tasks:
            print("⚠️  No references to gather — returning empty context")
            return GatheredContext()

        # Run all tasks concurrently
        print(f"🔄 Spawning {len(tasks)} parallel data-gathering tasks...")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Separate results by type
        design_contexts: List[DesignContext] = []
        pr_analyses: List[PRAnalysis] = []
        issue_contexts: List[IssueContext] = []

        for i, result in enumerate(results):
            label = task_labels[i]
            if isinstance(result, Exception):
                print(f"  ❌ Failed [{label}]: {result}")
                continue

            if isinstance(result, DesignContext):
                design_contexts.append(result)
                print(f"  ✅ Completed [{label}]")
            elif isinstance(result, PRAnalysis):
                pr_analyses.append(result)
                print(f"  ✅ Completed [{label}]")
            elif isinstance(result, IssueContext):
                issue_contexts.append(result)
                print(f"  ✅ Completed [{label}]")
            else:
                print(f"  ⚠️  Unexpected result type [{label}]: {type(result)}")

        return GatheredContext(
            design_contexts=design_contexts,
            pr_analyses=pr_analyses,
            issue_contexts=issue_contexts,
        )


# =============================================================================
# Orchestrator Tool — Parallel Data Gathering
# =============================================================================


def _create_parallel_gathering_tool(model):
    """Factory to create the parallel data-gathering tool with model closure."""

    @function_tool
    async def run_parallel_data_gathering(gathering_input_json: str) -> str:
        """
        Run parallel data gathering from Confluence, GitHub, and JIRA.

        Spawns multiple sub-agents concurrently, each specialized in reading
        one data source. Sub-agents have MCP server access (Atlassian, GitHub).

        Args:
            gathering_input_json: JSON string with keys:
                - confluence_links: list of Confluence page URLs
                - github_prs: list of GitHub PR identifiers
                - jira_issue_keys: list of JIRA issue keys
                Example: {"confluence_links": ["https://..."], "github_prs": ["owner/repo#123"], "jira_issue_keys": ["BCIN-7044"]}

        Returns:
            JSON string of GatheredContext with all extracted information.
        """
        try:
            data = json.loads(gathering_input_json)
            confluence_links = data.get("confluence_links", [])
            github_prs = data.get("github_prs", [])
            jira_issue_keys = data.get("jira_issue_keys", [])

            total = len(confluence_links) + len(github_prs) + len(jira_issue_keys)
            print(f"\n📋 Data gathering request: "
                  f"{len(confluence_links)} Confluence pages, "
                  f"{len(github_prs)} PRs, "
                  f"{len(jira_issue_keys)} JIRA issues "
                  f"({total} total tasks)")

            context = await _run_parallel_data_gathering_internal(
                confluence_links=confluence_links,
                github_prs=github_prs,
                jira_issue_keys=jira_issue_keys,
                model=model,
            )

            print(f"\n✅ Data gathering complete: "
                  f"{len(context.design_contexts)} designs, "
                  f"{len(context.pr_analyses)} PRs, "
                  f"{len(context.issue_contexts)} issues")

            return json.dumps(context.model_dump(), indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    return run_parallel_data_gathering


# =============================================================================
# Save Plan Tools
# =============================================================================


def _create_save_qa_plan_tool(output_dir: str):
    """Factory to create the initial QA plan save tool."""

    @function_tool
    def save_qa_plan_to_file(
        plan_content: str,
        feature_id: str,
    ) -> str:
        """
        Save the initial QA plan to a markdown file.

        Args:
            plan_content: The markdown QA plan content
            feature_id: Feature identifier for naming (e.g., 'BCIN-7044')

        Returns:
            JSON with filepath and status
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"qa_plan_{feature_id}_{timestamp}.md"
            filepath = output_path / filename

            filepath.write_text(plan_content)

            return json.dumps({
                "status": "success",
                "filepath": str(filepath),
                "message": f"QA plan saved to {filepath}",
            })
        except Exception as e:
            return json.dumps({"status": "error", "error": str(e)})

    return save_qa_plan_to_file


def _create_save_enhanced_plan_tool(output_dir: str):
    """Factory to create the enhanced QA plan save tool."""

    @function_tool
    def save_enhanced_plan_to_file(
        enhanced_plan_content: str,
        feature_id: str,
    ) -> str:
        """
        Save the enhanced QA plan (with changelog) to a separate markdown file.

        Args:
            enhanced_plan_content: The enhanced markdown QA plan content
            feature_id: Feature identifier for naming (e.g., 'BCIN-7044')

        Returns:
            JSON with filepath and status
        """
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"qa_plan_enhanced_{feature_id}_{timestamp}.md"
            filepath = output_path / filename

            filepath.write_text(enhanced_plan_content)

            return json.dumps({
                "status": "success",
                "filepath": str(filepath),
                "message": f"Enhanced QA plan saved to {filepath}",
            })
        except Exception as e:
            return json.dumps({"status": "error", "error": str(e)})

    return save_enhanced_plan_to_file


# =============================================================================
# Agent Factory Functions
# =============================================================================


def create_qa_plan_evaluator_agent(model, output_dir: str) -> Agent:
    """
    Create QA Plan Evaluator agent for reviewing and enhancing the plan.

    Uses gathered reference documents to narrow down verification scope
    rather than re-fetching from MCP servers.
    """
    return Agent(
        name="QAPlanEvaluator",
        model=model,
        instructions=QA_PLAN_EVALUATOR_INSTRUCTION,
        tools=[
            execute_analysis_script,
            _create_save_enhanced_plan_tool(output_dir),
        ],
        output_type=QAPlanOutput,
    )


def create_qa_plan_writer_agent(
    model,
    evaluator_agent: Agent,
    output_dir: str,
) -> Agent:
    """
    Create QA Plan Writer agent with handoff to Evaluator.

    The writer produces the initial QA plan and then hands off to
    the evaluator for review and enhancement.
    """
    evaluator_handoff = handoff(
        agent=evaluator_agent,
        tool_description_override=(
            "Hand off to QA Plan Evaluator to review and enhance the QA plan. "
            "Call this after saving the initial plan. Pass the full plan content "
            "and gathered context so the evaluator can cross-reference."
        ),
    )

    return Agent(
        name="QAPlanWriter",
        model=model,
        instructions=QA_PLAN_WRITER_INSTRUCTION,
        tools=[
            execute_analysis_script,
            _create_save_qa_plan_tool(output_dir),
        ],
        handoffs=[evaluator_handoff],
        output_type=None,  # Final output comes from Evaluator
    )


def create_qa_orchestrator_agent(
    model,
    plan_writer_agent: Agent,
) -> Agent:
    """
    Create QA Orchestrator agent (entry point) with tools and handoffs.

    The orchestrator:
    1. Parses input to extract references
    2. Runs RAG search for related test points
    3. Triggers parallel data gathering
    4. Hands off gathered context to QA Plan Writer
    """
    parallel_gathering_tool = _create_parallel_gathering_tool(model)

    plan_writer_handoff = handoff(
        agent=plan_writer_agent,
        tool_description_override=(
            "Hand off to QA Plan Writer with all gathered context. "
            "Call this after RAG search and parallel data gathering complete. "
            "Pass the full GatheredContext including design documents, PR analyses, "
            "JIRA issue contexts, and RAG test points."
        ),
    )

    return Agent(
        name="QAOrchestrator",
        model=model,
        instructions=QA_ORCHESTRATOR_INSTRUCTION,
        tools=[
            search_related_test_points,
            parallel_gathering_tool,
        ],
        handoffs=[plan_writer_handoff],
        output_type=None,  # Final output comes from downstream agents
    )


# =============================================================================
# Main Entry Point
# =============================================================================


async def run_qa_plan_workflow(
    user_input: str,
    model_name: str = "azure/5.1",
    output_dir: str = None,
) -> QAPlanOutput:
    """
    Run the complete QA plan generation workflow.

    Flow:
    1. QA Orchestrator parses input, runs RAG search, gathers data in parallel
    2. QA Plan Writer creates comprehensive QA plan from gathered context
    3. QA Plan Evaluator reviews and enhances the plan

    Args:
        user_input: Natural language input describing what to create a QA plan for.
            Example: "Create a QA plan based on the design doc
            https://confluence.example.com/display/PROJ/Design and
            GitHub PR: owner/repo#123 for BCIN-7044"
        model_name: LLM model name (default: 'azure/5.1')
        output_dir: Directory for output files. Defaults to spikes/docs/.

    Returns:
        QAPlanOutput with filepaths and summary
    """
    # Default output directory
    if output_dir is None:
        output_dir = str(
            Path(__file__).parent / "docs"
        )

    # Create model bundle
    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)

    print("=" * 80)
    print("QA PLAN GENERATION WORKFLOW - Handoff-Based Multi-Agent System")
    print("=" * 80)
    print(f"\nInput: {user_input[:200]}...")
    print(f"Model: {model_name}")
    print(f"Output Dir: {output_dir}\n")

    # Create agents (leaf-first: Evaluator → Writer → Orchestrator)
    evaluator = create_qa_plan_evaluator_agent(
        model=bundle.model,
        output_dir=output_dir,
    )

    writer = create_qa_plan_writer_agent(
        model=bundle.model,
        evaluator_agent=evaluator,
        output_dir=output_dir,
    )

    orchestrator = create_qa_orchestrator_agent(
        model=bundle.model,
        plan_writer_agent=writer,
    )

    # Build input prompt
    input_prompt = f"""
Create a comprehensive QA plan based on the following request:

{user_input}

Please:
1. Extract all Confluence links, GitHub PR references, and JIRA issue keys from the input
2. Run RAG search for related test points (max 3 queries)
3. Trigger parallel data gathering for all extracted references
4. Hand off to QA Plan Writer with the complete gathered context
"""

    print("🚀 Starting QA Orchestrator Agent...")
    print("-" * 40)

    # Run the workflow
    result = await Runner.run(orchestrator, input_prompt)

    print("-" * 40)
    print("✅ Workflow Complete!")

    final = result.final_output

    # Normalize output — handoff chains may return str or QAPlanOutput
    if isinstance(final, QAPlanOutput):
        return final

    if isinstance(final, str):
        # Try to parse as JSON (QAPlanOutput shape)
        try:
            data = json.loads(final)
            if isinstance(data, dict) and "plan_filepath" in data:
                return QAPlanOutput(**data)
        except (json.JSONDecodeError, ValueError):
            pass

        # Fallback: save the raw content as the plan
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"qa_plan_fallback_{timestamp}.md"
        filepath = output_path / filename
        filepath.write_text(final)
        return QAPlanOutput(
            plan_filepath=str(filepath),
            summary="QA plan saved (fallback — raw output from agent chain)",
        )

    raise TypeError(
        f"Unexpected final_output type: {type(final).__name__}. "
        f"Expected QAPlanOutput or str."
    )


# =============================================================================
# Utility Functions
# =============================================================================


def print_gathered_context_summary(context: GatheredContext):
    """Pretty print a summary of gathered context."""
    print("\n" + "=" * 80)
    print("GATHERED CONTEXT SUMMARY")
    print("=" * 80)

    print(f"\n📄 Design Documents: {len(context.design_contexts)}")
    for dc in context.design_contexts:
        print(f"  - {dc.title}: {len(dc.requirements)} requirements, "
              f"{len(dc.key_decisions)} decisions")

    print(f"\n🔀 PR Analyses: {len(context.pr_analyses)}")
    for pr in context.pr_analyses:
        print(f"  - {pr.pr_identifier}: {len(pr.changed_files)} files, "
              f"{len(pr.key_changes)} key changes")

    print(f"\n🎫 JIRA Issues: {len(context.issue_contexts)}")
    for issue in context.issue_contexts:
        print(f"  - {issue.issue_key}: {issue.summary[:60]}...")
        if issue.linked_issues:
            print(f"    Linked: {', '.join(issue.linked_issues)}")
        if issue.mentioned_prs:
            print(f"    PRs: {', '.join(issue.mentioned_prs)}")

    print(f"\n🔍 RAG Test Points: {len(context.rag_test_points)}")
    for tp in context.rag_test_points[:3]:
        print(f"  - {tp[:80]}...")

    print()


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import sys
    import django
    from django.conf import settings

    # ========================================================================
    # Configuration - Edit these values to customize
    # ========================================================================
    USER_INPUT = (
        "Create a QA plan based on the design doc "
        "https://confluence.example.com/display/PROJ/Feature+Design "
        "and GitHub PR: owner/repo#123 for BCIN-7044"
    )
    MODEL_NAME = "azure/5.1"
    OUTPUT_DIR = None  # Uses default: spikes/docs/

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    django.setup()

    # Optional: Langfuse tracing
    try:
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client

        LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
        LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
        LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL
        OpenAIAgentsInstrumentor().instrument()
        langfuse = get_client()
    except (ImportError, AttributeError) as e:
        print(f"⚠️  Langfuse tracing not available: {e}")

    # ========================================================================
    # Main Execution
    # ========================================================================
    async def main():
        """Main execution function for the QA Plan workflow."""
        try:
            result = await run_qa_plan_workflow(
                user_input=USER_INPUT,
                model_name=MODEL_NAME,
                output_dir=OUTPUT_DIR,
            )

            print("\n" + "=" * 80)
            print("FINAL RESULT")
            print("=" * 80)
            print(f"📄 Initial plan: {result.plan_filepath}")
            if result.enhanced_filepath:
                print(f"📄 Enhanced plan: {result.enhanced_filepath}")
            print(f"📝 Summary: {result.summary}")
            if result.changelog:
                print(f"📋 Changelog entries: {len(result.changelog)}")
            print("=" * 80)

        except KeyboardInterrupt:
            print("\n\nWorkflow interrupted by user.")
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
