"""Weaviate Storage Service Module."""

from qm_app.services.storage.weaviate.weaviate_service import (
    WeaviateService,
    get_weaviate_service
)

__all__ = [
    "WeaviateService",
    "get_weaviate_service",
]
