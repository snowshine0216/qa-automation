# Review Results: Evaluation & Refinement TDD Design

## 1. Refactor Summary

### **Logic & Maintainability**
-   **Prompt Clarity (CRITICAL)**: The user explicitly requested to ensure prompts indicate which tool to use. The current design's prompts are high-level ("Read the QA Plan", "Output the review").
    -   **Issue**: The prompts do not explicitly instruction the agent *which* tool to use for reading/writing.
    -   **Fix**: Update `evaluation_agent.yaml` and `refactor_agent.yaml` to explicitly name `load_artifact` and `save_artifact` tools in the "Context Retrieval" and "Finalization" sections.
-   **DRY Violation (POLISH)**: The `_load_evaluation_prompt` and `_load_refactor_prompt` functions in the agent factories are nearly identical.
    -   **Fix**: Use the generic `Jinja2PromptTemplateService.load_jinja2_template` directly or a shared helper if more logic is needed.
-   **Session Management**: The `session_manager.py` implementation is clean and uses `asynccontextmanager` effectively.
-   **Agent Factory**: The factory functions (`create_evaluation_agent`, `create_refactor_agent`) follow the established pattern.

## 2. Risk Report

### **Performance & Scalability**
-   **Database Connections (MODERATE)**: The `_engine_cache` is a global dictionary. While `cleanup_engine_pool` exists, ensure it is called on application shutdown to prevent connection leaks.
-   **Large Artifact Handling**: Storing artifacts in the file system and only metadata/messages in the DB is a good design decision for performance.
-   **Concurrency**: usage of `asyncpg` and async execution is appropriate.

### **Safety**
-   **Input Guardrails**: The orchestrator shows `input_guardrails=[self._guardrail]` for the Draft agent, but it is not explicitly shown for Evaluation and Refactor agents in the `run_full_workflow` method. While they consume internal outputs, ensuring they don't hallucinate harmful content into the final files is important.

## 3. Test Verification

### **Coverage**
-   **Happy Path**: Covered (`test_full_workflow_execution`).
-   **Negative Path**: Covered (`test_load_artifact_not_found`, etc.).
-   **Edge Cases**:
    -   Run evaluation on a plan that is essentially empty or malformed?
    -   Refactor agent handling a review with 0 action items (should it just save the original?).

### **Debug Guide**
-   **Playground**: `qm_app/services/qa_service/qa_plan_service/tests/debug_playground_evaluation.py` is listed in the file structure.
-   **Verification**: Ensure this playground uses the real `ArtifactStorageService` with a sample session ID to allow real interaction.
-   **Playground**: `qm_app/services/qa_service/qa_plan_service/tests/debug_playground_orchestrator.py` check if needs updating or not 

## 4. Specific Prompt Refinements (User Request)

### **Evaluation Agent Prompt Updates**
*Current*:
```yaml
1.  **Context Retrieval**:
    *   Read the **QA Plan** to be reviewed generated in the previous steps OR the qa plan provided by the user.
```
*Refinement*:
```yaml
1.  **Context Retrieval**:
    *   Read the **QA Plan** using the `load_artifact` tool (document_type='qa_plan').
```
*Current*:
```yaml
4.  **Finalization & Sync**:
    *   Output the review findings into a local markdown file following the standard project structure.
```
*Refinement*:
```yaml
4.  **Finalization & Sync**:
    *   Save the review findings using the `save_artifact` tool (document_type='evaluation').
```

### **Refactor Agent Prompt Updates**
*Current*:
```yaml
1.  **Context Retrieval**:
    *   Read the **QA Plan** and the **Review Findings**.
```
*Refinement*:
```yaml
1.  **Context Retrieval**:
    *   Read the **QA Plan** and the **Review Findings** using the `load_artifact` tool (types 'qa_plan' and 'evaluation').
```
