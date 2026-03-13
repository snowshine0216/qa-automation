# Weaviate Schema Design: Properties vs. Metadata

Date: 2026-02-05
Context: Findings from RCA Pattern Analyzer Schema Mismatch

## 1. Core Concepts

In Weaviate, distinguishing between **User-Defined Properties** and **System Metadata** is critical for effective search, filtering, and data retrieval.

### A. Properties (User-Defined)
Think of these as columns in a SQL table. You define them in your collection schema.
*   **Purpose**: Store the actual business data (e.g., `title`, `content`, `category`, `severity`).
*   **Vectorization**: Configurable per property.
    *   **Vectorize=True**: Contributes to the semantic "meaning" of the object. Used for `near_text` searches.
    *   **Vectorize=False**: Stored as-is. Used for **filtering** (e.g., `WHERE category = 'Export'`) or simply retrieving data.

### B. System Metadata (`_additional`)
These are built-in, auto-generated fields managed entirely by Weaviate.
*   **Purpose**: Operational tracking and search context.
*   **Fields**: `creation_time`, `last_update_time`, `id` (UUID), `distance` (vector similarity), `score` (keyword relevance).
*   **Vectorization**: Never vectorized.
*   **Usage**: Read-only access for lineage, debugging, or gauging search quality.

### C. The "Metadata" Property Anti-Pattern
A common mistake is creating a user-defined property named `metadata` (Text) and stuffing it with a JSON string containing important fields.

```python
# ❌ Anti-Pattern in Schema
PropertyConfig(name="metadata", data_type=DataType.TEXT, description="JSON string of attrs")

# ❌ Usage
object.properties["metadata"] = '{"category": "Export", "severity": "High"}'
```

**Why this fails:**
1.  **No Filtering**: You cannot filter on fields inside the JSON string (e.g., you cannot do `WHERE metadata.category = 'Export'`).
2.  **No Schema Validation**: Weaviate treats it as a blob of text.
3.  **Mapping Issues**: If your schema *also* has a top-level `category` property, it will remain `null` or `None` because the data is trapped inside the JSON string.

## 2. Best Practices Breakdown

| Feature | **User-Defined Property** | **System Metadata** | **JSON "Metadata" Blob** |
| :--- | :--- | :--- | :--- |
| **Primary Use** | Storing Business Data | System Operations & Lineage | Storing unstructured extras |
| **Search (Semantic)** | ✅ Yes (if `vectorize=True`) | ❌ No | ❌ No (typically `vectorize=False`) |
| **Filtering** | ✅ **Yes** (Fast & Efficient) | ⚠️ Limited (ID, Time) | ❌ **No** (Cannot filter contents) |
| **Best For...** | `title`, `content`, `category` | `creation_time`, `uuid` | Truly dynamic/unknown logging data |

## 3. Decision Guide

### When to use a separate **Property**:
*   You need to **filter** by this field (e.g., `category`, `status`, `author`, `severity`).
*   You need to **search** semantically against this field (e.g., `content`, `summary`, `abstract`).
*   You need strict **type safety** (Number, Boolean, Date).

### When to use **System Metadata**:
*   You need to know **when** a record was created or updated.
*   You need the **UUID** to delete or reference the object.
*   You need to know **how relevant** a result is (`distance`/`score`).

### When to use a **JSON Blob** (as properties):
*   **Rarely.** Only for truly unstructured data that will **never** be used for filtering or searching, just retrieved for display (e.g., `raw_api_response_payload`).
*   **Refactoring Tip:** If you find yourself putting `category` or `tags` into a JSON string, **stop**. Promote them to top-level properties in your schema immediately.

## 4. Implementation Checklist

When defining your Weaviate Schema:

1.  [ ] **Identify Filters**: List every field you might want to say `WHERE field = X` for. These **MUST** be top-level properties.
2.  [ ] **Identify Vectors**: List every field that contains meaning you want to find via similar concepts. Set `vectorize=True` for these.
3.  [ ] **Avoid Blobs**: Do not store structured data (JSON) in Text properties if you need to access that structure in queries.
4.  [ ] **Check Ingestion**: Ensure your insertion logic unpacks dictionaries into the flat structure expected by the schema.
