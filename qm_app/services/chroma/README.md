# Chroma Service

Vector database integration for RAG (Retrieval-Augmented Generation) and embeddings.

## Overview

Provides:
- Vector database operations
- Embedding storage and retrieval
- Similarity search
- Document management

## Quick Start

```python
from qm_app.services.chroma import ChromaService

chroma = ChromaService()

# Store embeddings
await chroma.add_documents(
    documents=['Document 1', 'Document 2'],
    collection='test_docs'
)

# Search
results = await chroma.search(
    query='test query',
    collection='test_docs',
    limit=5
)
```

## Running Tests

```bash
pytest qm_app/services/chroma/tests/ -v
```

## Common Operations

```python
chroma = ChromaService()

# Add with metadata
await chroma.add_documents(
    documents=['text1', 'text2'],
    metadatas=[
        {'source': 'file1.txt'},
        {'source': 'file2.txt'}
    ],
    collection='docs'
)

# Search with filters
results = await chroma.search(
    query='topic',
    where={'source': 'file1.txt'},
    limit=10
)

# Delete documents
await chroma.delete_documents(ids=['doc1', 'doc2'])
```

## Support

For issues, check test files or open an issue.
