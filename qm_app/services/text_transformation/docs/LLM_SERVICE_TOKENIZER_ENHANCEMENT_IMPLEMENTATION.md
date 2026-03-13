# Implementation Design: LLMService Tokenizer Enhancement

**Title:** ### 3.2.1 LLMService Tokenizer Enhancement
**Author:** AI Assistant
**Date:** 2026-01-01
**Status:** Draft - TDD Implementation Plan
**Target File:** `qm_app/services/llm/llm_service.py`

---

## 1. Overview
This design covers the enhancement of `LLMService` to include centralized tokenization capabilities using `tiktoken`. This ensures consistent token counting across the application, which is critical for context window management and semantic chunking.

## 2. TDD Plan (Tests First)

We will use a Test-Driven Development approach. Before implementing the logic, we define the expected behavior through unit tests.

### 2.1 Test Cases & Edge Cases

| Test Case ID | Description | Input | Expected Output / Behavior |
|--------------|-------------|-------|--------------------------|
| `test_num_tokens_from_messages_basic` | Standard chat message token count | `[{"role": "user", "content": "Hello"}]` | Correct token sum + overhead |
| `test_num_tokens_from_messages_string` | Single string input for messages | `"Just a string"` | Encoded string tokens + margin |
| `test_num_tokens_from_messages_empty` | Empty message list | `[]` | `0` |
| `test_num_tokens_from_docs_basic` | List of document objects | `[Doc(page_content="text1"), Doc(page_content="text2")]` | Sum of tokens + margin |
| `test_num_tokens_from_docs_cl100k_margin` | Margin check for `cl100k_base` | Any text with `use_cl100k_base=True` | `total * 1.2` |
| `test_unsupported_message_type` | Invalid message type handling | `[123, None]` | Raises `ValueError` |

### 2.2 Mocking Requirements (Bare Minimum: 2)

To ensure unit tests are isolated and don't rely on the actual `tiktoken` library behavior (which can be heavy or variable), we will implement the following mocks:

1.  **Mock `tiktoken.get_encoding`**: Returns a MagicMock representing the tokenizer.
2.  **Mock `tokenizer.encode`**: Returns a list of dummy tokens (integers) whose length we can control to verify the counting logic.

```python
# Example Mock Setup in pytest
@patch('tiktoken.get_encoding')
def test_num_tokens_from_messages_mocked(mock_get_encoding):
    # Mock 1: The tokenizer object
    mock_tokenizer = MagicMock()
    mock_get_encoding.return_value = mock_tokenizer
    
    # Mock 2: The encode method returning dummy tokens
    # 'Hello' -> [1, 2, 3] (length 3)
    mock_tokenizer.encode.return_value = [1, 2, 3]
    
    llm_service = LLMService()
    # Execute and assert...
```

---

## 3. Implementation Plan

### 3.1 LLMService Enhancement

We will modify `LLMService` to initialize the tokenizer and implement the counting methods using the provided boilerplate.

#### 3.1.1 Updates to `__init__`

```python
import tiktoken

class LLMService:
    def __init__(self, cache_enabled: bool = True):
        # ... existing initialization ...
        
        # New: Tokenizer initialization
        self.tokenizer = tiktoken.get_encoding("cl100k_base")
        self.use_cl100k_base = True # Default for GPT-4/Claude compatibility
```

#### 3.1.2 New Methods (Based on Boilerplate)

```python
    def num_tokens_from_messages(self, messages):
        """Returns the number of tokens used by a group of messages."""
        total_tokens = 0
        for message in messages:
            if isinstance(message, dict):
                # For dict types, assume 'role' and 'content' keys
                for key, value in message.items():
                    total_tokens += 3  # overhead for keys/role
                    if isinstance(value, str):
                        tokens = self.tokenizer.encode(value, disallowed_special=())
                        total_tokens += len(tokens)
            elif isinstance(message, str):
                # For direct string messages
                tokens = self.tokenizer.encode(message, disallowed_special=())
                total_tokens += len(tokens)
            else:
                raise ValueError(f"Unsupported message type: {type(message)}")
        
        # Apply safety margin
        if self.use_cl100k_base:
            total_tokens *= 1.2
        else:
            total_tokens *= 1.1
            
        return int(total_tokens)

    def num_tokens_from_docs(self, docs):
        """Returns token count from a list of documents (Objects with page_content)."""
        total_tokens = 0
        for doc in docs:
            # Tokenize individual document content
            tokens = self.tokenizer.encode(doc.page_content, disallowed_special=())
            total_tokens += len(tokens)
            
        # Apply safety margin
        if self.use_cl100k_base:
            total_tokens *= 1.2
        else:
            total_tokens *= 1.1
            
        return int(total_tokens)
```

---

## 4. Verification Workflow

1.  **Draft Tests**: Create `tests/test_llm_service_tokenizer.py`.
2.  **Run Tests (Failing)**: Ensure tests fail initially (Red stage).
3.  **Annotate Code**: Implement the methods in `llm_service.py`.
4.  **Run Tests (Passing)**: Verify all test cases and edge cases pass (Green stage).
5.  **Refactor**: Cleanup any redundant logic or improve readability (Refactor stage).
