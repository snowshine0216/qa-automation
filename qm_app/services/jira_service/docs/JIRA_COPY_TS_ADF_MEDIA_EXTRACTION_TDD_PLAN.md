# Implementation & TDD Architect Plan: ADF Media Extraction & Copy
> **Revision 3** — Option A (safe-create + 2-pass patch) integrated. Fixes Stage 1 HTTP 400 caused by sending foreign media UUIDs in the create payload.

---

## 1. Requirement Analysis

### Background
When copying Jira Test Sets, the description often contains Atlassian Document Format (ADF) elements, including media files (images, documents) represented as `media` blocks. A simple copy of the ADF JSON to a new issue results in broken images because the new issue does not have access to the media IDs of the source issue, and the physical attachments are not present on the new ticket.

### Objectives
- **Extract**: Identify all media nodes (`type: "media"` blocks, nested inside `type: "mediaSingle"` or other blocks) within the source test set's ADF description.
- **Copy**: Download the physical attachments from the source ticket and upload them to the newly cloned test set.
- **Map & Update**: Replace the original media IDs in the target ADF description with the newly generated media IDs obtained after the upload. Any media nodes that fail to copy are stripped from the final update payload to avoid HTTP 400 errors.

### Non-Functional Requirements
- **Performance**: Media uploading runs as a fourth parallel task alongside `_update_story_points`, `_create_subtasks`, and `_create_groups_links`. It must not block the critical path.
- **Resilience**: All network calls (download, upload, UUID resolution) use `retry_async_call` with exponential backoff. A single-attachment failure must not abort the full pipeline.
- **Independence**: A failed media copy leaves the ticket with a text-only description (acceptable fallback). It is logged as a warning, not an error, so the overall copy status remains `SUCCESS` or `WARNING`.
- **No disk I/O**: Attachment binary content is buffered in `io.BytesIO` (in-memory). No temp files are written to disk.
- **Safe Create Payload** *(new — fixes Stage 1 HTTP 400)*: The ADF description passed to `create_issue` must never contain `mediaSingle` or `media` nodes. These nodes carry Atlassian Media Service UUIDs that are scoped to the source issue's upload context; Jira rejects them with **400 Bad Request** when creating a new issue. `_prepare_create_fields` calls `strip_media_nodes_from_adf(adf)` before building the create payload. The `_copy_media_with_adf_update` 4th parallel task later migrates the attachments and patches the description with the correct new media UUIDs (2-pass strategy).

---

## 2. Codebase Exploration & Integration Strategy

```
qm_app/services/jira_service/
├── models/
│   └── jira_data_model.py          ← ADD: MediaMappingResult dataclass
├── utils/
│   └── adf_parser.py               ← ADD: extract_media_nodes, rebuild_adf_with_media_mapping
│                                          (Handles both full stripping and mapped patching)
├── jira_operation_service.py       ← ADD: _copy_media_with_adf_update + 5 private helpers
│                                          MODIFY: copy_data_async_with_job_tracking (4th parallel task)
│                                          MODIFY: _prepare_create_fields (strip media before create)  ← NEW
└── tests/
    └── test_adf_media_ops.py       ← NEW: unit tests for adf_parser functions (incl. strip fn)
    └── test_jira_copy_media.py     ← NEW: unit tests for _copy_media_with_adf_update
```

**Key dependency facts:**
- `jira_operation_service.py` inherits `JiraService → JiraBaseService`.
- `self.jira_service` is the raw python-jira client (`jira.JIRA` instance).
- `self.jira_service._session` is a `requests.Session`-compatible object used for raw HTTP calls.
- `sync_to_async` wraps all blocking python-jira calls to avoid blocking the event loop.
- `retry_async_call` from `qm_app.utils.retry` provides exponential backoff for all network operations.
- The `status_service` is used to track per-stage status; the new stage is named `"copy_media"`.

---

## 3. Architecture & Data Models

### 3.1 Full Workflow (end-to-end)

> **Option A — Safe-create + 2-pass description patch**
> The create payload carries a media-stripped ADF (text only). After creation, the 4th parallel task migrates all attachments and patches the description with the correct new media UUIDs.

```
copy_data_async_with_job_tracking(request, job_id)
│
├─ [1] Discovery         → get_jira_test_set_fields_async_cached(source_key)
│                           └─ returns JiraTestSetFields (includes description_adf)
│
├─ [2] Field Preparation → _prepare_create_fields(...)
│                           ├─ source description_adf contains media nodes?
│                           │   YES → rebuild_adf_with_media_mapping(description_adf) (empty mapping)
│                           │            └─ deep copy with all media elements removed
│                           │         prepared_fields["description"] = stripped_adf  ← safe for create
│                           │   NO  → prepared_fields["description"] = description_adf (unchanged)
│                           └─ original description_adf preserved on jira_test_set_fields for Step 4
│
├─ [3] Issue Creation    → _create_test_set_copy_with_retry(prepared_fields)
│                           └─ succeeds (no foreign media UUIDs in payload → no 400)
│                              new_test_set["key"] is now available
│
└─ [4] Parallel Tasks    → asyncio.gather(
        _update_story_points(...),
        _create_subtasks(...),
        _create_groups_links(...),
        _copy_media_with_adf_update(         ← 4th task (2nd pass for description)
            source_key,
            new_test_set["key"],
            jira_test_set_fields.description_adf,   ← original ADF (with media nodes)
            response
        )
   )
```

**Fallback behaviour**: If `_copy_media_with_adf_update` fails entirely, the new issue retains the stripped (text-only) description. All text content is preserved. The failure is surfaced as a `WARNING` on the response and `"copy_media": "failed"` in the status service.

```
_copy_media_with_adf_update(source_key, target_key, adf_description, response)
│
├─ extract_media_nodes(adf_description)
│   └─ returns List[media_node_dict]  (empty list → early return {})
│
├─ _get_issue_attachments(source_key)
│   └─ returns List[Attachment]
│
├─ _map_media_uuids_to_attachments(attachments, media_nodes)
│   └─ for each attachment, calls _resolve_attachment_media_uuid(attachment)
│      via HTTP GET (no redirect) on attachment.content URL
│      extracting UUID from Location header redirect URL
│   └─ returns Dict[old_uuid → Attachment]
│
├─ for each (old_uuid, attachment):
│   └─ _transfer_single_attachment(old_uuid, attachment, target_key)
│       ├─ download binary  → retry_async_call(_session.get(attachment.content))
│       ├─ upload binary    → retry_async_call(jira_service.add_attachment(...))
│       ├─ resolve new UUID → _resolve_attachment_media_uuid(new_attachment)
│       └─ returns MediaMappingResult(old_uuid, new_uuid, filename, status)
│
├─ build old_to_new_mapping: Dict[str, str]
│
├─ if old_to_new_mapping or failed_to_copy:
│   └─ rebuild_adf_with_media_mapping(adf_description, old_to_new_mapping)
│       └─ deep-copies ADF, applying new IDs and stripping unmapped ones
│   └─ _update_issue_description_adf(target_key, new_adf)
│
└─ return {"total": N, "succeeded": M, "failed": K, "mapping": {...}}
```

### 3.2 Media UUID Resolution — The Critical Link

The ADF `media` block stores a **Atlassian Media Service UUID** (e.g. `"attrs": {"id": "3a7b1c2d-..."}`). The python-jira `Attachment` object exposes only a **numeric attachment ID** (`attachment.id = "10001"`). These are different identifier namespaces.

**Resolution approach**: The attachment's `content` URL (e.g. `https://domain.atlassian.net/rest/api/3/attachment/content/10001`) redirects (HTTP 302) to the Atlassian Media service URL:
```
https://api.media.atlassian.com/file/{mediaUUID}/binary?token=...
```
By making a GET request with `allow_redirects=False` and reading the `Location` header, we can extract the UUID with a regex pattern.

```
attachment.content URL
    └─ HTTP GET (no redirect)
        └─ 302 Location: https://api.media.atlassian.com/file/{UUID}/binary?token=...
                                                                    ↑
                                                          This is the ADF media id
```

### 3.3 Shared Data Model

**File:** `qm_app/services/jira_service/models/jira_data_model.py`

> **Gap fixed**: Original plan used `pydantic.BaseModel`. The codebase uses `@dataclass` exclusively. Changed accordingly.

```python
@dataclass
class MediaMappingResult:
    old_media_id: str
    filename: str
    status: str                      # "SUCCESS" | "FAILED"
    new_media_id: Optional[str] = None
    error_message: Optional[str] = None
```

---

## 4. API & Interface Specs

### 4.1 `utils/adf_parser.py` — New Module-Level Functions

```python
from typing import Dict, Any, List, Optional
import copy

def extract_media_nodes(adf_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Recursively collect all nodes with type='media' or 'mediaInline' from the ADF tree.
    Returns direct references (not copies). Returns [] for None/non-dict input.
    """
    nodes: List[Dict[str, Any]] = []
    if not adf_data or not isinstance(adf_data, dict):
        return nodes
        
    node_type = adf_data.get('type')
    if node_type in ('media', 'mediaInline'):
        nodes.append(adf_data)
        
    for child in adf_data.get('content', []):
        nodes.extend(extract_media_nodes(child))
    return nodes


def rebuild_adf_with_media_mapping(
    adf_data: Dict[str, Any], mapping: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Recursively rebuilds the ADF description:
    1. If `mapping` is empty (Create phase), strips ALL media/mediaInline nodes and
       empty mediaSingle/mediaGroup containers.
    2. If `mapping` has values (Update phase), replaces the 'id' for mapped media nodes,
       and strips ANY unmapped media nodes to avoid HTTP 400 errors from Jira.
       
    All textual content is preserved. Original adf_data is never mutated.
    """
    mapping = mapping or {}

    if not adf_data or not isinstance(adf_data, dict):
        return {}

    def _rebuild(node: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        node_type = node.get('type')

        # Base case: media or mediaInline
        if node_type in ('media', 'mediaInline'):
            old_id = node.get('attrs', {}).get('id')
            if old_id and old_id in mapping:
                result_node = copy.deepcopy(node)
                result_node['attrs']['id'] = mapping[old_id]
                return result_node
            # Strip unmapped
            return None

        # Recursive case: process children
        result_node = {k: v for k, v in node.items() if k != 'content'}
        children = node.get('content', [])

        if children:
            valid_children = []
            for child in children:
                processed = _rebuild(child)
                if processed is not None:
                    valid_children.append(processed)

            # For media containers, they only survive if they hold valid children
            if node_type in ('mediaSingle', 'mediaGroup'):
                if valid_children:
                    result_node['content'] = valid_children
                    return result_node
                return None

            if valid_children:
                result_node['content'] = valid_children

        return result_node

    result = _rebuild(adf_data)
    # Ensure a valid top-level doc is returned
    if not result or result.get('type') != 'doc':
        return {"type": "doc", "version": 1, "content": []}
        
    return result
```

### 4.2 `jira_operation_service.py` — New & Modified Methods

#### New imports and module constant

```python
import io
import re
from qm_app.services.jira_service.utils.adf_parser import (
    extract_media_nodes,
    rebuild_adf_with_media_mapping,
)
from qm_app.services.jira_service.models.jira_data_model import MediaMappingResult

# ── UUID regex for Atlassian Media service redirect URLs ───────────────
_MEDIA_UUID_RE = re.compile(
    r'/file/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/'
)
```

#### Modified: `_prepare_create_fields` (Option A fix)

Only the ADF description assignment block changes. The rest of `_prepare_create_fields` is unchanged.

```python
# BEFORE (causes HTTP 400 when ADF contains mediaSingle/media nodes):
if hasattr(prepared_fields, 'description_adf') and prepared_fields.description_adf:
    returned_fields['description'] = prepared_fields.description_adf

# AFTER (safe create payload — media nodes stripped):
if hasattr(prepared_fields, 'description_adf') and prepared_fields.description_adf:
    returned_fields['description'] = rebuild_adf_with_media_mapping(prepared_fields.description_adf)
    logger.debug(f"ADF description stripped of media nodes for safe create on {source_test_set_key}")
```

> `jira_test_set_fields.description_adf` (the original, un-stripped ADF) is passed directly to `_copy_media_with_adf_update` in Step 4 — it is **never** sourced from `prepared_fields`.

#### Primary orchestration (new): `_copy_media_with_adf_update`

```python
async def _copy_media_with_adf_update(
    self,
    source_issue_key: str,
    target_issue_key: str,
    adf_description: dict,
    response: JiraCopyResponse,
) -> Dict[str, Any]:
    """
    2nd-pass description pipeline (Option A):
    1. Extract media nodes from the original source ADF.
    2. Fetch source attachments.
    3. Resolve ADF UUID → Attachment mapping.
    4. Download each attachment; upload to target; resolve new UUID.
    5. Patch target description with re-mapped ADF (full, including new media IDs).

    The target issue was created with a media-stripped description (Step 3).
    This method replaces that with the complete description once media is migrated.

    Never raises. Per-attachment failures are logged as warnings.
    Returns summary dict: {total, succeeded, failed, mapping}.
    """
    try:
        media_nodes = extract_media_nodes(adf_description)
        if not media_nodes:
            logger.info(f"No media blocks in ADF for {source_issue_key}, skipping media copy.")
            return {}

        logger.info(f"Identified {len(media_nodes)} media blocks in ADF for {source_issue_key}.")

        source_attachments = await self._get_issue_attachments(source_issue_key)
        old_uuid_to_attachment = await self._map_media_uuids_to_attachments(
            source_attachments, media_nodes
        )
        logger.info(
            f"Resolved {len(old_uuid_to_attachment)}/{len(media_nodes)} "
            f"media UUIDs to attachments for {source_issue_key}."
        )

        transfer_results: List[MediaMappingResult] = await asyncio.gather(
            *[
                self._transfer_single_attachment(uuid, att, target_issue_key)
                for uuid, att in old_uuid_to_attachment.items()
            ]
        )

        old_to_new: Dict[str, str] = {
            r.old_media_id: r.new_media_id
            for r in transfer_results
            if r.status == "SUCCESS" and r.new_media_id
        }

        for r in transfer_results:
            if r.status == "FAILED":
                logger.warning(
                    f"Failed to copy media '{r.filename}': {r.error_message}. "
                    "Proceeding with text-only description."
                )
                response.add_warning(
                    f"Media copy failed for '{r.filename}': {r.error_message}", "Media Copy"
                )

        if old_to_new or len(transfer_results) > 0:
            new_adf = rebuild_adf_with_media_mapping(adf_description, old_to_new)
            await self._update_issue_description_adf(target_issue_key, new_adf)
            logger.info(
                f"Patched ADF description on {target_issue_key} "
                f"with {len(old_to_new)} new media IDs and stripped {len(transfer_results) - len(old_to_new)} failed IDs."
            )

        summary = {
            "total": len(media_nodes),
            "succeeded": len(old_to_new),
            "failed": len(transfer_results) - len(old_to_new),
            "mapping": old_to_new,
        }
        logger.info(f"Media copy complete for {target_issue_key}: {summary}")
        return summary

    except Exception as e:
        logger.error(f"Unexpected error in _copy_media_with_adf_update: {e}")
        response.add_warning(f"Media copy aborted unexpectedly: {e}", "Media Copy")
        return {}
```

#### Private helpers (all new)

```python
async def _get_issue_attachments(self, issue_key: str) -> List[Any]:
    """
    Fetch attachment objects from issue.fields.attachment.
    Returns [] on any failure.
    Uses retry_async_call with max_attempts=3.
    """
    try:
        async def _fetch():
            issue = await sync_to_async(self.jira_service.issue)(issue_key)
            return getattr(issue.fields, 'attachment', []) or []
        return await retry_async_call(_fetch, max_attempts=3, min_wait=1.0, max_wait=15.0)
    except Exception as e:
        logger.error(f"Failed to fetch attachments for {issue_key}: {e}")
        return []


async def _resolve_attachment_media_uuid(self, attachment: Any) -> Optional[str]:
    """
    Follow attachment.content URL (no redirect) and extract Atlassian
    Media Service UUID from the Location header using regex:
        r'/file/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})/'
    Returns None on any failure (network error, no Location header, UUID not found).
    Uses retry_async_call with max_attempts=2, max_wait=5.0.
    """
    try:
        async def _resolve():
            resp = await sync_to_async(self.jira_service._session.get)(
                attachment.content, allow_redirects=False
            )
            location = resp.headers.get('Location', '')
            match = _MEDIA_UUID_RE.search(location)
            return match.group(1) if match else None
        return await retry_async_call(_resolve, max_attempts=2, min_wait=0.5, max_wait=5.0)
    except Exception as e:
        logger.debug(f"Could not resolve media UUID for attachment {attachment.id}: {e}")
        return None


async def _map_media_uuids_to_attachments(
    self,
    attachments: List[Any],
    media_nodes: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Resolve media UUIDs for all attachments concurrently (asyncio.gather).
    Returns Dict[adf_media_uuid → Attachment] for UUIDs that appear in
    both the ADF media nodes and the resolved attachment list.
    Attachments whose UUID cannot be resolved are silently skipped.
    """
    target_uuids = {
        node.get('attrs', {}).get('id') for node in media_nodes
    } - {None}

    if not target_uuids or not attachments:
        return {}

    resolved = await asyncio.gather(
        *[self._resolve_attachment_media_uuid(att) for att in attachments],
        return_exceptions=True,
    )

    return {
        uuid: att
        for att, uuid in zip(attachments, resolved)
        if isinstance(uuid, str) and uuid in target_uuids
    }


async def _transfer_single_attachment(
    self,
    old_uuid: str,
    attachment: Any,
    target_issue_key: str,
) -> MediaMappingResult:
    """
    Download attachment binary (retry, in-memory BytesIO).
    Upload to target_issue_key (retry).
    Resolve new media UUID from uploaded attachment.
    Returns MediaMappingResult with status="SUCCESS" or "FAILED".
    Never raises.
    """
    filename = getattr(attachment, 'filename', 'unknown')
    try:
        async def _download():
            resp = await sync_to_async(self.jira_service._session.get)(attachment.content)
            resp.raise_for_status()
            return resp.content

        content = await retry_async_call(_download, max_attempts=3, min_wait=1.0, max_wait=30.0)

        async def _upload():
            return await sync_to_async(self.jira_service.add_attachment)(
                issue=target_issue_key,
                attachment=io.BytesIO(content),
                filename=filename,
            )

        new_attachment = await retry_async_call(_upload, max_attempts=3, min_wait=1.0, max_wait=30.0)
        new_uuid = await self._resolve_attachment_media_uuid(new_attachment)

        if new_uuid:
            return MediaMappingResult(
                old_media_id=old_uuid, new_media_id=new_uuid,
                filename=filename, status="SUCCESS",
            )
        return MediaMappingResult(
            old_media_id=old_uuid, filename=filename, status="FAILED",
            error_message="Uploaded but could not resolve new media UUID",
        )
    except Exception as e:
        return MediaMappingResult(
            old_media_id=old_uuid, filename=filename,
            status="FAILED", error_message=str(e),
        )


async def _update_issue_description_adf(
    self,
    issue_key: str,
    new_adf: Dict[str, Any],
) -> None:
    """
    PATCH the description field of issue_key with new_adf via issue.update().
    Uses retry_async_call with max_attempts=3.
    Raises on final failure (caller handles).
    """
    async def _update():
        issue = await sync_to_async(self.jira_service.issue)(issue_key)
        await sync_to_async(issue.update)(fields={'description': new_adf})
    await retry_async_call(_update, max_attempts=3, min_wait=1.0, max_wait=30.0)
```

#### Integration into `copy_data_async_with_job_tracking` (modification)

Replace the current 3-task `asyncio.gather` block (step 4-6) with a 4-task version:

```python
# ── existing 3 tasks ──────────────────────────────────────────────────
story_points_task = self._update_story_points(...)
subtasks_task     = self._create_subtasks(...)
groups_links_task = self._create_groups_links(...)

# ── NEW 4th task ───────────────────────────────────────────────────────
adf_description = getattr(jira_test_set_fields, 'description_adf', None) or {}
media_copy_task = self._copy_media_with_adf_update(
    source_test_set_key,
    new_test_set["key"],
    adf_description,
    response,
)

results = await asyncio.gather(
    story_points_task,
    subtasks_task,
    groups_links_task,
    media_copy_task,          # ← added
    return_exceptions=True,
)

story_points_result, subtasks_result, groups_links_result, media_copy_result = results

# … existing result checks for first three …

# NEW: handle media copy result
if isinstance(media_copy_result, Exception):
    response.add_warning(str(media_copy_result), "Media Copy")
    self.status_service.update_test_set_stage_status(
        job_id, source_test_set_key, "copy_media", "failed", str(media_copy_result)
    )
else:
    self.status_service.update_test_set_stage_status(
        job_id, source_test_set_key, "copy_media", "success"
    )
```

---

## 5. Test Strategy Requirements

### 5.1 Coverage Matrix

| Scope | Case Type | Requirement |
| :---- | :-------- | :---------- |
| `rebuild_adf_with_media_mapping` | Happy | Mapping empty (`{}`) → removes `mediaSingle`, `mediaGroup`, `media`, `mediaInline`, returns text |
| `rebuild_adf_with_media_mapping` | Happy | Mapping has 2 IDs → replaces IDs, keeps nodes |
| `rebuild_adf_with_media_mapping` | Edge | Mapping has 1 success, 1 missing ID → mapped ID survives, missing ID is stripped |
| `rebuild_adf_with_media_mapping` | Edge | Empty ADF or malformed dict → returns `{"type": "doc", "version": 1, "content": []}` |
| `rebuild_adf_with_media_mapping` | Edge | Original ADF dict is not mutated |
| `_prepare_create_fields` | Happy | ADF with media nodes → `returned_fields["description"]` contains no media nodes |
| `_prepare_create_fields` | Edge | No `description_adf` on source fields → no `description` key in returned fields |
| `extract_media_nodes` | Happy | Single `mediaSingle > media` node; returns list of length 1 |
| `extract_media_nodes` | Happy | `mediaInline` nodes are extracted successfully |
| `extract_media_nodes` | Happy | Multiple media nodes at different nesting depths; all returned |
| `extract_media_nodes` | Edge | Empty `content: []` → returns `[]` |
| `extract_media_nodes` | Edge | `None` / non-dict input → returns `[]` |
| `_copy_media_with_adf_update` | Happy | 2 media nodes resolved and transferred → `_update_issue_description_adf` called once with re-mapped full ADF |
| `_copy_media_with_adf_update` | Negative | All attachment uploads fail → returns `{"succeeded": 0, "failed": 2}`, `_update_issue_description_adf` NOT called (issue keeps text-only description) |
| `_copy_media_with_adf_update` | Negative | Partial failure (1 of 2 fails) → partial mapping applied, warning added to response |
| `_copy_media_with_adf_update` | Edge | `adf_description` has no media nodes → returns `{}` immediately, no Jira calls made |
| `_copy_media_with_adf_update` | Edge | Source issue has no attachments → returns `{"succeeded": 0}` |
| `_resolve_attachment_media_uuid` | Happy | Location header contains valid UUID → UUID returned |
| `_resolve_attachment_media_uuid` | Negative | HTTP error on content URL → returns `None` |
| `_resolve_attachment_media_uuid` | Edge | Location header present but no UUID regex match → returns `None` |

### 5.2 Mocking Strategy

**Minimum-mock principle**: Only mock at the **boundary of the system under test** — i.e., the python-jira client and HTTP session. Do NOT mock internal helpers when testing `_copy_media_with_adf_update`; test them with their real implementations where possible.

| Test target | What to mock |
| :---------- | :----------- |
| `rebuild_adf_with_media_mapping`, `extract_media_nodes` | **Nothing** — pure functions on dicts |
| `_prepare_create_fields` (media strip path) | **Nothing** — call the real `_prepare_create_fields` with a fixture ADF; assert the returned `description` field has no media nodes |
| `_resolve_attachment_media_uuid` | `self.jira_service._session.get` (return a mock `Response` with `.headers`) |
| `_get_issue_attachments` | `self.jira_service.issue` (return mock Issue with `.fields.attachment`) |
| `_transfer_single_attachment` | `_session.get` (binary content), `jira_service.add_attachment`, `_resolve_attachment_media_uuid` (final UUID) |
| `_copy_media_with_adf_update` | `_get_issue_attachments`, `_transfer_single_attachment`, `_update_issue_description_adf` — mock at the method boundary only |

---

## 6. Implementation Strategies

### Cache Strategy
The `_copy_media_with_adf_update` caching is **deferred** for the initial implementation. Binary content is held in-memory via `io.BytesIO` for the duration of a single transfer call and is GC'd immediately after. A future iteration can add Redis caching of the `(source_attachment_id, target_issue_key) → new_uuid` mapping using `safe_cache_set` from `qm_app/services/cache_service/cache_utils.py` with a short TTL (e.g., 300 seconds) to serve retry scenarios.

### Logging Strategy
```python
logger.info(f"Identified {len(media_nodes)} media blocks in ADF for {source_issue_key}.")
logger.info(f"Resolved {len(old_uuid_to_attachment)}/{len(media_nodes)} media UUIDs to attachments.")
logger.info(f"Media copy complete for {target_issue_key}: {succeeded} succeeded, {failed} failed.")
logger.warning(f"Failed to upload media fragment '{filename}': {error}. Proceeding with broken link.")
logger.debug(f"Resolved media UUID {uuid} for attachment {attachment.id} ({attachment.filename}).")
```

### Resilience Strategy
- Each of the 3 network sub-operations (download, upload, resolve UUID) uses `retry_async_call` independently.
- `_transfer_single_attachment` catches all exceptions and returns `MediaMappingResult(status="FAILED")`. It **never raises**.
- `_copy_media_with_adf_update` catches any unexpected top-level exception and returns `{}`. It **never raises**. The 4th `asyncio.gather` slot will receive `{}` or a result dict — never propagate and crash siblings.

---




## 8. Test Skeletons

### `utils/tests/test_adf_media_ops.py`

> **No mocks needed** — pure function tests on dict structures.

```python
import copy
import pytest
from qm_app.services.jira_service.utils.adf_parser import (
    extract_media_nodes,
    rebuild_adf_with_media_mapping,
)


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def single_media_adf():
    return {
        "type": "doc",
        "content": [{
            "type": "mediaSingle",
            "content": [{"type": "media", "attrs": {"type": "file", "id": "uuid-1234"}}]
        }]
    }

@pytest.fixture
def multi_media_adf():
    return {
        "type": "doc",
        "content": [
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "uuid-aaa"}}
            ]},
            {"type": "paragraph", "content": [
                {"type": "mediaSingle", "content": [
                    {"type": "media", "attrs": {"id": "uuid-bbb"}}
                ]}
            ]},
        ]
    }

@pytest.fixture
def mixed_adf():
    """ADF with both text paragraphs and media — the typical real-world case."""
    return {
        "type": "doc",
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "See screenshot:"}]},
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "uuid-img"}}
            ]},
            {"type": "paragraph", "content": [{"type": "text", "text": "End of description."}]},
        ]
    }


# ── rebuild_adf_with_media_mapping ──────────────────────────────────────────────

class TestRebuildAdfWithMediaMapping:

    # Happy paths
    def test_media_removed_text_preserved_on_empty_mapping(self, mixed_adf):
        result = rebuild_adf_with_media_mapping(mixed_adf)
        content_types = [block['type'] for block in result['content']]
        assert 'mediaSingle' not in content_types
        assert content_types.count('paragraph') == 2

    def test_single_media_id_updated_with_mapping(self, single_media_adf):
        result = rebuild_adf_with_media_mapping(single_media_adf, {"uuid-1234": "new-uuid-5678"})
        node = result['content'][0]['content'][0]
        assert node['attrs']['id'] == "new-uuid-5678"

    def test_unmapped_ids_stripped(self, multi_media_adf):
        # 1 success, 1 failure mapping
        mapping = {"uuid-aaa": "new-aaa"}
        result = rebuild_adf_with_media_mapping(multi_media_adf, mapping)
        nodes = extract_media_nodes(result)
        ids = {n['attrs']['id'] for n in nodes}
        assert ids == {"new-aaa"}

    # Edge cases
    def test_empty_input_returns_valid_doc(self):
        result = rebuild_adf_with_media_mapping({})
        assert result['type'] == 'doc'
        assert result['content'] == []

    def test_original_adf_not_mutated(self, single_media_adf):
        original_id = single_media_adf['content'][0]['content'][0]['attrs']['id']
        rebuild_adf_with_media_mapping(single_media_adf, {"uuid-1234": "mutated!"})
        assert single_media_adf['content'][0]['content'][0]['attrs']['id'] == original_id
```

---

### `tests/test_jira_copy_media.py`

> **Mocking boundary**: `_session.get`, `jira_service.add_attachment`, `jira_service.issue`.
> All internal helpers (`extract_media_nodes`, `rebuild_adf_with_media_mapping`) run **for real** — no inner mocking.

```python
import io
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
from qm_app.services.jira_service.jira_operation_service import JiraOperationService
from qm_app.services.jira_service.models import JiraCopyResponse, CopyOperationStatus


# ── Shared Fixtures ───────────────────────────────────────────────────────────

@pytest.fixture
def service(mocker):
    """JiraOperationService with jira_service client fully mocked at boundary."""
    mocker.patch(
        "qm_app.services.jira_service.jira_operation_service.JiraOperationService.__init__",
        return_value=None,
    )
    svc = JiraOperationService.__new__(JiraOperationService)
    svc.jira_service = MagicMock()
    svc._operation_count = 0
    svc.status_service = MagicMock()
    return svc

@pytest.fixture
def empty_response():
    return JiraCopyResponse(status=CopyOperationStatus.PENDING)

@pytest.fixture
def adf_with_two_media():
    return {
        "type": "doc",
        "content": [
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "old-uuid-1"}}
            ]},
            {"type": "mediaSingle", "content": [
                {"type": "media", "attrs": {"id": "old-uuid-2"}}
            ]},
        ]
    }

def _mock_attachment(att_id, filename, content_url):
    att = MagicMock()
    att.id = att_id
    att.filename = filename
    att.content = content_url
    return att

def _mock_redirect_response(uuid):
    resp = MagicMock()
    resp.headers = {
        'Location': f'https://api.media.atlassian.com/file/{uuid}/binary?token=abc'
    }
    resp.status_code = 302
    return resp


# ── _resolve_attachment_media_uuid ───────────────────────────────────────────

class TestResolveAttachmentMediaUUID:

    @pytest.mark.asyncio
    async def test_extracts_uuid_from_redirect_location(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        service.jira_service._session.get = MagicMock(
            return_value=_mock_redirect_response("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        )
        result = await service._resolve_attachment_media_uuid(att)
        assert result == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    @pytest.mark.asyncio
    async def test_returns_none_on_http_error(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        service.jira_service._session.get = MagicMock(side_effect=ConnectionError("timeout"))
        result = await service._resolve_attachment_media_uuid(att)
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_when_location_has_no_uuid(self, service):
        att = _mock_attachment("10001", "img.png", "https://jira.example.com/content/10001")
        resp = MagicMock()
        resp.headers = {'Location': 'https://other-service.com/download?file=abc'}
        service.jira_service._session.get = MagicMock(return_value=resp)
        result = await service._resolve_attachment_media_uuid(att)
        assert result is None


# ── _copy_media_with_adf_update ───────────────────────────────────────────────

class TestCopyMediaWithAdfUpdate:

    @pytest.mark.asyncio
    async def test_happy_path_two_media_nodes_transferred(
        self, service, adf_with_two_media, empty_response, mocker
    ):
        """Both attachments resolve, upload, and ADF description is patched."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        mocker.patch.object(service, '_get_issue_attachments', return_value=[att1, att2])
        mocker.patch.object(service, '_resolve_attachment_media_uuid', side_effect=[
            "old-uuid-1", "old-uuid-2",    # source UUID resolution
            "new-uuid-1", "new-uuid-2",    # new UUID after upload
        ])
        mocker.patch.object(
            service.jira_service, 'add_attachment',
            side_effect=[_mock_attachment("20001", "img1.png", "https://jira/content/20001"),
                         _mock_attachment("20002", "img2.png", "https://jira/content/20002")]
        )
        mock_update_adf = mocker.patch.object(service, '_update_issue_description_adf', return_value=None)

        # Patch session.get for binary download
        service.jira_service._session.get = MagicMock(return_value=MagicMock(content=b"binary", raise_for_status=MagicMock()))

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result["succeeded"] == 2
        assert result["failed"] == 0
        mock_update_adf.assert_called_once()
        # Verify the ADF passed to update has the new IDs
        updated_adf = mock_update_adf.call_args[0][1]
        media_ids = {n['attrs']['id'] for n in updated_adf['content']
                     for n in n.get('content', []) if n.get('type') == 'media'}
        assert media_ids == {"new-uuid-1", "new-uuid-2"}

    @pytest.mark.asyncio
    async def test_no_media_nodes_returns_empty_dict_no_jira_calls(
        self, service, empty_response, mocker
    ):
        """ADF with no media blocks exits early without making any Jira calls."""
        adf_no_media = {"type": "doc", "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": "hello"}]}
        ]}
        mock_get_att = mocker.patch.object(service, '_get_issue_attachments')
        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_no_media, empty_response
        )
        assert result == {}
        mock_get_att.assert_not_called()

    @pytest.mark.asyncio
    async def test_all_transfers_fail_description_not_patched(
        self, service, adf_with_two_media, empty_response, mocker
    ):
        """All uploads fail → no ADF patch, warnings added to response."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        mocker.patch.object(service, '_get_issue_attachments', return_value=[att1, att2])
        mocker.patch.object(service, '_resolve_attachment_media_uuid', side_effect=[
            "old-uuid-1", "old-uuid-2",
        ])
        service.jira_service._session.get = MagicMock(side_effect=ConnectionError("network failure"))
        mock_update_adf = mocker.patch.object(service, '_update_issue_description_adf')

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result.get("succeeded", 0) == 0
        mock_update_adf.assert_not_called()
        assert empty_response.has_warnings()

    @pytest.mark.asyncio
    async def test_partial_failure_applies_partial_mapping(
        self, service, adf_with_two_media, empty_response, mocker
    ):
        """1 of 2 attachments fails → partial ADF update with only the successful mapping."""
        att1 = _mock_attachment("10001", "img1.png", "https://jira/content/10001")
        att2 = _mock_attachment("10002", "img2.png", "https://jira/content/10002")

        mocker.patch.object(service, '_get_issue_attachments', return_value=[att1, att2])

        from qm_app.services.jira_service.models.jira_data_model import MediaMappingResult
        mocker.patch.object(service, '_transfer_single_attachment', side_effect=[
            MediaMappingResult(old_media_id="old-uuid-1", new_media_id="new-uuid-1", filename="img1.png", status="SUCCESS"),
            MediaMappingResult(old_media_id="old-uuid-2", filename="img2.png", status="FAILED", error_message="upload failed"),
        ])
        mocker.patch.object(service, '_map_media_uuids_to_attachments', return_value={
            "old-uuid-1": att1, "old-uuid-2": att2
        })
        mock_update_adf = mocker.patch.object(service, '_update_issue_description_adf', return_value=None)

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result["succeeded"] == 1
        assert result["failed"] == 1
        mock_update_adf.assert_called_once()
        assert empty_response.has_warnings()

    @pytest.mark.asyncio
    async def test_source_issue_has_no_attachments_returns_empty(
        self, service, adf_with_two_media, empty_response, mocker
    ):
        """Source issue has zero attachments → nothing to map or transfer."""
        mocker.patch.object(service, '_get_issue_attachments', return_value=[])
        mock_update_adf = mocker.patch.object(service, '_update_issue_description_adf')

        result = await service._copy_media_with_adf_update(
            "SRC-1", "TGT-1", adf_with_two_media, empty_response
        )

        assert result.get("succeeded", 0) == 0
        mock_update_adf.assert_not_called()
```

---

## 9. Revision History

### Revision 4 *(Smart-strip unmapped Media IDs)*
- **Resolved Partial Failure Bug**: Unified the stripping and mapping logic into `rebuild_adf_with_media_mapping`. Now handles removing unmapped IDs so Jira won't reject partial updates with an HTTP 400.
- **Added missing Media nodes**: Handled `mediaInline` and `mediaGroup` as valid extraction & stripping targets.

### Revision 3 *(Option A: Safe-create + 2-pass patch)*
- **Root cause fix**: `_prepare_create_fields` calls `rebuild_adf_with_media_mapping()` before setting `returned_fields["description"]`.
- ... (historical notes)

### Revision 2
- `MediaMappingResult` converted from Pydantic to `@dataclass` (matches codebase pattern)
- `_resolve_attachment_media_uuid` logic fully specified (HTTP redirect → regex UUID extraction)
- 5 private helpers fully specced and stubbed
- 4th parallel task integration code fully shown
- `copy_media` stage added to `status_service` tracking
- Test skeletons cover happy, negative, and edge paths with minimum-mock strategy
- `_apply_media_id_mapping` added as private helper to keep `map_adf_media_ids` pure

### Revision 1
- Initial plan: ADF media extraction, attachment copy pipeline, UUID remapping strategy
