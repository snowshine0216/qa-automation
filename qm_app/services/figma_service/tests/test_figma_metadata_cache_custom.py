
import pytest
import json
from datetime import datetime
from unittest.mock import MagicMock
from qm_app.services.figma_service.figma_metadata_cache import FigmaMetadataCache


@pytest.fixture
def mock_cache_config():
    config = MagicMock()
    config.enabled = True
    config.cache_key_prefix = "figma_meta"
    config.ttl_seconds = 3600
    config.version_aware = True
    return config


def test_deserialize_sets_from_cache_private_attr(mock_cache_config):
    """
    Verify that _deserialize sets the private attribute _from_cache to True.
    """
    cache = FigmaMetadataCache(mock_cache_config)

    # Sample cached data JSON
    cached_data = {
        "file_key": "test_file_key",
        "file_name": "Test File",
        "last_modified": datetime.now().isoformat(),
        "version": "1.0",
        "thumbnail_url": "http://example.com/thumb.png",
        "total_nodes": 10,
        "renderable_nodes": 5,
        "renderable_node_ids": ["1:1", "1:2"],
        "lazy_images_enabled": True,
        "nodes": [
            {
                "id": "1:1",
                "name": "Frame 1",
                "type": "FRAME",
                "visible": True,
                "children": []
            }
        ]
    }
    json_str = json.dumps(cached_data)

    # Deserialize
    result = cache._deserialize(json_str)

    assert result is not None
    # Verify the specific fix: _from_cache should be True
    assert result._from_cache is True
    # Initializing via constructor directly (without the fix) would result in False
    # (or AttributeError if not defined, but here checking True confirms it was set)

    # Also verify other fields are correct
    assert result.file_key == "test_file_key"
    assert len(result.nodes) == 1
