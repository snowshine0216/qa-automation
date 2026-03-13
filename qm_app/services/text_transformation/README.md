# Text Transformation Service

Text chunking, splitting, and transformation for LLM processing with statistics tracking.

## Overview

Provides:
- Document chunking with multiple strategies
- Token counting and management
- Text aggregation and batching
- Output generation (Excel/CSV)
- Performance statistics

## Quick Start

```python
from qm_app.services.text_transformation.main import TextTransformationService

service = TextTransformationService()

# Process documents
result = await service.process_documents(
    input_files=['doc1.txt', 'doc2.txt'],
    chunking_strategy='sentence',
    chunk_size=2000
)

# Get statistics
stats = result['statistics']
print(f"Total chunks: {stats['total_chunks']}")
print(f"Total tokens: {stats['total_tokens']}")
```

## Core Components

### Chunk Manager
**File**: `chunk_manager.py`

```python
from qm_app.services.text_transformation.chunk_manager import ChunkManager

chunker = ChunkManager()

# Split text into chunks
chunks = await chunker.chunk_text(
    text='large document...',
    strategy='token',
    max_tokens=2000
)

for chunk in chunks:
    print(f"Chunk tokens: {chunk['token_count']}")
```

### Output Generator
**File**: `output_generator.py`

```python
from qm_app.services.text_transformation.output_generator import OutputGenerator

generator = OutputGenerator()

# Generate Excel output
await generator.generate_excel(
    chunks=chunks,
    output_path='output.xlsx',
    include_stats=True
)

# Generate CSV output
await generator.generate_csv(chunks, 'output.csv')
```

### Document Aggregation
**File**: `utils/document_aggregation.py`

```python
from qm_app.services.text_transformation.utils.document_aggregation import aggregate_documents

# Aggregate multiple documents
aggregated = await aggregate_documents(
    documents=[doc1, doc2, doc3],
    max_size=5000
)
```

## Splitting Strategies

```python
# Sentence-based splitting
chunks = await chunker.chunk_text(text, strategy='sentence')

# Token-based splitting (respects token limits)
chunks = await chunker.chunk_text(text, strategy='token', max_tokens=2000)

# Markdown-based (preserves structure)
chunks = await chunker.chunk_text(text, strategy='markdown')
```

## Running Tests

```bash
pytest qm_app/services/text_transformation/tests/ -v
```

## Configuration

```yaml
# config/text_transformation.yaml
english_cook_book:
  chunking:
    max_chunk_tokens: 2000
    chunk_overlap_tokens: 0
    min_chunk_tokens: 500
  llm:
    cache_enabled: true
    cache_ttl_seconds: 86400
  output:
    default_format: excel
    include_stats_sheet: true
```

## Common Operations

```python
service = TextTransformationService()

# Process single file
result = await service.process_file('input.txt')

# Process directory
result = await service.process_directory('docs/')

# Get statistics
stats = await service.get_statistics(chunks)
print(f"Average chunk size: {stats['avg_chunk_size']}")
```

## Support

For issues, check test files or open an issue.
