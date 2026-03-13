# Fancy English Words Cookbook Service - Implementation Plan

**Author:** AI Assistant
**Date:** 2026-01-01 (Updated: 2026-01-01)
**Status:** Draft - Pending Review (v5 - Jinja2PromptTemplateService Integration)
**Location:** `qm_app/text_transformation/`

---

## 1. Overview

### 1.1 Purpose
Create a service that transforms a large English text file (e.g., `kw.txt`) into a structured **"Fancy English Words Cookbook"** in Excel/CSV format. The cookbook will help users learn advanced English vocabulary by extracting, categorizing, and explaining fancy/sophisticated English words and phrases from the source text.

### 1.2 Target Audience
- Software engineers leveling up their professional English
- PMs and tech leads communicating with global teams
- Anyone transitioning from "Junior English" to "Senior English" in tech contexts

### 1.3 Source Text Analysis
Based on the sample input (`kw.txt`, ~722 lines, ~58KB):
- Content type: English vocabulary learning notes with Chinese translations
- Contains: Advanced vocabulary, idioms, phrases, and contextual usage examples
- Structure: Mixed format with definitions, example sentences, and source URLs
- Topics: AI/ML, software engineering, context engineering, professional communication

---

## 2. Vocabulary Category Modules (Dynamic & Extensible)

> **Note:** Categories are **not fixed** and can be extended by the LLM based on content discovery.

### Module 1: AI Core Concepts & Neural Networks
**Description:** Foundational terms describing how Large Language Models (LLMs) function.

| Example Terms | Context |
|---------------|---------|
| `tokenization` | Converting raw texts into a series of tokens |
| `inference` | Generate new data from the model |
| `context window` | Working memory for in-context learning |
| `pre-training` | Knowledge acquisition from internet data |
| `post-train (SFT)` | Supervised fine-tuning datasets |
| `stochastic` | Probabilistic nature of model outputs |
| `embeddings` | Vector representations of text |

---

### Module 2: Development Workflows & Tasks
**Description:** Common actions and technical requirements in a software engineering repository.

**Sub-categories:**
- **Code Maintenance:** refactoring, migrations, dead code removal
- **Implementation & Optimization:** scaffolding, performance tuning, caching
- **Testing & Quality:** unit tests, edge cases, property-based testing
- **Documentation:** runbooks, troubleshooting guides, end-of-session docs

| Example Terms | Context |
|---------------|---------|
| `stub out` | Create a skeleton implementation with TODOs |
| `scaffold` | Generate boilerplate structure |
| `graft patches` | Transplant fixes from one branch to another |
| `bisect` | Binary search through commits for bug origin |
| `retrofit` | Add new capabilities to existing systems |

---

### Module 3: Context Engineering & Agentic Workflows
**Description:** Advanced strategies for working with AI Coding Agents.

| Example Terms | Context |
|---------------|---------|
| `context poisoning` | Errors that compound over time in agent context |
| `context quarantine` | Isolating irrelevant content from agent memory |
| `context pruning` | Removing cruft from accumulated context |
| `grounding context` | Foundational information for agent orientation |
| `spin up` | Launch new processes or isolated threads |
| `shard` | Split information across multiple prompts |
| `fire off` | Dispatch tools or API calls |

---

### Module 4: Professional Idioms & Expressive Verbs
**Description:** Phrases used by senior engineers and PMs to describe project momentum, decisions, and team dynamics.

| Example Terms | Context |
|---------------|---------|
| `buy back your time` | Reclaim productivity through automation |
| `earn its keep` | Justify the value of something in context |
| `double down` | Increase commitment to a strategy |
| `cut the losses` | Abandon unproductive approaches |
| `get off track` | Deviate from planned direction |
| `circle back` | Return to a topic later |
| `take flak` | Receive criticism or backlash |
| `nail it` | Execute perfectly |

---

### Module 5: Nuanced Vocabulary Comparisons
**Description:** Subtle differences that set "Senior" English apart from "Junior" English. Understanding when to use which word.

| Junior Word | Senior Alternative | Nuance |
|-------------|-------------------|--------|
| `use` | `leverage` / `wield` | Implies strategic, powerful application |
| `make` | `architect` / `craft` | Implies deliberate design |
| `change` | `transform` / `revamp` | Implies significant improvement |
| `start` | `spin up` / `kickstart` | Implies technical or momentum context |
| `list` | `enumerate` / `surface` | Implies structured, comprehensive coverage |
| `fix` | `address` / `tackle` | Implies strategic problem-solving |
| `big` | `substantial` / `non-trivial` | Implies professional understatement |
| `hard` | `gnarly` / `convoluted` | Implies technical complexity |

---

### Module 6: Technical "Gotchas" & Descriptors
**Description:** Warning terms, edge cases, and descriptive vocabulary for technical communication.

| Example Terms | Context |
|---------------|---------|
| `gotchas` | Hidden pitfalls that catch developers off guard |
| `cruft` | Accumulated legacy code/debris |
| `slop` | Low-quality AI-generated or rushed code |
| `blast radius` | Impact scope when something goes wrong |
| `trip up` | Cause unexpected failures |
| `kneecap` | Severely limit or undermine |
| `deceptively simple` | Appears easy but hides complexity |
| `battle-tested` | Proven through real-world usage |

---

### Module Extension: LLM-Discovered Categories
The LLM may discover additional categories during processing, such as:
- **Business & Strategy Terms** (e.g., `bullish`, `commoditized`, `upfront`)
- **Communication Patterns** (e.g., `caveat`, `digress`, `call out`)
- **Metaphorical Language** (e.g., `swiss cheese`, `see-saw`, `junk drawer`)

---

## 3. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Fancy English Cookbook Service                    │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────┐    ┌──────────────────┐    ┌───────────────┐  │
│  │SimpleDirectoryReader──▶│  Chunk Manager   │───▶│  LLM Refactor │  │
│  │   (LlamaIndex)   │    │  (Semantic Split) │   │   (Extract &   │  │
│  │                  │    │                   │   │    Enrich)     │  │
│  └──────────────────┘    └──────────────────┘    └───────────────┘  │
│           │                      │                       │          │
│           ▼                      ▼                       ▼          │
│  ┌──────────────────┐    ┌──────────────────┐    ┌───────────────┐  │
│  │   LlamaIndex     │    │    tiktoken      │    │  LLMService   │  │
│  │   Document       │    │   Token Counter  │    │   (Azure)     │  │
│  └──────────────────┘    └──────────────────┘    └───────────────┘  │
│                                                          │          │
│                                                          ▼          │
│                                                  ┌───────────────┐  │
│                                                  │    Output     │  │
│                                                  │  Generator    │  │
│                                                  │ (Excel/CSV)   │  │
│                                                  └───────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 3. Core Components

### 3.1 Chunk Manager Module
**File:** `chunk_manager.py`

**Responsibilities:**
- Use **LlamaIndex** `SimpleDirectoryReader` for direct file loading
- Use parameterized **split strategies** (functional style) for flexible chunking
- Leverage tokenizer from `LLMService` for accurate token counting
- Define context window limits (configurable via `ConfigurationService`, default: 80,000 tokens safe limit with buffer)
- Split text into semantic chunks when exceeding context limit
- Support multiple chunking strategies: sentence-aware, token-based, markdown-based

**Note:** File loading is handled directly by LlamaIndex's `SimpleDirectoryReader` - no separate Input Handler module is needed. SimpleDirectoryReader handles:
- UTF-8 encoding
- File reading and validation
- Binary file detection
- Special character support

**Split Strategies (from `utils/split_strategies.py`):**
1. **Sentence Strategy:** `SentenceSplitter` for intelligent sentence-aware chunking
2. **Token Strategy:** `TokenTextSplitter` for uniform token-sized chunks
3. **Markdown Strategy:** `MarkdownNodeParser` for header-aware markdown splitting

**Parameterized Strategy Architecture:**
- Split strategy is a **function parameter** (not a class member)
- Type: `SplitStrategy = Callable[[List[Document], int, int], List[BaseNode]]`
- Strategies can be selected by name via `get_strategy_by_name()` helper
- Custom strategies can be injected for flexibility

> **Note:** We use LlamaIndex **only for chunking** (text splitting), NOT for embedding or retrieval. This keeps the implementation lightweight and focused.

**Key Functions (Detailed Implementations):**
```python
from typing import List, Optional
from llama_index.core import SimpleDirectoryReader, Document
from llama_index.core.schema import BaseNode
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.text_transformation.models.chunk_stats import ChunkStats
from qm_app.services.text_transformation.utils.split_strategies import (
    SplitStrategy,
    get_strategy_by_name,
)


class ChunkManager:
    """
    Manages text chunking using LlamaIndex with parameterized split strategies.

    Supports multiple splitting strategies (sentence, token, markdown) and
    integrates with ConfigurationService for centralized settings management.
    """

    def __init__(
        self,
        max_chunk_tokens: Optional[int] = None,
        chunk_overlap_tokens: Optional[int] = None,
        split_strategy: Optional[SplitStrategy] = None,
        config_service: Optional[ConfigurationService] = None
    ):
        """
        Initialize ChunkManager with LlamaIndex and ConfigurationService.

        Args:
            max_chunk_tokens: Override config value for maximum tokens per chunk
            chunk_overlap_tokens: Override config value for overlap tokens between chunks
            split_strategy: Custom split strategy function
                          Type: Callable[[List[Document], int, int], List[BaseNode]]
                          If not provided, uses default strategy from config
            config_service: ConfigurationService instance for loading settings
                          If not provided, creates new instance

        Example:
            # Using default config
            manager = ChunkManager()

            # With custom parameters
            manager = ChunkManager(max_chunk_tokens=50000, chunk_overlap_tokens=200)

            # With custom strategy
            from qm_app.services.text_transformation.utils.split_strategies import token_split_strategy
            manager = ChunkManager(split_strategy=token_split_strategy)
        """
        # Load configuration
        self.config_service = config_service or ConfigurationService()

        # Load values from config with optional overrides
        self.max_chunk_tokens = max_chunk_tokens or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.max_chunk_tokens',
            default=80000
        )

        self.chunk_overlap_tokens = chunk_overlap_tokens or self.config_service.get_value(
            'text_transformation',
            'english_cook_book.chunking.chunk_overlap_tokens',
            default=0
        )

        # Initialize LLMService for token counting
        cache_enabled = self.config_service.get_value(
            'text_transformation',
            'english_cook_book.llm.cache_enabled',
            default=True
        )
        self.llm_service = LLMService(cache_enabled=cache_enabled)

        # Determine split strategy
        if split_strategy:
            self.split_strategy = split_strategy
        else:
            strategy_name = self.config_service.get_value(
                'text_transformation',
                'english_cook_book.chunking.default_strategy',
                default='sentence'
            )
            # Use the utility function from split_strategies module
            self.split_strategy = get_strategy_by_name(strategy_name)

    def load_and_split_file(self, file_path: str) -> List[BaseNode]:
        """
        Load a text file using LlamaIndex SimpleDirectoryReader and split into nodes.

        Args:
            file_path: Path to the text file to load

        Returns:
            List of BaseNode objects (chunks). Each node contains:
                - text: The chunk text content
                - metadata: Node metadata (file info, chunk index, etc.)

        Raises:
            FileNotFoundError: If file does not exist
            ValueError: If file cannot be read or split

        Example:
            >>> manager = ChunkManager()
            >>> nodes = manager.load_and_split_file("data/large_text.txt")
            >>> print(f"Created {len(nodes)} chunks")
            >>> print(f"First chunk: {nodes[0].text[:100]}...")
        """
        # Load file using LlamaIndex SimpleDirectoryReader
        reader = SimpleDirectoryReader(input_files=[file_path])
        documents = reader.load_data()

        # Split documents into nodes using parameterized strategy
        nodes = self.split_strategy(
            documents,
            self.max_chunk_tokens,
            self.chunk_overlap_tokens
        )

        return nodes

    def should_chunk(self, file_path: str) -> bool:
        """
        Determine if file needs to be chunked based on token count.

        A file "needs chunking" if its total token count exceeds max_chunk_tokens.

        Args:
            file_path: Path to the text file

        Returns:
            True if file exceeds max_chunk_tokens and chunking is recommended
            False if file fits within context window

        Example:
            >>> manager = ChunkManager(max_chunk_tokens=10000)
            >>> if manager.should_chunk("data/text.txt"):
            ...     nodes = manager.load_and_split_file("data/text.txt")
            ... else:
            ...     # Process file as-is
        """
        # Load file
        reader = SimpleDirectoryReader(input_files=[file_path])
        documents = reader.load_data()

        # Count tokens in all documents
        total_text = " ".join([doc.text for doc in documents])
        token_count = self.llm_service.count_tokens(total_text)

        return token_count > self.max_chunk_tokens

    def get_chunk_count(self, file_path: str) -> int:
        """
        Calculate how many chunks the file will be split into.

        Useful for pre-processing estimation and progress tracking.

        Args:
            file_path: Path to the text file

        Returns:
            Number of chunks that would be created by load_and_split_file

        Example:
            >>> manager = ChunkManager()
            >>> count = manager.get_chunk_count("data/large_file.txt")
            >>> print(f"Will process {count} chunks")
        """
        nodes = self.load_and_split_file(file_path)
        return len(nodes)

    def get_chunk_stats(self, file_path: str) -> ChunkStats:
        """
        Get detailed statistics about chunking for the input file.

        Provides comprehensive insights into chunk distribution, token usage,
        and content preview for monitoring and debugging.

        Args:
            file_path: Path to the text file

        Returns:
            ChunkStats dataclass instance with:
                - total_tokens: Total tokens across all chunks
                - chunk_count: Number of chunks created
                - avg_tokens_per_chunk: Average tokens per chunk
                - max_tokens_per_chunk: Largest chunk size
                - min_tokens_per_chunk: Smallest chunk size
                - chunks_preview: Preview text from first 3 chunks (first 100 chars each)

        Example:
            >>> manager = ChunkManager()
            >>> stats = manager.get_chunk_stats("data/text.txt")
            >>> print(f"Total chunks: {stats.chunk_count}")
            >>> print(f"Average tokens: {stats.avg_tokens_per_chunk}")
            >>> print(f"Max chunk size: {stats.max_tokens_per_chunk}")
        """
        nodes = self.load_and_split_file(file_path)

        # Calculate token counts for each chunk
        chunk_tokens = [self.llm_service.count_tokens(node.text) for node in nodes]
        total_tokens = sum(chunk_tokens)

        return ChunkStats(
            total_tokens=total_tokens,
            chunk_count=len(nodes),
            avg_tokens_per_chunk=total_tokens // len(nodes) if nodes else 0,
            max_tokens_per_chunk=max(chunk_tokens) if chunk_tokens else 0,
            min_tokens_per_chunk=min(chunk_tokens) if chunk_tokens else 0,
            chunks_preview=[node.text[:100] + "..." for node in nodes[:3]]
        )
```

**Imports Required:**
```python
from typing import List, Optional
from llama_index.core import SimpleDirectoryReader, Document
from llama_index.core.schema import BaseNode
from qm_app.services.configuration_service.configuration_service import ConfigurationService
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.text_transformation.models.chunk_stats import ChunkStats
from qm_app.services.text_transformation.utils.split_strategies import (
    SplitStrategy,
    get_strategy_by_name,
)
```

**Configuration (via `config/text_transformation.yaml`):**
```yaml
english_cook_book:
  chunking:
    max_chunk_tokens: 80000        # Safe context limit per chunk
    chunk_overlap_tokens: 0        # Overlap tokens between chunks (0 for no overlap)
    min_chunk_tokens: 1000         # Minimum chunk size (merge if smaller)
    default_strategy: "sentence"   # Options: "sentence", "token", "markdown"

  llm:
    cache_enabled: true
    cache_ttl_seconds: 86400       # 24 hours
    cache_key_prefix: "cookbook"

  processing:
    max_concurrent_chunks: 3       # Parallel chunk processing limit

  output:
    default_format: "excel"        # Options: "excel", "csv"
    output_directory: "qm_app/services/text_transformation/output/"
    include_stats_sheet: true      # Add statistics sheet in Excel output

  tokenizer:
    encoding: "cl100k_base"        # tiktoken encoding for GPT-4/Claude
    safety_margin: 1.2             # Multiply token count by this for safety
```

**Related Files:**
- `utils/split_strategies.py`: Parameterized split strategy functions
- `models/chunk_stats.py`: ChunkStats dataclass for type-safe statistics
---

### 3.2 LLMService Tokenizer Enhancement
**File:** `qm_app/services/llm/llm_service.py` (Enhancement)

**Purpose:** Centralize tokenizer management within `LLMService` to provide consistent token counting across the application.

**Enhancement to LLMService `__init__`:**
```python
import tiktoken

class LLMService:
    def __init__(self, cache_enabled: bool = True):
        # ... existing initialization ...
        
        # Add tokenizer for token counting (cl100k_base for GPT-4/Claude compatibility)
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
```

**New Stub Methods to Add to LLMService:**
```python
from typing import List, Dict, Any, Optional


def num_tokens_from_messages(self, messages: List[Dict[str, Any]]) -> int:
    """
    Calculate the number of tokens in a list of chat messages.
    
    Follows OpenAI's token counting formula for chat completions.
    Token overhead: ~4 tokens per message for role/formatting.
    
    Args:
        messages: List of message dicts with 'role' and 'content' keys
                  e.g., [{"role": "user", "content": "Hello"}]
    
    Returns:
        Total token count for all messages including overhead
    
    Example:
        >>> llm_service = LLMService()
        >>> messages = [
        ...     {"role": "system", "content": "You are a helpful assistant."},
        ...     {"role": "user", "content": "What is Python?"}
        ... ]
        >>> llm_service.num_tokens_from_messages(messages)
        15  # approximate
    """
    # STUB IMPLEMENTATION
    raise NotImplementedError(
        "num_tokens_from_messages: TODO - implement token counting for chat messages. "
        "Use self.tokenizer.encode() for each message content, add ~4 tokens overhead per message."
    )


def num_tokens_from_docs(self, docs: List[str]) -> int:
    """
    Calculate the total number of tokens in a list of document strings.
    
    Useful for estimating context window usage before sending to LLM.
    
    Args:
        docs: List of document/text strings to count tokens for
    
    Returns:
        Total token count across all documents
    
    Example:
        >>> llm_service = LLMService()
        >>> docs = ["First document content.", "Second document content."]
        >>> llm_service.num_tokens_from_docs(docs)
        8  # approximate
    """
    # STUB IMPLEMENTATION
    raise NotImplementedError(
        "num_tokens_from_docs: TODO - implement token counting for documents. "
        "Use self.tokenizer.encode() for each doc and sum the lengths."
    )


def count_tokens(self, text: str) -> int:
    """
    Count the number of tokens in a single text string.
    
    Args:
        text: Text string to count tokens for
    
    Returns:
        Number of tokens in the text
    
    Example:
        >>> llm_service = LLMService()
        >>> llm_service.count_tokens("Hello, world!")
        4
    """
    # STUB IMPLEMENTATION
    raise NotImplementedError(
        "count_tokens: TODO - implement using len(self.tokenizer.encode(text))"
    )
```

---

### 3.3 Prompt Template Configuration
**File:** `qm_app/services/prompt_templates/prompt_template_files/vocabulary_extraction.yaml`

**Purpose:** Store the vocabulary extraction prompt using the `Jinja2PromptTemplateService` infrastructure for dynamic template rendering.

**Integration with Jinja2PromptTemplateService:**
```python
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

# Load and render the vocabulary extraction prompt with Jinja2
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='vocabulary_extraction.yaml',
    template_name='vocabulary-extraction',
    context={
        'text_chunk': text_chunk
    }
)

# Or use the convenience function
from qm_app.services.prompt_templates.jinja2_template_service import load_jinja2_template

prompt = load_jinja2_template(
    prompt_file='vocabulary_extraction.yaml',
    template_name='vocabulary-extraction',
    context={
        'text_chunk': text_chunk
    }
)
```

**Jinja2 Template YAML File (to be created):**
**Location:** `qm_app/services/prompt_templates/prompt_template_files/vocabulary_extraction.yaml`

```yaml
prompt-templates:
  description: Fancy English word extraction prompt for Lexicographer and Phonetician Cookbook Service
  version: 1.0

content:
  - name: vocabulary-extraction
    description: Extract fancy or sophisticated English words and format them into a structured Cookbook
    version: 1.0
    required_variables:
      - text_chunk
    optional_variables: []
    template: |
      You are an expert Lexicographer and Phonetician. Your task is to extract "fancy" or sophisticated English words from the provided text and format them into a structured "Cookbook."

      You must output a valid JSON object containing a list of entries.

      **Step-by-Step Instructions:**
      1. **Analyze:** Read the provided text chunk. Identify sophisticated, academic, or descriptive words.
      2. **Context Preservation:** Capture the exact sentence where the word was used.
      3. **Enrichment (Crucial):**
         - **IPA:** Provide the International Phonetic Alphabet pronunciation.
         - **Use Case Generation:** If the original text provides a clear usage example, use it. **IF THE TEXT HAS LITTLE CONTENT** or the context is weak, you must generate a new, sophisticated sentence using the word that fits the tone of the original text.
      4. **Format:** Output strictly in a single line compacted JSON format.

      **Few-Shot Examples:**

      <example>
      Input: "Ephemeral : Lasting for a very short time."
      Target Word: Ephemeral
      Output:
      [{"word": "Ephemeral","ipa": "/əˈfem.ər.əl/","definition": "Lasting for a very short time.","definition_zh": "短暂存在的；短暂的","original_context": "The politician's speech was full of ephemeral promises...","generated_use_case": "The beauty of the cherry blossom is ephemeral, lasting only a week.","status": "enriched"}]
      </example>

      Here is the text to process:
      {{ text_chunk }}
```

> **Note:** The prompt is stored in `qm_app/services/prompt_templates/prompt_template_files/` following the existing project convention. The template uses Jinja2 syntax (e.g., `{{ text_chunk }}`) for dynamic variable substitution.

---

### 3.4 Output Generator Module
**File:** `output_generator.py`

**Responsibilities:**
- Aggregate results from all chunks
- Deduplicate entries (same word appearing in multiple chunks)
- Generate Excel/CSV output with proper formatting

**Output Schema (Cookbook Columns):**
Based on the JSON output from the prompt template (section 3.3), each vocabulary entry contains:

| Column | Description | Example | Source |
|--------|-------------|---------|--------|
| `word` | The vocabulary entry (word or phrase) | `Ephemeral` | From LLM JSON output |
| `ipa` | International Phonetic Alphabet pronunciation | `/əˈfem.ər.əl/` | From LLM JSON output |
| `definition` | English definition | `Lasting for a very short time.` | From LLM JSON output |
| `definition_zh` | Chinese translation | `短暂存在的；短暂的` | From LLM JSON output |
| `original_context` | The exact sentence where the word was found in the source text | `The politician's speech was full of ephemeral promises...` | From LLM JSON output |
| `generated_use_case` | Generated or extracted usage example sentence | `The beauty of the cherry blossom is ephemeral, lasting only a week.` | From LLM JSON output |
| `status` | Processing status indicator | `enriched` | From LLM JSON output |

**Note:** The output JSON is a list of entries, where each entry is a dictionary with the above fields. The OutputGenerator will:
1. Parse the JSON list from LLM responses
2. Optionally enrich entries with metadata (e.g., `chunk_index`, `source_file`)
3. Export to Excel/CSV with these columns

**Key Functions (Stub Implementations):**
```python
from typing import List, Dict, Any, Optional
from qm_app.services.llm.llm_service import LLMService


class OutputGenerator:
    """Generates structured output (Excel/CSV) from vocabulary entries."""
    
    def __init__(self):
        """Initialize OutputGenerator with LLMService for token counting."""
        self.llm_service = LLMService(cache_enabled=False)
    
    def aggregate_results(self, chunks_results: List[List[dict]]) -> List[dict]:
        """
        Aggregate vocabulary entries from multiple chunks into a single list.
        
        Args:
            chunks_results: List of vocabulary entry lists, one per chunk
        
        Returns:
            Flattened list of all vocabulary entries
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "aggregate_results: TODO - implement flattening of nested lists"
        )
    
    def calculate_aggregate_tokens(self, chunks_results: List[List[dict]]) -> Dict[str, Any]:
        """
        Calculate token statistics for aggregated documents/chunks.
        
        Provides detailed token counts to understand context window usage.
        
        Args:
            chunks_results: List of vocabulary entry lists from chunks
        
        Returns:
            dict with keys:
                - total_chunks: Number of chunks processed
                - total_entries: Total vocabulary entries
                - total_tokens: Total tokens across all entries (serialized)
                - avg_tokens_per_chunk: Average tokens per chunk
                - chunk_token_counts: List of token counts per chunk
        
        Example:
            >>> generator = OutputGenerator()
            >>> stats = generator.calculate_aggregate_tokens(chunks_results)
            >>> print(f"Total tokens: {stats['total_tokens']}")
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "calculate_aggregate_tokens: TODO - implement token counting for aggregated results. "
            "Use self.llm_service.num_tokens_from_docs() or count_tokens() for each entry."
        )
    
    def deduplicate_entries(self, entries: List[dict]) -> List[dict]:
        """
        Remove duplicate vocabulary entries based on word field.
        
        When duplicates are found, merge information:
        - Keep the entry with the richest definition
        - Combine original_context and generated_use_case from both entries
        - Preserve IPA if available (prefer first occurrence)
        - Merge definition_zh if different translations exist
        
        Args:
            entries: List of vocabulary entry dictionaries with fields:
                    - word: str
                    - ipa: str
                    - definition: str
                    - definition_zh: str
                    - original_context: str
                    - generated_use_case: str
                    - status: str
        
        Returns:
            Deduplicated list of vocabulary entries (merged where duplicates found)
        
        Example:
            >>> entries = [
            ...     {"word": "ephemeral", "definition": "Short-lived", ...},
            ...     {"word": "ephemeral", "definition": "Lasting briefly", ...}
            ... ]
            >>> deduplicated = generator.deduplicate_entries(entries)
            >>> len(deduplicated)  # Should be 1
            1
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "deduplicate_entries: TODO - implement deduplication with smart merging. "
            "Group by 'word' field (case-insensitive), merge definitions and contexts."
        )
    
    def export_to_excel(
        self,
        entries: List[dict],
        output_path: str,
        include_stats: bool = True
    ) -> str:
        """
        Export vocabulary entries to Excel file with formatting.
        
        Each entry should have the following fields (from prompt template JSON):
        - word: str
        - ipa: str
        - definition: str
        - definition_zh: str
        - original_context: str
        - generated_use_case: str
        - status: str
        
        Args:
            entries: List of vocabulary entry dictionaries matching the prompt template output schema
            output_path: Path for the output Excel file
            include_stats: Whether to add a stats sheet with token counts and processing statistics
        
        Returns:
            Path to the generated Excel file
        
        Example:
            >>> entries = [
            ...     {
            ...         "word": "ephemeral",
            ...         "ipa": "/əˈfem.ər.əl/",
            ...         "definition": "Lasting for a very short time.",
            ...         "definition_zh": "短暂的",
            ...         "original_context": "The politician's speech...",
            ...         "generated_use_case": "The beauty is ephemeral...",
            ...         "status": "enriched"
            ...     }
            ... ]
            >>> path = generator.export_to_excel(entries, "output.xlsx")
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "export_to_excel: TODO - implement Excel export using openpyxl. "
            "Create columns: word, ipa, definition, definition_zh, original_context, "
            "generated_use_case, status. Add formatting (headers, column widths, etc.)."
        )
    
    def export_to_csv(
        self,
        entries: List[dict],
        output_path: str
    ) -> str:
        """
        Export vocabulary entries to CSV file.
        
        Each entry should have the following fields (from prompt template JSON):
        - word: str
        - ipa: str
        - definition: str
        - definition_zh: str
        - original_context: str
        - generated_use_case: str
        - status: str
        
        Args:
            entries: List of vocabulary entry dictionaries matching the prompt template output schema
            output_path: Path for the output CSV file
        
        Returns:
            Path to the generated CSV file
        
        Example:
            >>> entries = [
            ...     {
            ...         "word": "ephemeral",
            ...         "ipa": "/əˈfem.ər.əl/",
            ...         "definition": "Lasting for a very short time.",
            ...         "definition_zh": "短暂的",
            ...         "original_context": "The politician's speech...",
            ...         "generated_use_case": "The beauty is ephemeral...",
            ...         "status": "enriched"
            ...     }
            ... ]
            >>> path = generator.export_to_csv(entries, "output.csv")
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "export_to_csv: TODO - implement CSV export using pandas. "
            "Create DataFrame with columns: word, ipa, definition, definition_zh, "
            "original_context, generated_use_case, status. Handle UTF-8 encoding for Chinese characters."
        )
```

---

### 3.5 Main Entry Point
**File:** `main.py`

**Responsibilities:**
- Coordinate all modules
- Handle errors gracefully
- Provide progress tracking
- **Use asyncio for parallel chunk processing**
- **Directly use LLMService** (no separate llm_refactor module)
- Support both sync and async execution

**Key Functions (Stub Implementations):**
```python
import asyncio
import json
from typing import Optional, Dict, Any, Callable, List
from qm_app.text_transformation.chunk_manager import ChunkManager
from qm_app.text_transformation.output_generator import OutputGenerator
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.jinja2_template_service import load_jinja2_template


class CookbookService:
    """Main orchestrator for Fancy English Cookbook generation."""

    def __init__(
        self,
        max_concurrent_chunks: int = 3,
        max_chunk_tokens: int = 80000,
    ):
        """
        Initialize CookbookService with configurable settings.

        Args:
            max_concurrent_chunks: Maximum chunks to process in parallel
            max_chunk_tokens: Maximum tokens per chunk
        """
        self.chunk_manager = ChunkManager(max_chunk_tokens=max_chunk_tokens)
        self.output_generator = OutputGenerator()

        # Use LLMService directly (no separate llm_refactor module)
        self.llm_service = LLMService(cache_enabled=True)
        self.max_concurrent = max_concurrent_chunks
        self._semaphore: Optional[asyncio.Semaphore] = None

    async def generate_cookbook(
        self,
        input_file: str,
        output_format: str = "excel",  # "excel" or "csv"
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None
    ) -> str:
        """
        Main entry point for cookbook generation with parallel processing.

        Steps:
        1. Read and validate input file
        2. Count tokens and determine if chunking needed
        3. Split into semantic chunks using LlamaIndex
        4. Process chunks in parallel via asyncio.gather()
        5. Aggregate, calculate token stats, and deduplicate results
        6. Generate output file
        7. Return output file path

        Args:
            input_file: Path to input text file
            output_format: Output format ("excel" or "csv")
            output_path: Optional custom output path
            progress_callback: Optional callback for progress updates
                              Signature: (step_name: str, progress: float) -> None

        Returns:
            Path to generated cookbook file
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "generate_cookbook: TODO - implement full orchestration flow with asyncio"
        )

    async def _process_chunks_parallel(self, chunks: List[str]) -> List[List[dict]]:
        """
        Process all chunks in parallel using asyncio.

        Uses asyncio.gather() with semaphore-based throttling.

        Args:
            chunks: List of text chunks to process

        Returns:
            List of vocabulary entry lists, one per chunk
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "_process_chunks_parallel: TODO - implement using asyncio.gather() with semaphore"
        )

    async def _extract_vocabulary_from_chunk(self, text_chunk: str) -> List[dict]:
        """
        Extract vocabulary entries from a single chunk using LLMService and Jinja2PromptTemplateService.

        Uses Jinja2PromptTemplateService to load and render the vocabulary extraction prompt
        with the current text chunk as context.

        Args:
            text_chunk: Text content to extract vocabulary from

        Returns:
            List of vocabulary entry dictionaries

        Example:
            >>> service = CookbookService()
            >>> entries = await service._extract_vocabulary_from_chunk("Some text...")
            >>> print(f"Found {len(entries)} vocabulary entries")
        """
        # Load and render Jinja2 template with text_chunk context
        prompt = load_jinja2_template(
            prompt_file='vocabulary_extraction.yaml',
            template_name='vocabulary-extraction',
            context={'text_chunk': text_chunk}
        )

        # Call LLMService with the rendered prompt
        response = await self.llm_service.ainvoke_with_cache(prompt)

        # Parse the JSON response
        entries = self._parse_llm_response(response)

        return entries

    def _parse_llm_response(self, response: str) -> List[dict]:
        """
        Parse LLM response JSON into vocabulary entries.

        The LLM response should be a JSON array of objects, where each object contains:
        - word: str
        - ipa: str
        - definition: str
        - definition_zh: str
        - original_context: str
        - generated_use_case: str
        - status: str

        Args:
            response: Raw LLM response string (expected JSON array of vocabulary entries)

        Returns:
            List of parsed vocabulary entry dictionaries matching the prompt template schema

        Raises:
            json.JSONDecodeError: If response is not valid JSON
            ValueError: If JSON structure doesn't match expected schema

        Example:
            >>> response = '[{"word": "ephemeral", "ipa": "/əˈfem.ər.əl/", ...}]'
            >>> entries = service._parse_llm_response(response)
            >>> len(entries)
            1
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "_parse_llm_response: TODO - implement JSON parsing with validation. "
            "Parse JSON array, validate required fields (word, ipa, definition, definition_zh, "
            "original_context, generated_use_case, status), handle parsing errors gracefully."
        )

    def get_processing_stats(
        self,
        text: str,
        chunks_results: Optional[List[List[dict]]] = None
    ) -> Dict[str, Any]:
        """
        Get comprehensive processing statistics.

        Args:
            text: Original input text
            chunks_results: Optional processed results for aggregate token stats

        Returns:
            dict with keys:
                - input_stats: File stats (size, lines, estimated tokens)
                - chunk_stats: Chunking info (chunk_count, tokens_per_chunk)
                - output_stats: Aggregate token counts (if chunks_results provided)
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "get_processing_stats: TODO - implement stats aggregation"
        )

    def generate_cookbook_sync(
        self,
        input_file: str,
        output_format: str = "excel",
        output_path: Optional[str] = None
    ) -> str:
        """
        Synchronous wrapper for generate_cookbook.

        Useful for non-async contexts (e.g., Django views, CLI).

        Args:
            input_file: Path to input text file
            output_format: Output format ("excel" or "csv")
            output_path: Optional custom output path

        Returns:
            Path to generated cookbook file
        """
        # STUB IMPLEMENTATION
        raise NotImplementedError(
            "generate_cookbook_sync: TODO - implement using asyncio.run()"
        )
```

---

## 4. File Structure

```
qm_app/text_transformation/
├── __init__.py
├── main.py                     # Main entry point & orchestrator (CookbookService)
├── chunk_manager.py            # LlamaIndex chunking & token counting (with SimpleDirectoryReader)
├── output_generator.py         # Excel/CSV generation
├── models/
│   ├── __init__.py
│   └── vocabulary_entry.py     # Pydantic models for data validation
├── data/
│   └── kw.txt                  # Sample input (existing)
├── output/                     # Generated cookbooks directory
│   └── .gitkeep
├── docs/
│   └── FANCY_ENGLISH_COOKBOOK_PLAN.md  # This document
└── tests/
    ├── __init__.py
    ├── test_chunk_manager.py
    ├── test_output_generator.py
    └── test_main.py            # Integration tests for CookbookService

qm_app/services/prompt_templates/prompt_template_files/
└── vocabulary_extraction.yaml  # Vocabulary extraction prompt (NEW)
```

> **Note:** 
> - **No separate `input_handler.py`** - File loading is handled directly by LlamaIndex's `SimpleDirectoryReader` in `chunk_manager.py`
> - **No separate `llm_refactor.py`** - LLM operations are handled directly in `main.py` using `LLMService`
> - **No `prompts/` folder** - Prompts are stored in the shared `prompt_template_files/` location

---

## 5. Dependencies

### 5.1 New Dependencies (to add to pyproject.toml)
```toml
tiktoken = "^0.5.0"            # OpenAI tokenizer for accurate token counting
llama-index-core = "^0.12.0"   # LlamaIndex core for SentenceSplitter (chunking only, no embedding)
openpyxl = "^3.1.0"            # Excel file generation (if not already installed)
```

> **Note:** We only need `llama-index-core` (not the full `llama-index` package) since we're only using the `SentenceSplitter` for text chunking, not embeddings or retrieval.

### 5.2 Existing Dependencies (already in project)
- `langchain_openai` (via LLMService)
- `pydantic` (for data models)
- `pandas` (for CSV handling)

---

## 6. Error Handling Strategy

### 6.1 Context Distraction Prevention
| Issue | Solution |
|-------|----------|
| Text too long for context | Semantic chunking with tiktoken |
| LLM loses focus in long text | Smaller, focused chunks |
| Duplicate entries across chunks | Post-processing deduplication |
| Inconsistent output format | Structured JSON prompt + validation |

### 6.2 Resilience Patterns
- **Retry Logic:** Leverage `LLMService`'s built-in retry with exponential backoff
- **Circuit Breaker:** Already integrated in `LLMService`
- **Caching:** Use `LLMService.ainvoke_with_cache()` to avoid redundant API calls
- **Chunk Failure Handling:** If one chunk fails, continue with others and note partial results

---

## 7. Configuration

### 7.1 Service Configuration
```python
# qm_app/text_transformation/config.py

COOKBOOK_CONFIG = {
    # Tokenization
    "tokenizer_encoding": "cl100k_base",
    "max_context_tokens": 80000,
    "chunk_overlap_tokens": 100,
    
    # Output
    "default_output_format": "excel",
    "output_directory": "qm_app/text_transformation/output/",
    
    # LLM
    "cache_ttl_seconds": 86400,  # 24 hours
    "cache_key_prefix": "cookbook",
    
    # Processing
    "max_concurrent_chunks": 3,  # Limit parallel LLM calls
}
```

---

## 8. Usage Example

```python
from qm_app.text_transformation.main import CookbookService
from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService
import asyncio

# Async usage (preferred)
async def main():
    service = CookbookService(
        max_concurrent_chunks=3,  # Parallel processing
        max_chunk_tokens=80000
    )

    output_path = await service.generate_cookbook(
        input_file="qm_app/text_transformation/data/kw.txt",
        output_format="excel",
        progress_callback=lambda step, progress: print(f"{step}: {progress:.0%}")
    )
    print(f"Cookbook generated: {output_path}")

    # Get processing stats
    with open("qm_app/text_transformation/data/kw.txt") as f:
        text = f.read()
    stats = service.get_processing_stats(text)
    print(f"Chunks created: {stats['chunk_stats']['chunk_count']}")

asyncio.run(main())

# Sync usage (for Django views, CLI, etc.)
service = CookbookService()
output_path = service.generate_cookbook_sync(
    input_file="qm_app/text_transformation/data/kw.txt",
    output_format="csv"
)

# Direct Jinja2 template usage (for debugging or custom rendering)
prompt = Jinja2PromptTemplateService.load_jinja2_template(
    prompt_file='vocabulary_extraction.yaml',
    template_name='vocabulary-extraction',
    context={
        'text_chunk': 'Sample text with advanced vocabulary words...'
    }
)
print("Rendered Prompt:")
print(prompt)

# Validate template variables before rendering
variables = Jinja2PromptTemplateService.get_template_variables(
    prompt_file='vocabulary_extraction.yaml',
    template_name='vocabulary-extraction'
)
print(f"Required variables: {variables['required']}")
print(f"Optional variables: {variables['optional']}")
```

---

## 9. Testing Strategy

### 9.1 Unit Tests
- `test_chunk_manager.py`: LlamaIndex chunking with SimpleDirectoryReader, token counting
- `test_output_generator.py`: Excel/CSV generation, deduplication

### 9.2 Integration Tests
- `test_main.py`: End-to-end workflow with mocked LLMService

### 9.3 Test Data
- Use small subset of `kw.txt` for fast tests
- Create mock LLM responses for deterministic testing

---

## 10. Implementation Phases

### Phase 1: Foundation (Day 1)
- [ ] Create file structure
- [ ] Implement `chunk_manager.py` with LlamaIndex `SimpleDirectoryReader` and `SentenceSplitter`
- [ ] Create `vocabulary_extraction.yaml` Jinja2 prompt template
- [ ] Write unit tests for Phase 1

### Phase 2: LLM Integration (Day 2)
- [ ] Enhance `LLMService` with tokenizer methods (`num_tokens_from_messages`, `num_tokens_from_docs`)
- [ ] Implement `main.py` with LLM invocation using `LLMService` directly
- [ ] Integrate `Jinja2PromptTemplateService` for prompt template rendering
- [ ] Test with small text sample
- [ ] Handle LLM response parsing

### Phase 3: Output Generation (Day 3)
- [ ] Implement `output_generator.py`
- [ ] Add Excel styling (headers, formatting)
- [ ] Implement deduplication logic
- [ ] Create Pydantic models for validation

### Phase 4: Orchestration & Polish (Day 4)
- [ ] Complete `main.py` with asyncio parallel processing
- [ ] Add progress tracking/logging
- [ ] Error handling & edge cases
- [ ] Integration tests
- [ ] Documentation

---

## 11. Confirmed Design Decisions

### 11.1 Vocabulary Categories (CONFIRMED)
The following 6 modules have been confirmed (dynamic extension allowed):

| Module | Name | Focus |
|--------|------|-------|
| 1 | AI Core Concepts & Neural Networks | LLM fundamentals |
| 2 | Development Workflows & Tasks | Engineering repo actions |
| 3 | Context Engineering & Agentic Workflows | AI agent strategies |
| 4 | Professional Idioms & Expressive Verbs | Senior communication |
| 5 | Nuanced Vocabulary Comparisons | Junior→Senior upgrade |
| 6 | Technical "Gotchas" & Descriptors | Warning terms & edge cases |

### 11.2 Remaining Open Questions

1. **Excel Formatting:**
   - Any specific color themes or fonts?
   - Should each module have a different color row?

2. **Difficulty Rating Criteria:**
   - Should difficulty be based on frequency, complexity, or context-specificity?

3. ~~**Chunking Strategy:**~~ ✅ **RESOLVED**
   - ~~The current plan uses section delimiters (`---`). Are there other markers in your text?~~
   - **Decision:** Use LlamaIndex `SentenceSplitter` for intelligent sentence-aware chunking
   - Maximum chunk size: 80,000 tokens (configurable)

4. ~~**Performance vs Quality Trade-off:**~~ ✅ **RESOLVED**
   - **Decision:** Use asyncio parallel processing with semaphore-based throttling
   - Default max concurrent chunks: 3 (configurable)
   - Cache TTL: 24 hours (configurable)

---

## 13. Key Updates in v5 - Jinja2PromptTemplateService Integration

### What Changed from v4

**Previously (v4):**
- Used `PromptTemplateService` with static prompt templates
- Prompts stored without Jinja2 support
- Simple string formatting with `.format()`

**Now (v5):**
- Uses `Jinja2PromptTemplateService` for dynamic template rendering
- Prompts use Jinja2 syntax: `{{ variable }}`
- YAML structure enhanced with metadata:
  - `description`: Template description
  - `version`: Template version
  - `required_variables`: List of required context variables
  - `optional_variables`: List of optional context variables
  - `template`: The actual Jinja2 template content

### Benefits of Jinja2 Integration

1. **Dynamic Content Rendering:**
   - Conditional text blocks with `{% if %}`
   - Loops with `{% for %}`
   - Filters and transformations

2. **Template Metadata:**
   - Automatic variable validation
   - Self-documenting templates
   - Version tracking

3. **Context Flexibility:**
   - Merge multiple context dictionaries
   - Handle optional variables gracefully
   - Clear separation of concerns

4. **Reusability:**
   - Share templates across services
   - Template inheritance (future capability)
   - Caching support for performance

### Integration Points

1. **Main Service** (`main.py`):
   - Removed: `self.prompt_template` initialization in `__init__`
   - Updated: `_extract_vocabulary_from_chunk` method uses `load_jinja2_template()`

2. **Prompt Template** (`vocabulary_extraction.yaml`):
   - Changed: `content` → `template` (for Jinja2 syntax)
   - Added: `{{ text_chunk }}` placeholder (Jinja2 syntax)
   - Added: Metadata fields (description, version, required_variables, optional_variables)

3. **Error Handling:**
   - Leverages `Jinja2PromptTemplateService` exceptions
   - Built-in validation for missing required variables
   - Clear error messages for template syntax issues

---

## 14. Next Steps

**Upon your approval:**
1. I will create the file structure
2. Implement modules following this plan
3. Leave the prompt template as a placeholder for collaborative refinement
4. Write tests for each component

---

**Please review this plan and let me know:**
- ✅ Approved as-is
- 📝 Approved with modifications (specify changes)
- ❌ Needs major revision (specify concerns)
