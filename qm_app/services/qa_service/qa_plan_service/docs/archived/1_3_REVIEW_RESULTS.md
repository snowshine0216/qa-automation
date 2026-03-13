# Review Results: Stage 1.3 - Intent Classification Agent

## 📋 Review Summary

| **Phase** | **Score** | **Status** |
|:---|:---:|:---|
| Logic & Maintainability | 🟢 | **Excellent** - Resilience logic elegantly handled via decorators. |
| Performance & Scalability | 🟢 | **Pass** - Latency addressed via streaming; Reliability via Circuit Breakers. |
| Verification & Testability | 🟢 | **Pass** - Resilience testing explicitly covered. |

---

## 1. Refactor Summary (Phase 1)

**Logic & Maintainability**

*   **Decorator Pattern for Resilience**: The use of `@async_circuit_breaker` and `@api_retry` decorators on `classify_intent` and `_create_stream_with_resilience` is a **strong positive**. It keeps the business logic clean and prevents "nested try/except hell" by separating cross-cutting concerns (reliability) from the core agent orchestration.
*   **Encapsulation**: The use of a separate `_create_stream_with_resilience` helper function to wrap the stream initialization is a smart pattern. It allows the retry logic to protect the *connection phase* of the stream without interfering with the ongoing event generation.
*   **Cleanliness**: The design adheres strictly to the separation of concerns:
    *   `agents/` handles orchestration.
    *   `tools/` handles pure logic and validation.
    *   `models/` handles data structure.
    *   `config/` handles runtime adjustments.

---

## 2. Risk Report (Phase 2)

**Performance & Reliability**

*   **Reliability (Addressed)**: The previous major risk regarding external API dependency is now **fully mitigated**.
    *   The design explicitly includes the `api_retry` utility for transient failures (503 implementation verified in tests).
    *   The `async_circuit_breaker` is correctly applied to prevent cascading failures during prolonged outages.
*   **Latency vs. UX**: The default model `gpt-5.2` (referenced in config) may have higher latency. The inclusion of `classify_intent_streamed` is the correct mitigation, allowing the UI to show progress immediately.
*   **Resource Limits**: The `InputTooLargeError` mechanism (capped at 100KB) in `extract_urls_tool` effectively mitigates memory exhaustion risks from large user pastes.

**Observations**:
*   **Model Versioning**: `gpt-5.2` is referenced. Ensure this configuration value maps to a valid model ID at runtime or within the `IntentConfig` defaults.

---

## 3. Test Verification (Phase 3)

**Coverage Analysis**

*   **Resilience Coverage**: The test plan is exceptional in this area.
    *   `IA-31`: Verifies recovery from transient errors.
    *   `IA-33`: Verifies the circuit breaker "fast fail" mechanism.
    *   `IA-35`: Specifically targets the tricky case of retrying a stream's *initialization*.
*   **Standard Logic**: Happy path and edge cases (mixed URLs, duplicates) are well-defined.

---

## 4. Debug Guide (Phase 3)

**Missing Artifact**: `debug_playground.py`

The design relies on integration tests (`test_intent_agent_integration.py`) for verification. However, for "vibes checking" the LLM's responses and prompt tuning, a manual CLI script is highly recommended.

**Recommended Action**:
Add the following `debug_playground.py` to the file list in the implementation plan to satisfy the standard workflow requirements.

```python
# qm_app/services/qa_service/qa_plan_service/debug_playground.py
import asyncio
import os
import sys
from dotenv import load_dotenv

# Add project root to path for imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../..")))

from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import classify_intent_streamed, classify_intent
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import IntentConfig, URLValidationConfig

# Load environment variables (OPENAI_API_KEY, etc.)
load_dotenv()

async def main():
    print("🚀 QA Intent Agent Playground")
    print("--------------------------------")
    
    # Mock Configuration
    intent_config = IntentConfig(model="gpt-4o") # Use a fast model for debug
    url_config = URLValidationConfig(whitelist=("*.atlassian.net", "github.com", "figma.com"))

    print(f"Model: {intent_config.model}")
    print(f"Whitelist: {url_config.whitelist}")
    print("\nEnter a prompt (or 'q' to quit):")

    while True:
        prompt = input("\nUser > ")
        if prompt.lower() in ('q', 'quit', 'exit'):
            break

        print("\nAgent (Streaming)...")
        print("-" * 20)
        
        try:
            # Demonstration of the streaming API
            result = None
            async for event in classify_intent_streamed(prompt, intent_config, url_config):
                # In a real app, you'd parse event types. Here we just print chunks if available
                # or just wait for the final result.
                # Note: The Runner.run_streamed yield events not just text tokens depending on implementation
                print(".", end="", flush=True) 
                
            # To get the final result structure, we can just run the non-streamed version 
            # or capture it from the stream finalization if the event structure supports it.
            # For this playground, let's just show the final structured output clearly.
            print("\n\n[Fetching Final Structured Output...]")
            result = await classify_intent(prompt, intent_config, url_config)
            
            print(f"\nIntent: {result.intent_type}")
            if result.materials:
                print("Materials:")
                for mat in result.materials:
                    print(f" - [{mat.type}] {mat.url} (Meta: {mat.metadata})")
            if result.focus_areas:
                print(f"Focus Areas: {result.focus_areas}")
            if result.reject_reason:
                print(f"Rejection: {result.reject_reason}")
                
        except Exception as e:
            print(f"\n❌ Error: {e}")
```
