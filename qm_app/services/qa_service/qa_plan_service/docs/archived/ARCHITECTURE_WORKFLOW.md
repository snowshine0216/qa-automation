# QA Plan Service - Architecture Workflow & Data Flow

## Overview

This document provides a **detailed workflow specification** for the QA Plan Generation System, focusing on **data flow, input/output specifications, and artifact transformations** at each stage. This is the implementation reference for understanding how data moves through the system.

**Key Concepts**:
- 📄 **Artifacts**: Each stage produces/consumes specific artifacts (Markdown files or structured objects)
- 🔄 **Data Transformations**: Clear input → processing → output specifications
- 🔀 **Workflow Routing**: Intent-based routing to CREATE, EDIT, or UPDATE workflows
- 💾 **Storage Layer**: All artifacts saved via `ArtifactStorageService` (local mode for MVP)

---

## Workflow Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         QA PLAN GENERATION SYSTEM                            │
│                         (3 Workflows: CREATE, EDIT, UPDATE)                  │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
                        ┌─────────────────────────────┐
                        │   Stage 0: Intent           │
                        │   Classification            │
                        │                             │
                        │   Input: User NL + URLs     │
                        │   Output: QAPlanIntent      │
                        └──────────────┬──────────────┘
                                       │
                 ┌─────────────────────┼─────────────────────┐
                 │                     │                     │
                 ▼                     ▼                     ▼
       ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
       │ CREATE Workflow │   │  EDIT Workflow  │   │ UPDATE Workflow │
       │  (Stages 1-4)   │   │   (Stage 5)     │   │   (Stage 6)     │
       └─────────────────┘   └─────────────────┘   └─────────────────┘
```

---

## Stage 0: Intent Classification

### Purpose
Classify user intent and extract/validate material URLs to route to appropriate workflow.

### Input Data

**Source**: User message via chatbox + session history

**Structure**:
```
{
  "user_message": "Create QA plan for search feature. Confluence: https://..., Jira: PROJ-123, PR: https://github.com/...",
  "session_id": "abc-def-123",
  "user_id": "qa-user-456",
  "session_history": [
    { "role": "user", "content": "..." },
    { "role": "assistant", "content": "..." }
  ]
}
```

### Processing Steps

**Step 0.1: Intent Agent Execution**

```
IntentAgent (LLM: llama-3.3-70b-instruct)
  ↓
Prompt: "Classify user intent: CREATE_QA_PLAN, EDIT_QA_PLAN, UPDATE_TO_CONFLUENCE, or REJECT"
  ↓
Structured Output: QAPlanIntent object
```

**Step 0.2: URL Validation & Categorization**

```
Extract URLs from user message
  ↓
Validate against whitelist:
  - *.atlassian.net (Confluence, Jira)
  - github.com
  - *.figma.com
  ↓
Categorize:
  - Confluence URLs → confluence_urls[]
  - Jira URLs → jira_urls[]
  - GitHub URLs → github_urls[]
  - Figma URLs → figma_urls[]
  - External URLs → external_urls[]
  ↓
Build MaterialURLs object
```

### Output Data

**QAPlanIntent Object**:
```
{
  "intent_type": "CREATE_QA_PLAN",
  "materials": [
    {
      "type": "confluence_url",
      "url": "https://mycompany.atlassian.net/wiki/spaces/PROJ/pages/123456",
      "metadata": { "page_id": "123456" }
    },
    {
      "type": "jira_url",
      "url": "https://mycompany.atlassian.net/browse/PROJ-123",
      "metadata": { "issue_key": "PROJ-123" }
    },
    {
      "type": "github_pr",
      "url": "https://github.com/org/repo/pull/456",
      "metadata": { "pr_number": "456", "repo": "org/repo" }
    },
    {
      "type": "figma_url",
      "url": "https://www.figma.com/file/abc123/Design",
      "metadata": { "file_key": "abc123" }
    }
  ],
  "special_instructions": "Focus on performance testing",
  "focus_areas": ["performance", "edge cases"],
  "reject_reason": null
}
```

**MaterialURLs Object** (categorized):
```
{
  "figma_urls": ["https://www.figma.com/file/abc123/Design"],
  "confluence_urls": ["https://mycompany.atlassian.net/wiki/spaces/PROJ/pages/123456"],
  "jira_urls": ["https://mycompany.atlassian.net/browse/PROJ-123"],
  "github_urls": ["https://github.com/org/repo/pull/456"],
  "external_urls": [],
  "research_topics": ["search feature performance", "edge cases for search"]
}
```

### Workflow Routing

```
if intent_type == "CREATE_QA_PLAN":
    → Proceed to Stage 1 (Content Gathering)
elif intent_type == "EDIT_QA_PLAN":
    → Jump to Stage 5 (EDIT Workflow)
elif intent_type == "UPDATE_TO_CONFLUENCE":
    → Jump to Stage 6 (UPDATE Workflow)
else:  # REJECT
    → Return rejection message to user
```

### Artifacts Produced
- **Session State Update**: `current_phase = "collecting_materials"` → `"generating"`
- **Conversation State**: Save `materials`, `focus_areas`

---

## CREATE Workflow: Stage 1 - Content Gathering

### Purpose
Fetch context from all material sources in parallel and produce two artifacts: `background.md` and `design.md`.

### Input Data

**Source**: `MaterialURLs` from Stage 0

**Structure** (from Stage 0 output):
```
{
  "figma_urls": [...],
  "confluence_urls": [...],
  "jira_urls": [...],
  "github_urls": [...],
  "external_urls": [...],
  "research_topics": [...]
}
```

### Processing Steps

**Parallel Agent Execution via `asyncio.gather()`**:

```python
async def gather_all_context(materials: MaterialURLs) -> tuple[str, str]:
    """
    Run 4 agents in parallel and produce 2 artifacts.
    
    Returns:
        (background_md_content, design_md_content)
    """
    web_result, design_result, dev_result, qa_result = await asyncio.gather(
        run_web_research_agent(materials.research_topics, materials.external_urls),
        run_design_doc_context_agent(materials.figma_urls, materials.confluence_urls),
        run_dev_context_agent(materials.github_urls),
        run_qa_context_agent(materials.jira_urls),
    )
    
    # Merge results into 2 documents
    background_md = render_background_artifact(web_result)
    design_md = render_design_artifact(design_result, dev_result, qa_result)
    
    return background_md, design_md
```

---

### Stage 1.1: Web Research Agent

**Input**:
```
{
  "research_topics": ["search feature performance", "edge cases for search"],
  "external_urls": ["https://example.com/search-best-practices"]
}
```

**Processing**:
```
Step 1: Generate Search Queries
  LLM (llama-3.3-70b) → Generate 3-5 targeted queries
  Example Output:
    - "search feature performance optimization best practices"
    - "common edge cases in search functionality"
    - "search autocomplete testing strategies"

Step 2: Execute Tavily Searches
  For each query:
    → tavily_search_tool(query)
    → Returns: [{ url, title, snippet, score }]
  
Step 3: Crawl Top Results
  For top 3 URLs per query:
    → tavily_web_crawl_tool(url)
    → Returns: full page content (Markdown)

Step 4: Evaluate & Filter
  LLM (llama-3.3-70b) → Score results by relevance (0.0-1.0)
  Filter: Keep only results with score >= 0.6

Step 5: Synthesize Research Summary
  LLM (llama-3.3-70b) → Generate structured summary
```

**Output**:
```
{
  "search_queries": [
    { "query": "...", "rationale": "..." }
  ],
  "findings": [
    {
      "query": "search feature performance optimization",
      "url": "https://example.com/article",
      "title": "Search Performance Best Practices",
      "snippet": "For high-traffic search...",
      "relevance_score": 0.85,
      "full_content": "... (crawled content) ..."
    }
  ],
  "research_summary": "Based on research, key considerations for search features include..."
}
```

**Artifact**: Rendered into `background.md`:

```markdown
# Background Research

**Generated**: 2026-01-22T10:30:00Z
**Research Topics**: search feature performance, edge cases for search

## Search Queries Executed

1. **search feature performance optimization best practices**
   - Rationale: Understand performance optimization techniques for search

2. **common edge cases in search functionality**
   - Rationale: Identify typical edge cases in search features

## Key Findings

### Search Performance Best Practices
- **Source**: https://example.com/article
- **Relevance**: 0.85
- **Summary**: For high-traffic search features, consider indexing strategies, caching...

### Common Search Edge Cases
- **Source**: https://example.com/edge-cases
- **Relevance**: 0.78
- **Summary**: Typical edge cases include empty queries, special characters...

## Research Summary

Based on research, key considerations for search features include:
- **Performance**: Implement efficient indexing and caching strategies
- **Edge Cases**: Handle empty queries, special characters, very long queries
- **UX**: Provide autocomplete, spell-check, and "no results" messaging
```

---

### Stage 1.2: Design Doc Context Agent

**Input**:
```
{
  "figma_urls": ["https://www.figma.com/file/abc123/Search-Design"],
  "confluence_urls": ["https://mycompany.atlassian.net/wiki/spaces/PROJ/pages/123456"]
}
```

**Processing**:

**Sub-step A: Fetch Figma Designs**
```
For each figma_url:
  1. Extract file_key from URL → "abc123"
  2. Call Figma REST API:
     GET https://api.figma.com/v1/files/abc123
     Headers: { "X-Figma-Token": "..." }
  3. Parse Response:
     - File name: "Search Design"
     - Document nodes: [{ id, name, type }]
     - Export image URLs for key screens
  4. Fetch images:
     GET https://api.figma.com/v1/images/abc123?ids=node1,node2
     → Returns: { images: { node1: "https://...", node2: "..." } }
  5. Download images and convert to base64
```

**Output** (Figma):
```
{
  "file_key": "abc123",
  "file_name": "Search Design",
  "nodes": [
    { "id": "node1", "name": "Search Results Page", "type": "FRAME" },
    { "id": "node2", "name": "Search Input Component", "type": "COMPONENT" }
  ],
  "images": [
    { "node_id": "node1", "name": "Search Results Page", "image_base64": "iVBORw0KG..." }
  ]
}
```

**Sub-step B: Fetch Confluence Pages**
```
For each confluence_url:
  1. Extract page_id from URL → "123456"
  2. Call ConfluenceContentService:
     service.get_page_content(page_id="123456")
  3. Parse Response:
     - Page title
     - Page content (HTML → Markdown conversion)
     - Extract embedded images (convert to base64)
     - Extract attachments
```

**Output** (Confluence):
```
{
  "page_id": "123456",
  "title": "Search Feature Design Spec",
  "content": "# Search Feature...\n\n## Overview\nThe search feature allows users to...",
  "images": [
    { "name": "search-wireframe.png", "image_base64": "iVBORw0KG..." }
  ],
  "attachments": [
    { "name": "search-requirements.pdf", "url": "https://..." }
  ]
}
```

**Sub-step C: Synthesize Design Context**
```
LLM (llama-3.3-70b):
  Input: Figma results + Confluence results
  Prompt: "Synthesize design context for QA planning"
  Output: Structured summary of design specifications
```

**Output**:
```
{
  "design_summary": "The search feature includes a main search input with autocomplete, results page with filters, and empty state handling...",
  "key_screens": ["Search Input", "Results Page", "Empty State"],
  "design_decisions": [
    "Autocomplete triggers after 3 characters",
    "Results paginated with 20 items per page",
    "Filters include: Category, Date Range, Relevance"
  ],
  "confluence_pages": [ {...} ],
  "figma_designs": [ {...} ]
}
```

---

### Stage 1.3: Dev Context Agent

**Input**:
```
{
  "github_urls": ["https://github.com/org/repo/pull/456"]
}
```

**Processing**:
```
For each github_url:
  1. Extract repo and PR number → "org/repo", "456"
  2. Call GitHubPRService:
     service.get_pr_details(repo="org/repo", pr_number=456)
  3. Parse Response:
     - PR title, description
     - Changed files with diff summary
     - Review comments
     - Commit messages
```

**Output**:
```
{
  "pr_number": "456",
  "title": "Implement search feature backend",
  "description": "This PR adds the search API endpoint with Elasticsearch integration...",
  "changed_files": [
    {
      "path": "src/api/search.py",
      "changes": "+150 -20",
      "summary": "Added search_endpoint() with query parsing and ES integration"
    },
    {
      "path": "tests/test_search.py",
      "changes": "+80 -0",
      "summary": "Added unit tests for search endpoint"
    }
  ],
  "commits": [
    { "sha": "abc123", "message": "Add Elasticsearch search integration" },
    { "sha": "def456", "message": "Add query validation and sanitization" }
  ],
  "review_comments": [
    { "author": "reviewer1", "comment": "Consider edge case for empty query" }
  ]
}
```

---

### Stage 1.4: QA Context Agent

**Input**:
```
{
  "jira_urls": ["https://mycompany.atlassian.net/browse/PROJ-123"]
}
```

**Processing**:
```
For each jira_url:
  1. Extract issue_key from URL → "PROJ-123"
  2. Call JiraContentService:
     service.get_issue_content(issue_key="PROJ-123")
  3. Parse Response:
     - Issue summary, description
     - Acceptance criteria
     - QA comments
     - Linked test cases
```

**Output**:
```
{
  "issue_key": "PROJ-123",
  "summary": "Implement search feature",
  "description": "As a user, I want to search for content so that I can quickly find what I need...",
  "acceptance_criteria": [
    "Search returns relevant results within 2 seconds",
    "Autocomplete suggestions appear after 3 characters",
    "Empty query shows helpful message"
  ],
  "qa_comments": [
    { "author": "qa-user", "comment": "Need to test with special characters" }
  ],
  "linked_test_cases": [
    { "key": "TEST-001", "summary": "Test basic search functionality" }
  ]
}
```

---

### Stage 1.5: Artifact Generation

**Artifact 1: `background.md`**

Produced by: `WebResearchAgent`

**Structure**:
```markdown
# Background Research

**Generated**: 2026-01-22T10:30:00Z
**Research Topics**: [list of topics]

## Search Queries Executed
[List of queries with rationale]

## Key Findings
[For each finding: source, relevance, summary]

## Research Summary
[Synthesized insights from all research]

## External Materials
[Crawled content from external URLs]
```

**Artifact 2: `design.md`**

Produced by: Merging outputs from `DesignDocContextAgent`, `DevContextAgent`, `QAContextAgent`

**Structure**:
```markdown
# Design & Context Materials

**Generated**: 2026-01-22T10:35:00Z

## Figma Design Specifications

### File: Search Design (abc123)

**Key Screens**:
1. Search Input Component
   - ![Search Input](data:image/png;base64,iVBORw0KG...)
   - Autocomplete dropdown with suggestions
   - Search button (primary CTA)

2. Search Results Page
   - ![Results Page](data:image/png;base64,iVBORw0KG...)
   - Results list with pagination
   - Filters sidebar

**Design Decisions**:
- Autocomplete triggers after 3 characters
- Results paginated with 20 items per page
- Filters: Category, Date Range, Relevance

---

## Confluence Documentation

### Page: Search Feature Design Spec (123456)

[Full Confluence page content in Markdown]

**Key Requirements**:
- Performance: < 2 second response time
- UX: Autocomplete, spell-check, "no results" messaging
- Security: Query sanitization to prevent injection

---

## GitHub Pull Requests

### PR #456: Implement search feature backend

**Description**: 
This PR adds the search API endpoint with Elasticsearch integration...

**Changed Files**:
- `src/api/search.py` (+150 -20): Added search_endpoint() with query parsing
- `tests/test_search.py` (+80 -0): Added unit tests

**Key Implementation Details**:
- Elasticsearch integration for full-text search
- Query validation and sanitization
- Pagination support

**Review Comments**:
- Consider edge case for empty query (reviewer1)

---

## Jira Issues

### PROJ-123: Implement search feature

**Description**: 
As a user, I want to search for content so that I can quickly find what I need...

**Acceptance Criteria**:
1. Search returns relevant results within 2 seconds
2. Autocomplete suggestions appear after 3 characters
3. Empty query shows helpful message

**QA Notes**:
- Need to test with special characters (qa-user)

**Linked Test Cases**:
- TEST-001: Test basic search functionality
```

### Storage

**Save to `ArtifactStorageService`**:
```python
await storage.save_artifact(
    session_id="abc-def-123",
    stage="research",
    document_type="background",
    content=background_md,
    metadata={"generated_at": "2026-01-22T10:30:00Z", "agent": "WebResearchAgent"}
)

await storage.save_artifact(
    session_id="abc-def-123",
    stage="context_gathering",
    document_type="design",
    content=design_md,
    metadata={"generated_at": "2026-01-22T10:35:00Z", "agents": ["DesignDocContext", "DevContext", "QAContext"]}
)
```

**Local File Structure** (MVP mode):
```
output/qa_plans/abc-def-123/
├── background.md    ← Saved here
├── design.md        ← Saved here
└── metadata.json    ← Updated with stage progress
```

### Artifacts Produced
- `background.md` - Research findings from web search and external URLs
- `design.md` - Unified context from Figma, Confluence, GitHub PRs, Jira issues

---

## CREATE Workflow: Stage 2 - Synthesis

### Purpose
Synthesize all gathered context into a structured QA plan artifact.

### Input Data

**Source**: Load from `ArtifactStorageService`

**Structure**:
```python
background_md = await storage.load_artifact(session_id, "background")
design_md = await storage.load_artifact(session_id, "design")
user_intent = load_conversation_state(session_id)
```

**Loaded Data**:
```
{
  "background_md": "[Full Markdown content from Stage 1.1]",
  "design_md": "[Full Markdown content from Stage 1.2-1.4]",
  "focus_areas": ["performance", "edge cases"],
  "special_instructions": "Focus on performance testing"
}
```

### Processing Steps

**Step 2.1: Synthesis Agent Execution (with Streaming)**

```python
from agents import Runner

synthesis_agent = create_synthesis_agent(config)

# Prepare prompt context
context = {
    "background": background_md,
    "design": design_md,
    "focus_areas": user_intent.focus_areas,
    "special_instructions": user_intent.special_instructions
}

# Stream execution
result = await Runner.run_streamed(
    agent=synthesis_agent,
    input_msg=render_synthesis_prompt(context),
    session=session
)

# Emit streaming events to UI
async for event in result.stream_events():
    if isinstance(event, RunItemStreamEvent):
        await websocket.send_json({
            "type": "progress",
            "data": f"Synthesizing: {event.data}"
        })

# Extract final structured output
qa_plan = result.final_output  # QAPlan Pydantic object
```

**Step 2.2: QA Plan Structure**

LLM (gpt-5-mini with streaming) generates:

```
{
  "plan_id": "qa-plan-abc-def-123",
  "title": "QA Plan: Search Feature",
  "summary": "Comprehensive testing plan for search feature covering performance, functionality, and edge cases",
  
  "risk_areas": [
    "Performance degradation with large datasets",
    "Special character handling in queries",
    "Autocomplete response time",
    "Empty state handling"
  ],
  
  "test_scenarios": [
    {
      "scenario_name": "Basic Search Functionality",
      "priority": "P0",
      "description": "Verify basic search returns relevant results",
      "preconditions": ["User is logged in", "Search index is populated"],
      "test_steps": [
        "Navigate to search page",
        "Enter valid search query",
        "Click search button"
      ],
      "expected_results": [
        "Results display within 2 seconds",
        "Results are relevant to query",
        "Pagination controls appear if > 20 results"
      ]
    },
    {
      "scenario_name": "Autocomplete Performance",
      "priority": "P0",
      "description": "Verify autocomplete triggers and performs within threshold",
      "preconditions": ["User is on search page"],
      "test_steps": [
        "Type 3 characters in search input",
        "Observe autocomplete dropdown"
      ],
      "expected_results": [
        "Dropdown appears within 500ms",
        "Suggestions are relevant",
        "Dropdown updates as user continues typing"
      ]
    },
    {
      "scenario_name": "Special Characters in Query",
      "priority": "P1",
      "description": "Verify search handles special characters safely",
      "preconditions": ["User is on search page"],
      "test_steps": [
        "Enter query with special chars: <>'\";--",
        "Submit search"
      ],
      "expected_results": [
        "No SQL injection or XSS",
        "Query sanitized properly",
        "Results or 'no results' message displayed"
      ]
    },
    {
      "scenario_name": "Empty Query Handling",
      "priority": "P2",
      "description": "Verify system handles empty queries gracefully",
      "preconditions": ["User is on search page"],
      "test_steps": [
        "Submit search with empty input"
      ],
      "expected_results": [
        "Helpful message displayed: 'Please enter a search query'",
        "No error or crash"
      ]
    }
    // ... more scenarios for P2, P3
  ],
  
  "edge_cases": [
    "Very long queries (>1000 characters)",
    "Queries with only whitespace",
    "Concurrent searches from same user",
    "Search with network latency simulation",
    "Search with empty index (no results)"
  ],
  
  "open_questions": [
    "What is the expected behavior for partial word matches?",
    "Should search history be persisted?",
    "What analytics should be tracked for search queries?"
  ],
  
  "generated_at": "2026-01-22T10:40:00Z"
}
```

### Output Data

**Step 2.3: Render to Markdown**

```python
qa_plan_md = render_qa_plan_to_markdown(qa_plan)
```

**Artifact: `qa_plan.md`**

```markdown
# QA Plan: Search Feature

**Plan ID**: qa-plan-abc-def-123  
**Generated**: 2026-01-22T10:40:00Z

## Summary

Comprehensive testing plan for search feature covering performance, functionality, and edge cases. Focus areas: performance, edge cases.

---

## Risk Areas

1. **Performance degradation with large datasets**
   - Concern: Search may slow down as index grows
   - Mitigation: Test with datasets of varying sizes (1K, 10K, 100K records)

2. **Special character handling in queries**
   - Concern: Injection attacks or parsing errors
   - Mitigation: Test with all common special characters

3. **Autocomplete response time**
   - Concern: Lag in autocomplete reduces UX
   - Mitigation: Performance test with network throttling

4. **Empty state handling**
   - Concern: Poor UX if edge cases not handled
   - Mitigation: Test empty queries, no results scenarios

---

## Test Scenarios

### Priority P0 (Blocker)

#### 1. Basic Search Functionality

**Description**: Verify basic search returns relevant results

**Preconditions**:
- User is logged in
- Search index is populated

**Test Steps**:
1. Navigate to search page
2. Enter valid search query
3. Click search button

**Expected Results**:
- Results display within 2 seconds
- Results are relevant to query
- Pagination controls appear if > 20 results

---

#### 2. Autocomplete Performance

**Description**: Verify autocomplete triggers and performs within threshold

**Preconditions**:
- User is on search page

**Test Steps**:
1. Type 3 characters in search input
2. Observe autocomplete dropdown

**Expected Results**:
- Dropdown appears within 500ms
- Suggestions are relevant
- Dropdown updates as user continues typing

---

### Priority P1 (Critical)

#### 3. Special Characters in Query

**Description**: Verify search handles special characters safely

**Preconditions**:
- User is on search page

**Test Steps**:
1. Enter query with special chars: <>'\";--
2. Submit search

**Expected Results**:
- No SQL injection or XSS
- Query sanitized properly
- Results or 'no results' message displayed

---

### Priority P2 (High)

#### 4. Empty Query Handling

**Description**: Verify system handles empty queries gracefully

**Preconditions**:
- User is on search page

**Test Steps**:
1. Submit search with empty input

**Expected Results**:
- Helpful message displayed: 'Please enter a search query'
- No error or crash

---

[... more scenarios ...]

---

## Edge Cases to Test

1. **Very long queries (>1000 characters)**
   - Verify system truncates or rejects gracefully

2. **Queries with only whitespace**
   - Should be treated as empty query

3. **Concurrent searches from same user**
   - Verify no race conditions or data corruption

4. **Search with network latency simulation**
   - Test with 3G, slow connections

5. **Search with empty index (no results)**
   - Verify "no results" message displayed

---

## Open Questions

1. What is the expected behavior for partial word matches?
2. Should search history be persisted?
3. What analytics should be tracked for search queries?

---

**End of QA Plan**
```

### Storage

```python
await storage.save_artifact(
    session_id="abc-def-123",
    stage="synthesis",
    document_type="qa_plan",
    content=qa_plan_md,
    metadata={
        "generated_at": "2026-01-22T10:40:00Z",
        "agent": "QAPlanSynthesisAgent",
        "model": "openai/gpt-5-mini"
    }
)
```

**Local File Structure**:
```
output/qa_plans/abc-def-123/
├── background.md
├── design.md
├── qa_plan.md       ← Saved here (DRAFT)
└── metadata.json    ← Updated with synthesis completion
```

### Session State Update

```python
conversation_state.current_phase = "awaiting_approval"
conversation_state.draft_plan = qa_plan  # Save reference
await save_conversation_state(session_id, conversation_state)
```

### Artifacts Produced
- `qa_plan.md` - Synthesized QA plan (DRAFT version)
- Session state updated to `awaiting_approval`

---

## CREATE Workflow: Stage 3 - Review & Refinement Loop

### Purpose
Enable human-in-the-loop refinement of the QA plan through iterative feedback cycles.

### Input Data

**Source**: Current session state + `qa_plan.md`

**Structure**:
```
{
  "session_id": "abc-def-123",
  "current_phase": "awaiting_approval",
  "qa_plan_md": "[Load from storage]",
  "refinement_count": 0,
  "max_iterations": 3
}
```

### Processing Steps

**Step 3.1: Present Plan to User**

```
Orchestrator → UI:
  Send message: "Here's your QA plan. Please review."
  Attach: qa_plan.md content (formatted for display)
  Show buttons: [Approve] [Request Changes] [Reject]
  
Phase: "awaiting_approval"
Wait for user input...
```

**Step 3.2: User Provides Feedback**

User selects one of three actions:

**Option A: Approve**
```
User Input: "approve"
  ↓
Orchestrator: 
  - Set phase = "publishing"
  - Proceed to Stage 4 (Publishing)
```

**Option B: Request Changes**
```
User Input: "Add more test cases for mobile view and expand the security testing section"
  ↓
Orchestrator:
  - Check: refinement_count < max_iterations? (yes → continue, no → notify user)
  - Set phase = "refining"
  - Proceed to refinement workflow
```

**Option C: Reject**
```
User Input: "reject - not what I need"
  ↓
Orchestrator:
  - Set phase = "done"
  - Save final state
  - Return abort message
```

### Processing Steps (Request Changes Path)

**Step 3.3: Initialize Review Artifact**

```python
# Load or create review.md
try:
    review_md = await storage.load_artifact(session_id, "review")
except FileNotFoundError:
    review_md = "# QA Plan Review History\n\n"

# Append new feedback entry
review_md = append_feedback_entry(
    review_md,
    iteration=refinement_count + 1,
    timestamp="2026-01-22T11:00:00Z",
    feedback="Add more test cases for mobile view and expand the security testing section",
    status="pending"
)

# Save review.md
await storage.save_artifact(
    session_id=session_id,
    stage="evaluate",
    document_type="review",
    content=review_md,
    metadata={"iteration": refinement_count + 1}
)
```

**Review Artifact Structure** (`review.md`):

```markdown
# QA Plan Review History

---

## Review Iteration 1

**Timestamp**: 2026-01-22T11:00:00Z  
**Status**: pending ⏳

**User Feedback**:
> Add more test cases for mobile view and expand the security testing section

**Changes Applied**:
[Pending RefactorAgent execution]

---
```

**Step 3.4: Refactor Agent Execution**

```python
refactor_agent = create_refactor_agent(config)

# Load current plan and feedback
current_plan_md = await storage.load_artifact(session_id, "qa_plan")
user_feedback = "Add more test cases for mobile view and expand the security testing section"

# Run RefactorAgent
context = {
    "current_plan": current_plan_md,
    "feedback": user_feedback,
    "iteration": refinement_count + 1
}

result = await Runner.run(
    agent=refactor_agent,
    input_msg=render_refactor_prompt(context),
    session=session
)

updated_qa_plan = result.final_output  # Updated QAPlan object
```

**Refactor Agent Output**:

```
{
  "plan_id": "qa-plan-abc-def-123",
  "title": "QA Plan: Search Feature",
  "summary": "[Same as before]",
  "risk_areas": [
    "[Previous risk areas]",
    "Mobile view responsiveness",          ← NEW
    "Security vulnerabilities in search"   ← NEW
  ],
  "test_scenarios": [
    "[Previous P0-P3 scenarios]",
    {
      "scenario_name": "Mobile Search Responsiveness",  ← NEW
      "priority": "P1",
      "description": "Verify search works on mobile devices",
      "preconditions": ["User on mobile device"],
      "test_steps": [
        "Open search on mobile (iOS/Android)",
        "Enter query",
        "Submit search"
      ],
      "expected_results": [
        "UI is responsive and usable",
        "Autocomplete works on mobile",
        "Results display correctly"
      ]
    },
    {
      "scenario_name": "SQL Injection Prevention",     ← NEW
      "priority": "P0",
      "description": "Verify search is protected against SQL injection",
      "preconditions": ["User on search page"],
      "test_steps": [
        "Enter SQL injection payload: ' OR '1'='1",
        "Submit search"
      ],
      "expected_results": [
        "Query sanitized",
        "No unauthorized data access",
        "Safe error handling"
      ]
    },
    {
      "scenario_name": "XSS Prevention in Results",    ← NEW
      "priority": "P0",
      "description": "Verify search results are XSS-safe",
      "preconditions": ["Search index contains potential XSS content"],
      "test_steps": [
        "Search for query that returns XSS content",
        "Observe results rendering"
      ],
      "expected_results": [
        "Content is escaped/sanitized",
        "No script execution",
        "Safe display of user-generated content"
      ]
    }
  ],
  "edge_cases": "[Previous + new mobile edge cases]",
  "open_questions": "[Previous questions]",
  "generated_at": "2026-01-22T10:40:00Z",
  "updated_at": "2026-01-22T11:05:00Z"  ← NEW
}
```

**Step 3.5: Generate Diff and Update Review Artifact**

```python
# Calculate changes
old_plan_md = current_plan_md
new_plan_md = render_qa_plan_to_markdown(updated_qa_plan)
diff_summary = generate_diff_summary(old_plan_md, new_plan_md)

# Update review.md with applied changes
review_md = update_review_entry(
    review_md,
    iteration=refinement_count + 1,
    status="applied",
    changes=diff_summary
)

# Save updated review.md
await storage.save_artifact(
    session_id=session_id,
    stage="evaluate",
    document_type="review",
    content=review_md,
    metadata={"iteration": refinement_count + 1, "status": "applied"}
)
```

**Updated Review Artifact** (`review.md`):

```markdown
# QA Plan Review History

---

## Review Iteration 1

**Timestamp**: 2026-01-22T11:00:00Z  
**Status**: applied ✅

**User Feedback**:
> Add more test cases for mobile view and expand the security testing section

**Changes Applied**:

### Additions
- **Risk Areas**: Added "Mobile view responsiveness", "Security vulnerabilities in search"
- **Test Scenarios**:
  - Added P1 scenario: "Mobile Search Responsiveness"
  - Added P0 scenario: "SQL Injection Prevention"
  - Added P0 scenario: "XSS Prevention in Results"

### Modifications
- None

### Deletions
- None

**Summary**: Added 3 new test scenarios and 2 risk areas focusing on mobile and security testing.

---
```

**Step 3.6: Save Updated QA Plan**

```python
# Save updated qa_plan.md
await storage.save_artifact(
    session_id=session_id,
    stage="synthesis",
    document_type="qa_plan",
    content=new_plan_md,
    metadata={
        "generated_at": "2026-01-22T10:40:00Z",
        "updated_at": "2026-01-22T11:05:00Z",
        "iteration": refinement_count + 1
    }
)
```

**Step 3.7: Update Session State and Loop**

```python
# Increment refinement count
conversation_state.refinement_count += 1
conversation_state.current_phase = "awaiting_approval"  # Back to approval gate
await save_conversation_state(session_id, conversation_state)

# Re-present to user
Orchestrator → UI:
  Send message: "Updated QA plan based on your feedback. Please review."
  Attach: new_plan_md content
  Show buttons: [Approve] [Request Changes] [Reject]
  
# Loop continues...
```

### Refinement Loop Termination

**Max Iterations Reached**:
```python
if refinement_count >= max_iterations:
    Orchestrator → UI:
      Send message: "Maximum refinement iterations (3) reached. Final plan saved."
      Set phase = "done"
      Save final artifacts
```

### Artifacts Produced
- `qa_plan.md` - Updated with user feedback
- `review.md` - Complete history of feedback and changes

---

## CREATE Workflow: Stage 4 - Publishing & Integration

### Purpose
Finalize the QA plan and optionally publish to Confluence.

### Input Data

**Source**: Approved `qa_plan.md` from Stage 3

**Structure**:
```
{
  "session_id": "abc-def-123",
  "current_phase": "publishing",
  "qa_plan_md": "[Final approved plan]",
  "refinement_count": 1
}
```

### Processing Steps

**Step 4.1: Update Metadata**

```python
metadata = {
    "session_id": "abc-def-123",
    "status": "complete",
    "generated_at": "2026-01-22T10:40:00Z",
    "approved_at": "2026-01-22T11:10:00Z",
    "refinement_iterations": 1,
    "document_versions": {
        "background": {"version": 1, "last_updated": "2026-01-22T10:30:00Z"},
        "design": {"version": 1, "last_updated": "2026-01-22T10:35:00Z"},
        "qa_plan": {"version": 2, "last_updated": "2026-01-22T11:05:00Z"},
        "review": {"version": 1, "last_updated": "2026-01-22T11:05:00Z"}
    }
}

# Save metadata.json
await save_metadata(session_id, metadata)
```

**Step 4.2: Optional Confluence Publishing**

```
Orchestrator → UI:
  Ask: "Would you like to publish this QA plan to Confluence?"
  Buttons: [Yes] [No]

User selects "Yes":
  ↓
Invoke WriteToConfluenceAgent (see Stage 6 for details)
  ↓
Return page URL: "Published to: https://mycompany.atlassian.net/wiki/spaces/QA/pages/789012"

User selects "No":
  ↓
Skip publishing, plan saved locally
```

**Step 4.3: Final Notification**

```
Orchestrator → UI:
  Send message: "✅ QA Plan generated successfully!"
  Attach summary:
    - Plan ID: qa-plan-abc-def-123
    - Artifacts: background.md, design.md, qa_plan.md, review.md
    - Location: output/qa_plans/abc-def-123/
    - [Optional] Confluence: https://...
```

**Step 4.4: Session Cleanup**

```python
conversation_state.current_phase = "done"
await save_conversation_state(session_id, conversation_state)
```

### Final Document Structure

```
output/qa_plans/abc-def-123/
├── background.md    # Research findings
├── design.md        # Context from Figma, Confluence, GitHub, Jira
├── qa_plan.md       # Final approved QA plan
├── review.md        # Review history with feedback and changes
└── metadata.json    # Session metadata and document versions
```

### Artifacts Produced
- `metadata.json` - Final session metadata
- Session state updated to `done`
- Optional: Confluence page URL

---

## EDIT Workflow: Stage 5

### Purpose
Edit an existing QA plan with specific modifications (simpler than CREATE).

### Input Data

**Source**: User message with EDIT intent + plan reference

**Structure**:
```
{
  "intent_type": "EDIT_QA_PLAN",
  "plan_reference": {
    "type": "session_id",  # or "inline_text"
    "value": "abc-def-123"  # or full plan text
  },
  "modification_request": "Update priority for mobile tests to P0 and add API testing section"
}
```

### Processing Steps

**Step 5.1: Load Existing Plan**

```python
if plan_reference.type == "session_id":
    qa_plan_md = await storage.load_artifact(plan_reference.value, "qa_plan")
else:  # inline_text
    qa_plan_md = plan_reference.value

# Parse into QAPlan object
qa_plan = parse_qa_plan_from_markdown(qa_plan_md)
```

**Step 5.2: Apply Modifications via RefactorAgent**

```python
refactor_agent = create_refactor_agent(config)

context = {
    "current_plan": qa_plan_md,
    "modification_request": "Update priority for mobile tests to P0 and add API testing section",
    "edit_mode": True
}

result = await Runner.run(
    agent=refactor_agent,
    input_msg=render_refactor_prompt(context),
    session=session
)

updated_qa_plan = result.final_output
```

**Step 5.3: Generate Change Summary**

```python
changes = {
    "modifications": [
        "Updated 'Mobile Search Responsiveness' priority: P1 → P0",
        "Added new section: API Testing"
    ],
    "additions": [
        "P0 Scenario: 'Search API Response Validation'",
        "P1 Scenario: 'API Rate Limiting'"
    ],
    "deletions": []
}
```

**Step 5.4: Save to New Session**

```python
new_session_id = generate_session_id()

await storage.save_artifact(
    session_id=new_session_id,
    stage="edit",
    document_type="qa_plan",
    content=render_qa_plan_to_markdown(updated_qa_plan),
    metadata={"edit_source": "abc-def-123", "modifications": changes}
)
```

**Step 5.5: Human Review (Optional)**

```
Same review loop as Stage 3 (awaiting_approval → refine → approve)
```

### Artifacts Produced
- New `qa_plan.md` in new session (preserves original)
- Change summary

---

## UPDATE Workflow: Stage 6

### Purpose
Publish or update a QA plan to Confluence.

### Input Data

**Source**: User message with UPDATE intent + plan reference + target info

**Structure**:
```
{
  "intent_type": "UPDATE_TO_CONFLUENCE",
  "plan_reference": {
    "type": "session_id",
    "value": "abc-def-123"
  },
  "confluence_target": {
    "space_key": "QA",
    "parent_page_id": "456789",  # Optional
    "page_title": "QA Plan: Search Feature"  # Optional
  }
}
```

### Processing Steps

**Step 6.1: Load QA Plan**

```python
qa_plan_md = await storage.load_artifact(
    session_id="abc-def-123",
    document_type="qa_plan"
)
```

**Step 6.2: Convert Markdown → Confluence Format**

```python
confluence_html = convert_markdown_to_confluence(qa_plan_md)

# Confluence Storage Format (simplified):
confluence_html = """
<h1>QA Plan: Search Feature</h1>
<p><strong>Plan ID</strong>: qa-plan-abc-def-123</p>
<p><strong>Generated</strong>: 2026-01-22T10:40:00Z</p>

<h2>Summary</h2>
<p>Comprehensive testing plan for search feature...</p>

<h2>Risk Areas</h2>
<ol>
  <li><strong>Performance degradation with large datasets</strong>...</li>
  <li><strong>Special character handling in queries</strong>...</li>
</ol>

<h2>Test Scenarios</h2>
<h3>Priority P0 (Blocker)</h3>
<ac:structured-macro ac:name="panel">
  <ac:parameter ac:name="title">1. Basic Search Functionality</ac:parameter>
  <ac:rich-text-body>
    <p><strong>Description</strong>: Verify basic search returns relevant results</p>
    ...
  </ac:rich-text-body>
</ac:structured-macro>
...
"""
```

**Step 6.3: WriteToConfluenceAgent Execution**

```python
write_agent = create_write_to_confluence_agent(config)

context = {
    "content": confluence_html,
    "space_key": "QA",
    "page_title": "QA Plan: Search Feature",
    "parent_page_id": "456789"  # Optional
}

result = await Runner.run(
    agent=write_agent,
    input_msg=render_confluence_publish_prompt(context),
    session=session
)

page_url = result.final_output  # "https://mycompany.atlassian.net/wiki/spaces/QA/pages/789012"
```

**Agent Decision Flow**:

```
WriteToConfluenceAgent:
  1. Search for existing page with title "QA Plan: Search Feature" in space "QA"
     → Tool: search_confluence_pages_tool(space_key="QA", title="QA Plan: Search Feature")
  
  2a. If page exists:
      → Tool: update_confluence_page_tool(page_id="789012", content=confluence_html)
      → Return: Updated page URL
  
  2b. If page does not exist:
      → Tool: create_confluence_page_tool(
            space_key="QA",
            parent_id="456789",
            title="QA Plan: Search Feature",
            content=confluence_html
         )
      → Return: New page URL
```

**Step 6.4: Confirmation**

```
Orchestrator → UI:
  Send message: "✅ QA Plan published to Confluence!"
  Attach: page_url
  Link: <a href="https://...">View Page</a>
```

### Artifacts Produced
- Confluence page (created or updated)
- Page URL returned to user

---

## Data Flow Summary

### Full CREATE Workflow Data Flow

```
User Input (NL + URLs)
  ↓
Stage 0: Intent Classification
  → QAPlanIntent { intent_type, materials[], focus_areas, ... }
  → MaterialURLs { figma_urls[], confluence_urls[], jira_urls[], github_urls[], external_urls[], research_topics[] }
  ↓
Stage 1: Content Gathering (Parallel)
  → WebResearchAgent: research_topics, external_urls
      → background.md (Research findings)
  → DesignDocContextAgent: figma_urls, confluence_urls
  → DevContextAgent: github_urls
  → QAContextAgent: jira_urls
      → design.md (Unified context)
  ↓
Stage 2: Synthesis
  → Load: background.md, design.md, focus_areas
  → QAPlanSynthesisAgent (LLM)
      → QAPlan { test_scenarios[], risk_areas[], edge_cases[], ... }
      → qa_plan.md (Markdown rendering)
  ↓
Stage 3: Review & Refinement Loop
  → Present: qa_plan.md to user
  → User Feedback: "request_changes"
      → review.md (Initialize)
      → QAPlanRefactorAgent: current_plan + feedback
          → Updated QAPlan
          → Updated qa_plan.md
      → review.md (Update with changes)
  → Loop until: approved | rejected | max_iterations
  ↓
Stage 4: Publishing
  → metadata.json (Final status)
  → [Optional] WriteToConfluenceAgent
      → Confluence page URL
  → Session state = "done"
```

### Artifact Lifecycle

```
CREATE Workflow Artifacts:

1. background.md
   - Created: Stage 1.1 (WebResearchAgent)
   - Updated: Never (static after creation)
   - Used by: Stage 2 (Synthesis)

2. design.md
   - Created: Stage 1.2-1.4 (DesignDoc + Dev + QA Agents)
   - Updated: Never (static after creation)
   - Used by: Stage 2 (Synthesis)

3. qa_plan.md
   - Created: Stage 2 (SynthesisAgent)
   - Updated: Stage 3 (RefactorAgent, each iteration)
   - Finalized: Stage 3 (user approval)
   - Used by: Stage 4 (Publishing), Stage 5 (EDIT source), Stage 6 (UPDATE source)

4. review.md
   - Created: Stage 3 (First refinement request)
   - Updated: Stage 3 (Each refinement iteration)
   - Finalized: Stage 3 (user approval)
   - Used by: Audit trail, future reference

5. metadata.json
   - Created: Stage 1 (first artifact save)
   - Updated: Every stage (progress tracking)
   - Finalized: Stage 4 (completion)
   - Used by: Session management, status tracking
```

---

## Integration Points

### External Services

1. **Tavily API** (Web Research)
   - Endpoint: `https://api.tavily.com/search`
   - Used by: `WebResearchAgent`
   - Rate limits: Handle with retry logic

2. **Figma REST API** (Design Context)
   - Endpoint: `https://api.figma.com/v1/files/{file_key}`
   - Used by: `DesignDocContextAgent`
   - Auth: `X-Figma-Token` header
   - Rate limits: Exponential backoff

3. **Confluence API** (Design Context + Publishing)
   - Endpoints: 
     - `GET /rest/api/content/{page_id}` (read)
     - `POST /rest/api/content` (create)
     - `PUT /rest/api/content/{page_id}` (update)
   - Used by: `DesignDocContextAgent`, `WriteToConfluenceAgent`
   - Auth: Existing `ConfluenceContentService`

4. **Jira API** (QA Context)
   - Endpoint: `GET /rest/api/2/issue/{issue_key}`
   - Used by: `QAContextAgent`
   - Auth: Existing `JiraContentService`

5. **GitHub API** (Dev Context)
   - Endpoint: `GET /repos/{owner}/{repo}/pulls/{pr_number}`
   - Used by: `DevContextAgent`
   - Auth: Existing `GitHubPRService`

### Internal Services

1. **ArtifactStorageService**
   - Interface: `save_artifact()`, `load_artifact()`, `search_artifacts()`
   - Implementations: `LocalFileStorageService` (MVP), `RAGStorageService` (future)

2. **SessionManager**
   - Interface: `create_session()`, `load_session()`, `save_conversation_state()`
   - Backend: PostgreSQL with SQLAlchemy

3. **ConversationManager**
   - Interface: `handle_user_message()`, `transition_phase()`
   - Manages state machine: collecting_materials → generating → awaiting_approval → refining → publishing → done

4. **PromptTemplateService**
   - Existing service from `qm_app.services.prompt_templates`
   - Renders Jinja2 templates with context

---

## Error Handling & Edge Cases

### Partial Failures in Content Gathering

```python
# Graceful degradation pattern
try:
    web_result, design_result, dev_result, qa_result = await asyncio.gather(
        run_web_research_agent(...),
        run_design_doc_context_agent(...),
        run_dev_context_agent(...),
        run_qa_context_agent(...),
        return_exceptions=True  # Don't fail entire gather
    )
except Exception as e:
    logger.error(f"Content gathering failed: {e}")
    # Continue with partial results
    
# Check which agents succeeded
available_context = {
    "web": web_result if not isinstance(web_result, Exception) else None,
    "design": design_result if not isinstance(design_result, Exception) else None,
    "dev": dev_result if not isinstance(dev_result, Exception) else None,
    "qa": qa_result if not isinstance(qa_result, Exception) else None,
}

# Notify user of missing context
if any(v is None for v in available_context.values()):
    await notify_user("Some materials could not be fetched. Proceeding with available context.")
```

### API Rate Limiting

```python
# Exponential backoff pattern
async def call_with_retry(api_func, *args, max_retries=3):
    for attempt in range(max_retries):
        try:
            return await api_func(*args)
        except RateLimitError as e:
            if attempt == max_retries - 1:
                raise
            wait_time = 2 ** attempt  # 1s, 2s, 4s
            logger.warning(f"Rate limited, retrying in {wait_time}s...")
            await asyncio.sleep(wait_time)
```

### Invalid URLs

```python
# URL validation pattern
def validate_url(url: str) -> bool:
    # Check whitelist
    whitelist = config.url_validation.whitelist
    domain = extract_domain(url)
    
    if not any(fnmatch(domain, pattern) for pattern in whitelist):
        logger.warning(f"URL not whitelisted: {url}")
        return False
    
    return True

# Filter invalid URLs before processing
valid_urls = [url for url in materials.all_urls() if validate_url(url)]
```

---

## Performance Considerations

### Parallel Execution

All context gathering agents run in parallel via `asyncio.gather()` to minimize latency:

```
Sequential (slow):
  WebResearch (10s) → DesignDoc (8s) → DevContext (5s) → QAContext (7s)
  Total: 30 seconds

Parallel (fast):
  WebResearch (10s) ┐
  DesignDoc (8s)    ├─ asyncio.gather()
  DevContext (5s)   │
  QAContext (7s)    ┘
  Total: 10 seconds (longest agent)
```

### Streaming for Long Operations

Synthesis and refinement use streaming to provide real-time feedback:

```python
async for event in Runner.run_streamed(...):
    # Stream progress to UI
    await websocket.send_json({
        "type": "progress",
        "data": "Generating test scenarios..."
    })
```

### Context Window Management

```
Session history pruning:
  - Keep last 50 messages (configurable)
  - Older messages archived automatically
  - Critical context preserved in artifacts

Artifact loading:
  - Load only required artifacts per stage
  - Stage 2: Load background.md + design.md (skip review.md)
  - Stage 3: Load qa_plan.md + review.md (skip background.md, design.md)
```

---

## End of Workflow Documentation

This document provides complete data flow specifications for all 3 workflows. For implementation details, refer to `IMPLEMENTATION_PLAN.md`.
