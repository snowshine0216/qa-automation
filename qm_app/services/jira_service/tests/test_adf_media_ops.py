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


# ── extract_media_nodes ───────────────────────────────────────────────────────

class TestExtractMediaNodes:

    # Happy paths
    def test_single_media_node_returned(self, single_media_adf):
        nodes = extract_media_nodes(single_media_adf)
        assert len(nodes) == 1
        assert nodes[0]['attrs']['id'] == "uuid-1234"

    def test_multiple_media_nodes_at_different_depths(self, multi_media_adf):
        nodes = extract_media_nodes(multi_media_adf)
        ids = {n['attrs']['id'] for n in nodes}
        assert ids == {"uuid-aaa", "uuid-bbb"}

    def test_media_inline_returned(self):
        adf = {
            "type": "doc",
            "content": [{
                "type": "paragraph",
                "content": [{"type": "mediaInline", "attrs": {"id": "uuid-inline"}}]
            }]
        }
        nodes = extract_media_nodes(adf)
        assert len(nodes) == 1
        assert nodes[0]['attrs']['id'] == "uuid-inline"

    # Edge cases
    def test_empty_content_returns_empty_list(self):
        adf = {"type": "doc", "content": []}
        assert extract_media_nodes(adf) == []

    def test_mediaSingle_without_media_child_returns_empty(self):
        adf = {"type": "doc", "content": [{"type": "mediaSingle", "content": []}]}
        assert extract_media_nodes(adf) == []

    def test_none_input_returns_empty_list(self):
        assert extract_media_nodes(None) == []

    def test_non_dict_input_returns_empty_list(self):
        assert extract_media_nodes("not a dict") == []
        assert extract_media_nodes([]) == []
