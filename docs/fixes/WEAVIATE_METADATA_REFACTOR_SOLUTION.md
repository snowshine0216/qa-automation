# Weaviate Metadata Refactor: Solution & Implementation Plan

**Date:** 2026-02-05  
**Author:** AI Assistant  
**Status:** Proposed  
**Priority:** High  
**Related Documents:** `docs/best_practices/WEAVIATE_SCHEME_DESGIN.md`

---

## Executive Summary

### Problem Statement

The current Weaviate implementation violates critical best practices outlined in our schema design guide:

1. **Metadata JSON Blob Anti-Pattern**: Properties like `category`, `severity`, and `related_issues` are being serialized into a JSON `metadata` string instead of being defined as top-level properties
2. **Data Type Mismatch**: Array fields (`category`, `related_issues`) are using `TEXT` instead of `TEXT_ARRAY`
3. **Property Dropping**: Properties are being lost during save operations because the schema doesn't match the data structure
4. **No Filtering Capability**: Cannot filter by category, severity, or related issues due to JSON blob storage

### Impact

- ❌ **Cannot filter** searches by category, severity, or related issues
- ❌ **Properties drop** during batch insertion (category, severity, related_issues return `None`)
- ❌ **Schema validation fails** silently
- ❌ **Poor search quality** due to missing filterable properties

### Solution Approach

Comprehensive refactor to:
1. Eliminate `metadata` JSON blob from all models and services
2. Add proper top-level properties with correct data types to schemas
3. Update `DocumentProperties` to support dynamic property mapping
4. Fix RCA analyzer prompt to use proper property structure
5. Update all tests and debug playgrounds

---

## Current Architecture Analysis

### 1. Current Data Flow (BROKEN)

```
RCA Analyzer Prompt
    ↓ (instructs LLM to create JSON metadata)
    {
        "metadata": "{\"category\": [...], \"severity\": \"high\", \"related_issues\": [...]}"
    }
    ↓
BatchDocumentInput (expects metadata: str)
    ↓
DocumentProperties (has metadata: str = "")
    ↓
to_dict() returns {"metadata": "{...}"}
    ↓
Weaviate Collection (schema has: metadata TEXT, category TEXT, severity TEXT, related_issues TEXT)
    ↓
❌ ISSUE: category, severity, related_issues are defined in schema but not populated!
❌ ISSUE: Data is trapped in metadata JSON string!
```

### 2. Problem Files Identified

#### **Core Models** (HIGH PRIORITY)
- `qm_app/services/storage/weaviate/models/weaviate_service_models.py`
  - `DocumentProperties` line 35: `metadata: str = ""`
  - `to_dict()` line 38-47: Returns hardcoded fields including metadata

- `qm_app/services/storage/weaviate/models/weaviate_tool_models.py`
  - `InsertDocumentInput` line 168-172: `metadata: Optional[str]`
  - `BatchDocumentInput` line 204: `metadata: Optional[str]`

#### **Services** (HIGH PRIORITY)
- `qm_app/services/storage/weaviate/weaviate_service.py`
  - Line 334-338: Default collection defines `metadata` as TEXT property

- `qm_app/services/storage/weaviate/tools/batch_insert_tool.py`
  - Line 37: Maps `metadata` field from input to DocumentProperties

#### **Analysis Scripts** (HIGH PRIORITY)
- `qm_app/services/shared/spikes/rca_pattern_analyzer.py`
  - Lines 260-280: Prompt instructs LLM to create metadata JSON  
  - Lines 355-396: Collection schema defines properties incorrectly
  - Properties use `WeaviateDataType.TEXT` instead of arrays

#### **Debug/Test Files** (MEDIUM PRIORITY)
- `qm_app/services/storage/weaviate/debug_playground_weaviate.py`
  - Line 141: Uses metadata JSON in examples
- `qm_app/services/storage/weaviate/debug_playground_search_delete.py`
  - Uses hardcoded property checks that may fail with new schema

#### **Tests** (MEDIUM PRIORITY)
- All test files use the old metadata pattern

---

## Solution Design

### Phase 1: Update Data Models

#### 1.1 Replace DocumentProperties with Dynamic Properties

**Current (weaviate_service_models.py)**:
```python
@dataclass(frozen=True)
class DocumentProperties:
    title: str
    content: str
    source_type: str
    source_id: str
    metadata: str = ""  # ❌ REMOVE THIS
    created_at: Optional[str] = None

    def to_dict(self) -> dict[str, str]:  # ❌ Hardcoded
        return {
            "title": self.title,
            "content": self.content,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "metadata": self.metadata,  # ❌ REMOVE
            "created_at": self.created_at or datetime.now(timezone.utc).isoformat(),
        }
```

**New (weaviate_service_models.py)**:
```python
@dataclass(frozen=True)
class DocumentProperties:
    """
    Document properties with dynamic field support.
    
    Required Fields:
        title: Document title (vectorized)
        content: Document content (vectorized)
        source_type: Source type identifier
        source_id: Unique source identifier
    
    Optional Standard Fields:
        created_at: Document creation timestamp
        
    Dynamic Fields (passed via extra_properties):
        category: List[str] - Hierarchical categories
        severity: str - Severity level (critical|high|medium|low)
        related_issues: List[str] - Related issue keys
        tags: List[str] - Additional tags
        ... any other collection-specific properties
    """
    
    title: str
    content: str
    source_type: str
    source_id: str
    created_at: Optional[str] = None
    extra_properties: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for Weaviate insertion."""
        base_props = {
            "title": self.title,
            "content": self.content,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "created_at": self.created_at or datetime.now(timezone.utc).isoformat(),
        }
        # Merge extra properties (category, severity, etc.)
        return {**base_props, **self.extra_properties}
```

#### 1.2 Update Tool Models

**Current (weaviate_tool_models.py)**:
```python
class BatchDocumentInput(BaseModel):
    title: str
    content: str
    source_type: SourceType
    source_id: str
    metadata: Optional[str] = None  # ❌ REMOVE
```

**New (weaviate_tool_models.py)**:
```python
class BatchDocumentInput(BaseModel):
    """
    Single document for batch insertion.
    
    Standard fields:
        title, content, source_type, source_id
        
    Dynamic fields (passed via extra_properties):
        Use extra_properties dict to pass collection-specific fields:
        - category: List[str]
        - severity: str  
        - related_issues: List[str]
        - tags: List[str], etc.
    """
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1, max_length=50000)
    source_type: SourceType = Field(...)
    source_id: str = Field(..., min_length=1, max_length=200)
    extra_properties: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional collection-specific properties (category, severity, tags, etc.)"
    )
```

### Phase 2: Update Schema Definitions

#### 2.1 Fix RCA Collection Schema

**Current (rca_pattern_analyzer.py, lines 355-396)**:
```python
PropertyConfig(
    name="category",
    data_type=WeaviateDataType.TEXT,  # ❌ Should be TEXT_ARRAY
    vectorize=False,
    description="Hierarchical category path",
),
PropertyConfig(
    name="related_issues",
    data_type=WeaviateDataType.TEXT,  # ❌ Should be TEXT_ARRAY
    vectorize=False,
    description="List of related Jira issue keys",
),
```

**New (rca_pattern_analyzer.py)**:
```python
PropertyConfig(
    name="category",
    data_type=WeaviateDataType.TEXT_ARRAY,  # ✅ Array type
    vectorize=False,
    description="Hierarchical category path as array",
),
PropertyConfig(
    name="severity",
    data_type=WeaviateDataType.TEXT,
    vectorize=False,
    description="Severity level: critical|high|medium|low",
),
PropertyConfig(
    name="related_issues",
    data_type=WeaviateDataType.TEXT_ARRAY,  # ✅ Array type
    vectorize=False,
    description="List of related Jira issue keys",
),
```

#### 2.2 Add TEXT_ARRAY to WeaviateDataType Enum

**File**: `qm_app/services/storage/weaviate/models/__init__.py` (or wherever WeaviateDataType is defined)

```python
class WeaviateDataType(str, Enum):
    """Weaviate property data types."""
    TEXT = "TEXT"
    TEXT_ARRAY = "TEXT_ARRAY"  # ✅ ADD THIS
    INT = "INT"
    INT_ARRAY = "INT_ARRAY"    # ✅ ADD THIS
    NUMBER = "NUMBER"
    NUMBER_ARRAY = "NUMBER_ARRAY"  # ✅ ADD THIS
    BOOLEAN = "BOOLEAN"
    BOOLEAN_ARRAY = "BOOLEAN_ARRAY"  # ✅ ADD THIS
    DATE = "DATE"
    UUID = "UUID"
    BLOB = "BLOB"
```

#### 2.3 Update Service Type Mapping

**File**: `qm_app/services/storage/weaviate/weaviate_service.py` (line 171-179)

**Current**:
```python
type_map = {
    WeaviateDataType.TEXT: DataType.TEXT,
    WeaviateDataType.INT: DataType.INT,
    # ...
}
```

**New**:
```python
type_map = {
    WeaviateDataType.TEXT: DataType.TEXT,
    WeaviateDataType.TEXT_ARRAY: DataType.TEXT_ARRAY,  # ✅ ADD  
    WeaviateDataType.INT: DataType.INT,
    WeaviateDataType.INT_ARRAY: DataType.INT_ARRAY,  # ✅ ADD
    WeaviateDataType.NUMBER: DataType.NUMBER,
    WeaviateDataType.NUMBER_ARRAY: DataType.NUMBER_ARRAY,  # ✅ ADD
    WeaviateDataType.BOOLEAN: DataType.BOOL,
    WeaviateDataType.BOOLEAN_ARRAY: DataType.BOOL_ARRAY,  # ✅ ADD
    # ...
}
```

### Phase 3: Fix RCA Analyzer Prompt

#### 3.1 Update Prompt Instructions

**Current (rca_pattern_analyzer.py, lines 260-280)**:
```python
**Metadata (JSON):**

{
  "type": "rca",
  "category": [hierarchical category path],
  "severity": "critical|high|medium|low",
  "related_issues": [list of Jira issue keys]
}
```


**New**:
```python
### Step 2.2: Document Structure for Each Category

For EACH category, create a document with the following SEPARATE fields (NOT as JSON metadata):

**Individual Properties:**
- **title**: str - Use the category name as the document title (e.g., "Export - Excel Performance")
- **content**: str - Include:
  - Common Pattern: The identified common pattern for this category
  - Category-Level Recommendations: Specific recommendations for this category
- **type**: str - Always set to "rca"
- **category**: List[str] - Hierarchical category path as a list/array
  - Example: ["export", "excel", "performance"]
- **severity**: str - Severity level based on issue severity in this category
  - Values: "critical" | "high" | "medium" | "low"
- **related_issues**: List[str] - List of Jira issue keys in this category as an array
  - Example: ["BCDA-123", "BCDA-456"]

**IMPORTANT**: Each property must be passed as a SEPARATE field in the tool call, NOT as a nested JSON object.

**Example Tool Call**:
```
batch_insert_documents_tool(
    collection_name="RCAReports",
    documents=[
        {
            "title": "Export - Excel Performance",
            "content": "Common Pattern: Memory leaks in Excel export...\\n\\nRecommendations: 1. Implement streaming...",
            "source_type": "RCA",
            "source_id": "RCA-EXPORT-EXCEL-001",
            "extra_properties": {
                "type": "rca",
                "category": ["export", "excel", "performance"],  # ✅ Array
                "severity": "high",
                "related_issues": ["BCDA-123", "BCDA-456"]  # ✅ Array
            }
        }
    ]
)
```
```

### Phase 4: Update Batch Insert Tool

**File**: `qm_app/services/storage/weaviate/tools/batch_insert_tool.py`

**Current (lines 19-40)**:
```python
def _convert_to_document_properties_list(
    documents: List[BatchDocumentInput],
) -> List[DocumentProperties]:
    return [
        DocumentProperties(
            title=doc.title,
            content=doc.content,
            source_type=doc.source_type.value,
            source_id=doc.source_id,
            metadata=doc.metadata or "",  # ❌ REMOVE
        )
        for doc in documents
    ]
```

**New**:
```python
def _convert_to_document_properties_list(
    documents: List[BatchDocumentInput],
) -> List[DocumentProperties]:
    """
    Convert BatchDocumentInput to DocumentProperties.
    
    Maps extra_properties from input directly to DocumentProperties.
    """
    return [
        DocumentProperties(
            title=doc.title,
            content=doc.content,
            source_type=doc.source_type.value,
            source_id=doc.source_id,
            extra_properties=doc.extra_properties,  # ✅ Pass through
        )
        for doc in documents
    ]
```

### Phase 5: Remove Default Metadata Property

**File**: `qm_app/services/storage/weaviate/weaviate_service.py` (lines 308-344)

**Remove**:
```python
PropertyConfig(
    name="metadata",  # ❌ REMOVE THIS ENTIRE PROPERTY
    data_type=WeaviateDataType.TEXT,
    vectorize=False,
    description="JSON metadata string",
),
```

---

## Implementation Checklist

### Priority 1: Core Models & Types
- [ ] Update `WeaviateDataType` enum to include array types
- [ ] Update `weaviate_service.py` type mapping to include arrays
- [ ] Refactor `DocumentProperties` to use `extra_properties`
- [ ] Update `BatchDocumentInput` to use `extra_properties`
- [ ] Update `InsertDocumentInput` to use `extra_properties`
- [ ] Remove `metadata` validators from tool models

### Priority 2: Schema & Service Updates
- [ ] Update RCA collection schema in `rca_pattern_analyzer.py` to use arrays
- [ ] Remove `metadata` property from default collection schema
- [ ] Update `batch_insert_tool.py` to pass `extra_properties`
- [ ] Update `insert_document_tool.py` to pass `extra_properties`

### Priority 3: RCA Analyzer
- [ ] Fix RCA analyzer prompt to instruct proper property structure
- [ ] Update document structure examples in prompt
- [ ] Add validation to ensure arrays are passed correctly

### Priority 4: Debug & Tests
- [ ] Update `debug_playground_weaviate.py` examples
- [ ] Update `debug_playground_search_delete.py` property references
- [ ] Fix all unit tests to use new property structure
- [ ] Add tests for array properties
- [ ] Add tests for extra_properties mapping

### Priority 5: Validation  
- [ ] Run RCA analyzer end-to-end test
- [ ] Verify properties no longer drop
- [ ] Verify filtering works on category, severity, related_issues
- [ ] Verify search results contain all properties
- [ ] Verify backward compatibility (not needed)

---

## Migration Strategy

### Option A: Clean Slate (Recommended for Development)

1. **Delete existing RCAReports collection**:
   ```python
   await service.delete_collection("RCAReports")
   ```

2. **Re-run RCA analyzer** with fixed schema and prompt

3. **Verify data** contains all properties

### Option B: Data Migration (For Production)

1. **Read existing documents**:
   ```python
   results = await service.fetch_objects(
       FetchObjectsInput(collection_name="RCAReports", limit=1000)
   )
   ```

2. **Parse metadata JSON and extract** fields

3. **Create new collection** with correct schema

4. **Insert migrated data** with proper array properties

---

## Risk Assessment

### High Risk Areas
1. **Breaking Changes**: All existing code using `metadata` will break
2. **Test Failures**: All tests using old metadata pattern will fail
3. **Data Loss**: If migration not done correctly

### Mitigation
1. **Comprehensive Testing**: Test each change incrementally
2. **Backup**: Keep backup of existing data before migration
3. **Rollback Plan**: Can revert changes via git

---

## Success Criteria

✅ **After Implementation**:
1. RCA documents save with `category`, `severity`, `related_issues` as top-level properties
2. All properties are arrays where appropriate (`category: List[str]`, `related_issues: List[str]`)
3. Can filter searches by `category`, `severity`, `related_issues`
4. No properties drop during batch insert
5. All unit tests pass
6. Debug playgrounds work correctly

---

## Appendix A: Weaviate Best Practices Reference

From `docs/best_practices/WEAVIATE_SCHEME_DESGIN.md`:

### ✅ DO:
- Use user-defined properties for filterable fields
- Use `TEXT_ARRAY` for array values (categories, tags, issue lists)
- Set `vectorize=False` for filter-only properties
- Define properties explicitly in schema (no auto-schema in production)

### ❌ DON'T:
- Store structured data in JSON blobs as TEXT properties
- Use TEXT when you need TEXT_ARRAY
- Rely on auto-schema in production
- Store filterable fields in metadata strings

---

## Appendix B: Example Property Configurations

### For RCA Reports:
```python
properties = [
    PropertyConfig(name="title", data_type=WeaviateDataType.TEXT, vectorize=True),
    PropertyConfig(name="content", data_type=WeaviateDataType.TEXT, vectorize=True),
    PropertyConfig(name="type", data_type=WeaviateDataType.TEXT, vectorize=False),
    PropertyConfig(name="category", data_type=WeaviateDataType.TEXT_ARRAY, vectorize=False),
    PropertyConfig(name="severity", data_type=WeaviateDataType.TEXT, vectorize=False),
    PropertyConfig(name="related_issues", data_type=WeaviateDataType.TEXT_ARRAY, vectorize=False),
]
```

### For QA Documents:
```python
properties = [
    PropertyConfig(name="title", data_type=WeaviateDataType.TEXT, vectorize=True),
    PropertyConfig(name="content", data_type=WeaviateDataType.TEXT, vectorize=True),
    PropertyConfig(name="source_type", data_type=WeaviateDataType.TEXT, vectorize=False),
    PropertyConfig(name="source_id", data_type=WeaviateDataType.TEXT, vectorize=False),
    PropertyConfig(name="tags", data_type=WeaviateDataType.TEXT_ARRAY, vectorize=False),
    PropertyConfig(name="created_at", data_type=WeaviateDataType.DATE, vectorize=False),
]
```

---

## Next Steps

1. **Review this document** with the team
2. **Prioritize implementation** based on impact
3. **Create feature branch** for refactor
4. **Implement changes** in order of checklist
5. **Test thoroughly** at each step
6. **Merge to main** after all tests pass

**Estimated Effort**: 4-6 hours for full implementation and testing
