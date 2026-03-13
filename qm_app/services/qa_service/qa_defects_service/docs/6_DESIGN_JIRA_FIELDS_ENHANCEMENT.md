# Design Document: Enhance JiraContentExtraction with Missing Fields

## Change Log

| Date       | Author | Description                                           |
|------------|--------|-------------------------------------------------------|
| 2026-01-19 | AI     | Initial design: Add status, reporter, priority, release, ready_state, assignee |

---

## 1. Problem Statement

When calling `batch_extract_jira_content_tool.on_invoke_tool`, the `status` field (and other important Jira fields) is always an empty string because `JiraContentExtraction` dataclass doesn't save these fields.

### Current Data Flow

```mermaid
graph LR
    A[JiraIssue] -->|has all fields| B[extract_jira_content_async]
    B -->|loses fields| C[JiraContentExtraction]
    C -->|status='', priority=''| D[batch_extract_jira_content_tool]
    D -->|creates| E[JiraContentItem]
    E -->|empty fields| F[LLM/Consumer]
```

### Root Cause Analysis

1. **`JiraIssue`** (in `jira_issue_model.py`) contains all fields:
   - `status`, `priority`, `assignee`, `reporter`, `fixVersions`, `labels`, etc.

2. **`JiraContentExtraction`** (in `jira_content_models.py`) only contains:
   - `issue_key`, `summary`, `description`, `comments`, `pr_urls`, `success`, `error_message`, `timestamp`
   - **Missing**: `status`, `priority`, `assignee`, `reporter`, `fixVersions` (release)

3. **`extract_jira_content_async`** fetches `JiraIssue` but only extracts a subset of fields into `JiraContentExtraction`

4. **`JiraContentItem`** (in `qa_defects_tool_models.py`) has `status` and `priority` fields, but they're always empty because the source (`JiraContentExtraction`) doesn't have them

---

## 2. Proposed Solution

### 2.1 Overview

Enhance `JiraContentExtraction` to include the missing Jira fields, then propagate them through the data flow.

### 2.2 Fields to Add

| Field           | Type              | Source in JiraIssue | Description                                    |
|-----------------|-------------------|---------------------|------------------------------------------------|
| `status`        | `Optional[str]`   | `status`            | Current Jira status (e.g., "Open", "In Progress") |
| `priority`      | `Optional[str]`   | `priority`          | Priority level (e.g., "P1", "Critical")         |
| `assignee`      | `Optional[str]`   | `assignee`          | Assigned user                                   |
| `reporter`      | `Optional[str]`   | `reporter`          | Issue reporter                                  |
| `fix_versions`  | `List[str]`       | `fixVersions`       | Target release versions                         |
| `labels`        | `List[str]`       | `labels`            | Issue labels (includes ready state indicators) |
| `resolution`    | `Optional[str]`   | `resolution`        | Resolution status if resolved                   |
| `issue_type`    | `Optional[str]`   | `issuetype`         | Issue type (Bug, Story, etc.)                   |
| `components`    | `List[str]`       | `components`        | Component assignments                           |

**Note on Ready State**: Ready state is typically represented as a label in Jira (e.g., "Ready for Dev", "Ready for QA"). We capture it via the `labels` field rather than a separate field.

---

## 3. Backward Compatibility Analysis

### 3.1 Impact Assessment

| Component                          | Change Type      | Backward Compatible? | Notes                                      |
|------------------------------------|------------------|----------------------|--------------------------------------------|
| `JiraContentExtraction`            | **Additive**     | ✅ Yes              | New optional fields with defaults          |
| `JiraContentService`               | **Enhancement**  | ✅ Yes              | Populates new fields, existing behavior unchanged |
| `batch_extract_jira_content_tool`  | **Enhancement**  | ✅ Yes              | Maps new fields to JiraContentItem        |
| `JiraContentItem`                  | **No Change**    | ✅ Yes              | Already has `status`, `priority` fields   |
| `BatchExtractionResult`            | **No Change**    | ✅ Yes              | Contains List[JiraContentExtraction]      |
| Existing callers                   | **No Change**    | ✅ Yes              | New fields are optional with defaults     |

### 3.2 Backward Compatibility Guarantees

1. **Frozen Dataclass Immutability**: `JiraContentExtraction` is `frozen=True`, so adding new optional fields with defaults is safe
2. **Default Values**: All new fields have sensible defaults (`None` for Optional, `[]` for Lists)
3. **Existing Tests**: Will continue to pass as they don't rely on the new fields
4. **Serialization**: Dataclass to dict conversion will include new fields but consumers can ignore them

---

## 4. Implementation Plan

### Phase 1: Model Updates

#### 4.1.1 Update `JiraContentExtraction` (jira_content_models.py)

```python
@dataclass(frozen=True)
class JiraContentExtraction:
    """
    Immutable result of Jira content extraction.

    Contains raw content extracted from a Jira issue including
    description, comments, associated GitHub PR URLs, and issue metadata.
    
    Enhanced (2026-01-19): Added status, priority, assignee, reporter,
    fix_versions, labels, resolution, issue_type, components fields.
    """
    issue_key: str
    summary: str
    description: str
    comments: List[JiraComment]
    pr_urls: List[str]
    success: bool
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    # === NEW FIELDS (backward compatible with defaults) ===
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    fix_versions: List[str] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)
    resolution: Optional[str] = None
    issue_type: Optional[str] = None
    components: List[str] = field(default_factory=list)
```

#### 4.1.2 Update `JiraContentItem` (qa_defects_tool_models.py)

```python
class JiraContentItem(BaseModel):
    """
    Extracted content from a single Jira issue.

    Used as an element in BatchJiraContentResult.
    
    Enhanced (2026-01-19): Added assignee, reporter, fix_versions, labels,
    resolution, issue_type, components fields to provide complete issue context.
    """

    issue_key: str = Field(..., description="Jira issue key (e.g., BCDA-7997)")
    summary: str = Field(..., description="Issue summary/title")
    description: str = Field("", description="Issue description text")
    status: str = Field("", description="Current Jira status")
    priority: str = Field("", description="Jira priority field")
    issue_link: str = Field("", description="Full Jira URL")
    comments: List[str] = Field(default_factory=list, description="List of comment texts")
    pr_urls: List[str] = Field(
        default_factory=list, description="GitHub PR URLs extracted from description/comments"
    )
    success: bool = Field(True, description="Whether extraction succeeded for this issue")
    error_message: Optional[str] = Field(
        None, description="Error message if extraction failed"
    )
    
    # === NEW FIELDS ===
    assignee: str = Field("", description="Assigned user")
    reporter: str = Field("", description="Issue reporter")
    fix_versions: List[str] = Field(
        default_factory=list, 
        description="Target release versions (e.g., ['2024.1', '2024.2'])"
    )
    labels: List[str] = Field(
        default_factory=list, 
        description="Issue labels (may include ready state indicators)"
    )
    resolution: str = Field("", description="Resolution status if resolved")
    issue_type: str = Field("", description="Issue type (Bug, Story, Task, etc.)")
    components: List[str] = Field(
        default_factory=list,
        description="Component assignments"
    )
```

### Phase 2: Service Updates

#### 4.2.1 Update `extract_jira_content_async` (jira_content_service.py)

```python
async def extract_jira_content_async(
    self,
    issue_key: str,
    fetch_comments: bool = True,
    extract_prs: bool = True
) -> JiraContentExtraction:
    """Extract content from a single Jira issue."""
    try:
        from qm_app.services.jira_service.models.jira_search_model import JiraFetchOptions
        jira_issue = await self.get_issue_data_async(
            issue_key=issue_key,
            options=JiraFetchOptions(comments=fetch_comments)
        )

        if not jira_issue:
            return JiraContentExtraction(
                issue_key=issue_key,
                summary="",
                description="",
                comments=[],
                pr_urls=[],
                success=False,
                error_message=f"Issue {issue_key} not found"
            )

        # Extract PR URLs from comments if requested
        pr_urls = []
        if extract_prs and jira_issue.comments:
            pr_urls = GitHubPRService.extract_github_prs_from_comments(
                jira_issue.comments
            )

        # === ENHANCED: Include all issue metadata ===
        return JiraContentExtraction(
            issue_key=jira_issue.key,
            summary=jira_issue.summary,
            description=jira_issue.description_text,
            comments=jira_issue.comments,
            pr_urls=pr_urls,
            success=True,
            # New fields
            status=jira_issue.status,
            priority=jira_issue.priority,
            assignee=jira_issue.assignee,
            reporter=jira_issue.reporter,
            fix_versions=list(jira_issue.fixVersions) if jira_issue.fixVersions else [],
            labels=list(jira_issue.labels) if jira_issue.labels else [],
            resolution=jira_issue.resolution,
            issue_type=jira_issue.issuetype,
            components=list(jira_issue.components) if jira_issue.components else [],
        )

    except Exception as e:
        logger.error(f"Error extracting content for {issue_key}: {str(e)}")
        return JiraContentExtraction(
            issue_key=issue_key,
            summary="",
            description="",
            comments=[],
            pr_urls=[],
            success=False,
            error_message=str(e)
        )
```

### Phase 3: Tool Updates

#### 4.3.1 Update `batch_extract_jira_content_tool` (standard_tools.py)

```python
@function_tool
async def batch_extract_jira_content_tool(
    issue_keys: List[str],
) -> BatchJiraContentResult:
    """Extract content from multiple Jira issues in parallel."""
    # ... (validation code unchanged)

    try:
        content_service = JiraContentService()
        batch_result = await content_service.extract_jira_content_batch_async(
            issue_keys=issue_keys,
            fetch_comments=True,
            extract_prs=True,
        )

        items: List[JiraContentItem] = []
        all_pr_urls: set = set()
        jira_base_url = content_service.get_jira_server_info().get("baseUrl", "")

        for extraction in batch_result.results:
            if extraction.success:
                comment_texts = (
                    [c.body for c in extraction.comments]
                    if extraction.comments
                    else []
                )
                pr_urls = list(extraction.pr_urls) if extraction.pr_urls else []
                all_pr_urls.update(pr_urls)

                # === ENHANCED: Map all available fields ===
                items.append(
                    JiraContentItem(
                        issue_key=extraction.issue_key,
                        summary=extraction.summary or "",
                        description=extraction.description or "",
                        status=extraction.status or "",  # NEW: From extraction
                        priority=extraction.priority or "",  # NEW: From extraction
                        issue_link=(
                            f"{jira_base_url}/browse/{extraction.issue_key}"
                            if jira_base_url
                            else ""
                        ),
                        comments=comment_texts,
                        pr_urls=pr_urls,
                        success=True,
                        error_message=None,
                        # New fields
                        assignee=extraction.assignee or "",
                        reporter=extraction.reporter or "",
                        fix_versions=list(extraction.fix_versions) if extraction.fix_versions else [],
                        labels=list(extraction.labels) if extraction.labels else [],
                        resolution=extraction.resolution or "",
                        issue_type=extraction.issue_type or "",
                        components=list(extraction.components) if extraction.components else [],
                    )
                )
            else:
                items.append(
                    JiraContentItem(
                        issue_key=extraction.issue_key,
                        summary="",
                        description="",
                        status="",
                        priority="",
                        issue_link="",
                        comments=[],
                        pr_urls=[],
                        success=False,
                        error_message=extraction.error_message,
                        # New fields with defaults
                        assignee="",
                        reporter="",
                        fix_versions=[],
                        labels=[],
                        resolution="",
                        issue_type="",
                        components=[],
                    )
                )

        # ... (rest unchanged)
```

---

## 5. Test Updates

### 5.1 Update Mock Classes (test_standard_tools.py)

```python
@dataclass
class MockJiraContentExtraction:
    """Mock for JiraContentExtraction from jira_content_service."""

    issue_key: str
    summary: str
    description: str
    comments: List
    pr_urls: List[str]
    success: bool
    error_message: Optional[str] = None
    # === NEW FIELDS ===
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    fix_versions: List[str] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)
    resolution: Optional[str] = None
    issue_type: Optional[str] = None
    components: List[str] = field(default_factory=list)
```

### 5.2 New Test Cases

```python
class TestBatchExtractJiraContentToolEnhancedFields:
    """Tests for enhanced fields in batch_extract_jira_content_tool."""

    @pytest.mark.asyncio
    async def test_extract_with_all_metadata_fields(self):
        """Test that all metadata fields are extracted and mapped correctly."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-001",
                summary="Test issue summary",
                description="Test description",
                comments=[MockJiraComment(body="Comment 1")],
                pr_urls=["https://github.com/org/repo/pull/123"],
                success=True,
                # New fields
                status="In Progress",
                priority="P1",
                assignee="john.doe",
                reporter="jane.smith",
                fix_versions=["2024.1", "2024.2"],
                labels=["ready-for-dev", "critical"],
                resolution=None,
                issue_type="Bug",
                components=["Backend", "API"],
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=1,
                failed_count=0,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-001"]
            )

            # Assert
            assert result.success is True
            item = result.items[0]
            assert item.status == "In Progress"
            assert item.priority == "P1"
            assert item.assignee == "john.doe"
            assert item.reporter == "jane.smith"
            assert item.fix_versions == ["2024.1", "2024.2"]
            assert item.labels == ["ready-for-dev", "critical"]
            assert item.resolution == ""  # None -> ""
            assert item.issue_type == "Bug"
            assert item.components == ["Backend", "API"]

    @pytest.mark.asyncio
    async def test_extract_with_missing_optional_fields(self):
        """Test that missing optional fields default to empty strings/lists."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-002",
                summary="Minimal issue",
                description="",
                comments=[],
                pr_urls=[],
                success=True,
                # All new fields left as None/empty
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=1,
                failed_count=0,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-002"]
            )

            # Assert - all new fields should have safe defaults
            item = result.items[0]
            assert item.status == ""
            assert item.priority == ""
            assert item.assignee == ""
            assert item.reporter == ""
            assert item.fix_versions == []
            assert item.labels == []
            assert item.resolution == ""
            assert item.issue_type == ""
            assert item.components == []

    @pytest.mark.asyncio
    async def test_extract_failed_item_has_empty_fields(self):
        """Test that failed extractions have empty metadata fields."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-999",
                summary="",
                description="",
                comments=[],
                pr_urls=[],
                success=False,
                error_message="Issue not found",
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=0,
                failed_count=1,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-999"]
            )

            # Assert
            item = result.items[0]
            assert item.success is False
            assert item.status == ""
            assert item.priority == ""
            assert item.assignee == ""
            assert item.reporter == ""
            assert item.fix_versions == []
            assert item.labels == []
```

### 5.3 Integration Test with Real Data

```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_extract_real_jira_issue_has_status():
    """Integration test: verify status is extracted from real Jira issue."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        batch_extract_jira_content_tool,
    )
    
    # Use a known issue key from the test environment
    result = await batch_extract_jira_content_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"issue_keys": ["BCDA-7997"]})
    )
    
    data = json.loads(result) if isinstance(result, str) else result.model_dump()
    
    assert data["success"] is True
    assert len(data["items"]) == 1
    item = data["items"][0]
    
    # The status should NOT be empty for a real issue
    assert item["status"] != "", "Status should be populated from Jira"
    # Priority may or may not be set depending on issue
    # Assignee, reporter should be populated
    assert item["reporter"] != "" or item["assignee"] != "", "At least one user field should be populated"
```

---

## 6. Additional Tests for jira_content_service.py

### 6.1 Test for `JiraContentExtraction` Model

```python
# In qm_app/services/jira_service/tests/test_jira_content_service.py

class TestJiraContentExtractionEnhancedFields:
    """Tests for enhanced JiraContentExtraction fields."""
    
    def test_new_fields_have_defaults(self):
        """Test that new fields have sensible defaults for backward compatibility."""
        from qm_app.services.jira_service.models.jira_content_models import JiraContentExtraction
        
        # Create with minimal required fields
        extraction = JiraContentExtraction(
            issue_key="TEST-001",
            summary="Test",
            description="Desc",
            comments=[],
            pr_urls=[],
            success=True,
        )
        
        # All new fields should have defaults
        assert extraction.status is None
        assert extraction.priority is None
        assert extraction.assignee is None
        assert extraction.reporter is None
        assert extraction.fix_versions == []
        assert extraction.labels == []
        assert extraction.resolution is None
        assert extraction.issue_type is None
        assert extraction.components == []
    
    def test_new_fields_populated(self):
        """Test that new fields can be populated."""
        from qm_app.services.jira_service.models.jira_content_models import JiraContentExtraction
        
        extraction = JiraContentExtraction(
            issue_key="TEST-001",
            summary="Test",
            description="Desc",
            comments=[],
            pr_urls=[],
            success=True,
            status="Open",
            priority="P1",
            assignee="john.doe",
            reporter="jane.smith",
            fix_versions=["2024.1"],
            labels=["ready"],
            resolution=None,
            issue_type="Bug",
            components=["API"],
        )
        
        assert extraction.status == "Open"
        assert extraction.priority == "P1"
        assert extraction.assignee == "john.doe"
        assert extraction.reporter == "jane.smith"
        assert extraction.fix_versions == ["2024.1"]
        assert extraction.labels == ["ready"]
        assert extraction.issue_type == "Bug"
        assert extraction.components == ["API"]
```

### 6.2 Test for `extract_jira_content_async` Enhancement

```python
class TestExtractJiraContentAsyncEnhanced:
    """Tests for enhanced extract_jira_content_async method."""
    
    @pytest.mark.asyncio
    async def test_extracts_all_metadata_fields(self):
        """Test that extract_jira_content_async populates all new fields."""
        from qm_app.services.jira_service.jira_content_service import JiraContentService
        from qm_app.services.jira_service.models.jira_issue_model import JiraIssue
        
        # Mock JiraIssue with all fields
        mock_jira_issue = JiraIssue(
            key="TEST-001",
            id="12345",
            summary="Test Issue",
            description="Test description",
            status="In Review",
            priority="P2",
            assignee="dev.user",
            reporter="qa.user",
            fixVersions=["2024.Q1", "2024.Q2"],
            labels=["ready-for-qa", "regression"],
            resolution=None,
            issuetype="Bug",
            components=["Frontend", "Backend"],
            comments=[],
        )
        
        with patch.object(
            JiraContentService, 
            'get_issue_data_async', 
            new_callable=AsyncMock
        ) as mock_get:
            mock_get.return_value = mock_jira_issue
            
            service = JiraContentService()
            result = await service.extract_jira_content_async("TEST-001")
            
            assert result.success is True
            assert result.status == "In Review"
            assert result.priority == "P2"
            assert result.assignee == "dev.user"
            assert result.reporter == "qa.user"
            assert result.fix_versions == ["2024.Q1", "2024.Q2"]
            assert result.labels == ["ready-for-qa", "regression"]
            assert result.resolution is None
            assert result.issue_type == "Bug"
            assert result.components == ["Frontend", "Backend"]
```

---

## 7. Files To Modify

| File                                                                 | Change Type | Description                                      |
|----------------------------------------------------------------------|-------------|--------------------------------------------------|
| `qm_app/services/jira_service/models/jira_content_models.py`         | Modify      | Add new fields to `JiraContentExtraction`        |
| `qm_app/services/jira_service/jira_content_service.py`               | Modify      | Populate new fields in `extract_jira_content_async` |
| `qm_app/services/qa_service/qa_defects_service/models/qa_defects_tool_models.py` | Modify | Add new fields to `JiraContentItem`              |
| `qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py` | Modify   | Map new fields in `batch_extract_jira_content_tool` |
| `qm_app/services/jira_service/tests/test_jira_content_service.py`    | Modify      | Add tests for new fields                          |
| `qm_app/services/qa_service/qa_defects_service/tests/test_standard_tools.py` | Modify | Add tests for enhanced tool output               |

---

## 8. Implementation Checklist

- [x] **Phase 1: Model Updates** ✅ (Completed 2026-01-19)
  - [x] Update `JiraContentExtraction` dataclass with new optional fields
  - [x] Update `JiraContentItem` Pydantic model with new fields
  - [x] Verify frozen dataclass compatibility

- [x] **Phase 2: Service Updates** ✅ (Completed 2026-01-19)
  - [x] Update `extract_jira_content_async` to populate new fields from `JiraIssue`
  - [x] Update error case to include empty defaults for new fields

- [x] **Phase 3: Tool Updates** ✅ (Completed 2026-01-19)
  - [x] Update `batch_extract_jira_content_tool` to map all new fields
  - [x] Update error handling to include empty defaults
  - [x] Update `fetch_defect_context_tool` to pass new fields through

- [x] **Phase 4: Test Updates** ✅ (Completed 2026-01-19)
  - [x] Update `MockJiraContentExtraction` with new fields
  - [x] Add test for successful extraction with all fields populated
  - [x] Add test for missing optional fields defaulting correctly
  - [x] Add test for failed extraction having empty fields
  - [x] Add tests for `JiraContentExtraction` model defaults
  - [ ] Add integration test to verify real Jira data extraction (requires live environment)

- [x] **Phase 5: Verification** ✅ (Completed 2026-01-19)
  - [x] Run existing tests to verify backward compatibility (61 tests passed)
  - [x] Run new tests to verify enhanced functionality
  - [x] Added manual testing function in `debug_playground.py`

---

## 9. Rollback Plan

If issues arise:

1. **Revert Model Changes**: Remove new fields from `JiraContentExtraction` and `JiraContentItem`
2. **Revert Service Changes**: Remove field population in `extract_jira_content_async`
3. **Revert Tool Changes**: Remove field mapping in `batch_extract_jira_content_tool`

Since all changes are additive with optional defaults, partial rollback is possible:
- Keep model changes, revert service changes → New fields will always be `None`/`[]`
- This maintains backward compatibility while allowing gradual rollout

---

## 10. Open Questions

1. **Ready State Field**: Should we add a computed `ready_state: Optional[str]` property that extracts ready state from labels, or leave it to consumers to interpret labels?
   
   **Recommendation**: Leave as labels for now. Ready state conventions vary by team, so consumers should interpret labels based on their context.

2. **Custom Fields**: Should we also include `custom_fields` from `JiraIssue`?
   
   **Recommendation**: Not in this change. Custom fields are team-specific and would bloat the model. Can be a future enhancement.

3. **URL Field**: `JiraContentExtraction` doesn't have `url` but `JiraContentItem` has `issue_link`. Should we add `url` to `JiraContentExtraction`?
   
   **Recommendation**: No. The URL is dynamically constructed in the tool from `jira_base_url + issue_key`. This is the correct place for it.
