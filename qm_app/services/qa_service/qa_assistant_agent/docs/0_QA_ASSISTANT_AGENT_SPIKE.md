# QA Assistant Agent - Architecture Spike

**Created**: 2026-01-28  
**Status**: Spike / Design Proposal  
**Priority**: High  
**Estimated Effort**: 2-3 weeks

---

## 📋 Table of Contents

1. [Requirements](#requirements)
2. [Problem Statement](#problem-statement)
3. [Proposed Solution](#proposed-solution)
4. [Architecture Design](#architecture-design)
5. [Memory Management](#memory-management)
6. [Context Offloading](#context-offloading)
7. [Agent Coordination](#agent-coordination)
8. [Human-in-the-Loop](#human-in-the-loop)
9. [Workflow Examples](#workflow-examples)
10. [Design Decisions](#design-decisions)
11. [Next Steps](#next-steps)

---

## 🎯 Requirements

### User Story
As a QA engineer, I want to interact with a QA assistant agent through a chat interface where I can:
- Generate QA plans by providing Confluence design docs, Figma links, and GitHub links
- Review generated QA plans and get detailed analysis
- Refactor QA plans based on review feedback and additional materials
- Analyze defects with comprehensive reports
- Export all outputs as markdown reports
- Pause and resume processing at any time
- Upload and download documents during the workflow

### Functional Requirements

#### 1. Chat Interface
- **Input**: Natural language commands with slash commands
- **Output**: Streaming responses with real-time feedback
- **Commands**:
  - `/generate-qa-plan` + user input → Create QA plan
  - `/review-qa-plan` + user input → Generate review document
  - `/refactor-qa-plan` + user input → Refactor QA plan based on review + materials
  - `/analyze-defects` + user input → Analyze defects and generate report

#### 2. Multi-Source Input
- **Confluence**: Fetch design documents via MCP
- **Figma**: Fetch design specs via Figma link/API
- **GitHub**: Fetch PR diffs, commits, code changes via MCP
- **File Upload**: Support local file uploads (specs, test data, etc.)

#### 3. Output & Export
- **Format**: Markdown reports
- **Storage**: Artifact storage system (existing)
- **Export**: Download markdown files
- **Persistence**: All artifacts saved per session

#### 4. Human-in-the-Loop
- **Pause**: Ability to pause processing at any point
- **Resume**: Resume from saved state
- **Approval Gates**: Wait for user confirmation before proceeding
- **Interactive Refinement**: User can provide feedback mid-workflow

#### 5. Technical Stack
- **OpenAI Agent SDK**: Core agent framework
- **MCP (Model Context Protocol)**: Tool integration (Confluence, GitHub, Context7)
- **Function Tool Calling**: Structured tool invocation
- **Streaming**: Real-time response streaming

### Non-Functional Requirements

#### 1. Memory Management
- **Short-term Memory**: Recent conversation context (last 10 turns)
- **Long-term Memory**: Persistent semantic memory across sessions
- **Context Window**: Efficient token budget management (~8K tokens for context)

#### 2. Context Offloading
- **Large Contexts**: Handle GitHub diffs (>10K lines), large defect lists (>100 items)
- **Indexing**: Create searchable indices for offloaded content
- **On-Demand Retrieval**: Load only relevant chunks when needed

#### 3. Agent Coordination
- **Isolation**: Each agent has isolated conversation history
- **Shared Artifacts**: All agents access same artifact storage
- **Workflow Orchestration**: Coordinate multi-agent workflows

#### 4. Performance
- **Streaming**: Sub-second response time for first token
- **Concurrency**: Handle multiple concurrent sessions
- **Scalability**: Support 10+ concurrent users

---

## 🔍 Problem Statement

### Current State
The existing `qanalyst` system has:
- ✅ Multi-agent orchestration (Draft, Evaluation, Refactor)
- ✅ Agent-scoped session isolation
- ✅ Artifact storage service
- ✅ MCP integration (Confluence, GitHub, Context7)
- ✅ OpenAI Agent SDK integration

### Gaps to Address

#### 1. **Interactive Chat Interface**
- Current system is workflow-based, not conversational
- No support for back-and-forth dialogue
- No slash command routing

#### 2. **Memory Management**
- No short-term conversation buffer
- No long-term semantic memory
- No memory compression/summarization

#### 3. **Context Offloading**
- Large contexts (GitHub diffs, defect lists) overflow token limits
- No automatic chunking and indexing
- No retrieval mechanism for offloaded content

#### 4. **Human-in-the-Loop**
- No pause/resume functionality
- No session state snapshots
- No approval gates

#### 5. **Export & Download**
- Artifacts stored but no download mechanism
- No export to different formats (PDF, etc.)

---

## 💡 Proposed Solution

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    QA Assistant Agent                        │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  ┌──────────────┐      ┌──────────────┐                     │
│  │ Chat         │      │ Workflow     │                     │
│  │ Interface    │─────▶│ Orchestrator │                     │
│  └──────────────┘      └──────┬───────┘                     │
│                               │                              │
│         ┌─────────────────────┼─────────────────────┐       │
│         │                     │                     │       │
│         ▼                     ▼                     ▼       │
│  ┌──────────────┐      ┌──────────────┐    ┌──────────────┐│
│  │ QA Plan      │      │ Review       │    │ Refactor     ││
│  │ Agent        │      │ Agent        │    │ Agent        ││
│  └──────┬───────┘      └──────┬───────┘    └──────┬───────┘│
│         │                     │                     │       │
│         └─────────────────────┼─────────────────────┘       │
│                               │                              │
│         ┌─────────────────────┼─────────────────────┐       │
│         │                     │                     │       │
│         ▼                     ▼                     ▼       │
│  ┌──────────────┐      ┌──────────────┐    ┌──────────────┐│
│  │ Short-term   │      │ Long-term    │    │ Context      ││
│  │ Memory       │      │ Memory       │    │ Offloader    ││
│  │ (Deque)      │      │ (Vector DB)  │    │ (Indexer)    ││
│  └──────────────┘      └──────────────┘    └──────────────┘│
│                                                               │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              MCP Tools & Artifact Storage             │   │
│  │  • Confluence  • GitHub  • Figma  • Artifact Tools    │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### Core Components

#### 1. **Chat Interface Layer**
- Parse user input and detect slash commands
- Route to appropriate workflow
- Stream responses back to user
- Handle pause/resume signals

#### 2. **Workflow Orchestrator**
- Coordinate multi-agent workflows
- Manage memory (short/long-term)
- Handle context offloading
- Support human-in-the-loop gates

#### 3. **Agent Layer**
- Specialized agents for each task (QA Plan, Review, Refactor, Defect Analysis)
- Agent-scoped session isolation (reuse existing pattern)
- Shared artifact access

#### 4. **Memory Layer**
- **Short-term**: Sliding window buffer (last 10 turns)
- **Long-term**: Vector DB for semantic search (ChromaDB)
- **Compression**: Summarize old conversations

#### 5. **Context Management**
- **Offloader**: Chunk large contexts into files
- **Indexer**: Create searchable indices
- **Retriever**: Fetch relevant chunks on-demand

#### 6. **Tool Layer**
- MCP tools (Confluence, GitHub, Figma)
- Artifact tools (save/load)
- Export tools (download markdown/PDF)
- Pause/resume tools

---

## 🏗️ Architecture Design

### Directory Structure

```
qa-assistant-agent/
├── core/
│   ├── __init__.py
│   ├── orchestrator.py          # Main agent orchestrator
│   ├── memory_manager.py        # Short/long-term memory
│   ├── context_manager.py       # Context offloading & indexing
│   └── session_manager.py       # Human-in-loop session state
│
├── agents/
│   ├── __init__.py
│   ├── qa_plan_agent.py         # Generate QA plans
│   ├── review_agent.py          # Review QA plans
│   ├── refactor_agent.py        # Refactor based on reviews
│   └── defect_analysis_agent.py # Analyze defects
│
├── memory/
│   ├── __init__.py
│   ├── short_term_memory.py     # In-memory conversation buffer
│   ├── long_term_memory.py      # Vector DB for semantic search
│   └── memory_compressor.py     # Summarization for context window
│
├── context/
│   ├── __init__.py
│   ├── offloader.py             # Offload large contexts to files
│   ├── indexer.py               # Create indices for large datasets
│   └── retriever.py             # Retrieve relevant context chunks
│
├── tools/
│   ├── __init__.py
│   ├── mcp_tools.py             # MCP tool wrappers
│   ├── artifact_tools.py        # Reuse existing artifact tools
│   ├── export_tools.py          # Export to markdown/PDF
│   └── pause_resume_tools.py    # Session pause/resume
│
├── workflows/
│   ├── __init__.py
│   ├── generate_qa_plan.py      # /generate-qa-plan workflow
│   ├── review_qa_plan.py        # /review-qa-plan workflow
│   ├── refactor_qa_plan.py      # /refactor-qa-plan workflow
│   └── analyze_defects.py       # /analyze-defects workflow
│
├── models/
│   ├── __init__.py
│   ├── chat_models.py           # Chat message models
│   ├── workflow_models.py       # Workflow state models
│   └── memory_models.py         # Memory entry models
│
├── tests/
│   ├── test_orchestrator.py
│   ├── test_memory.py
│   ├── test_context_offloading.py
│   └── test_workflows.py
│
└── docs/
    ├── 0_QA_ASSISTANT_AGENT_SPIKE.md        # This document
    ├── 1_MEMORY_MANAGEMENT_TDD_DESIGN.md    # TDD design for memory
    ├── 2_CONTEXT_OFFLOADING_TDD_DESIGN.md   # TDD design for context
    └── 3_WORKFLOW_ORCHESTRATION_TDD_DESIGN.md # TDD design for workflows
```

---

## 🧠 Memory Management

### Short-Term Memory

**Purpose**: Keep recent conversation context for immediate agent use.

**Design**:
```python
# memory/short_term_memory.py

from collections import deque
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class ConversationTurn:
    """Single conversation turn."""
    role: str  # user/assistant/system
    content: str
    timestamp: float
    metadata: dict  # tool calls, artifacts, etc.

class ShortTermMemory:
    """
    Sliding window buffer for recent conversation.
    
    Design:
    - Keep last N turns in memory (configurable, default 10)
    - Automatically summarize and offload older turns
    - Fast in-memory access for recent context
    """
    
    def __init__(self, max_turns: int = 10):
        self._buffer: deque[ConversationTurn] = deque(maxlen=max_turns)
        self._total_tokens: int = 0
    
    def add_turn(self, turn: ConversationTurn) -> Optional[ConversationTurn]:
        """Add turn, return evicted turn if buffer full."""
        evicted = None
        if len(self._buffer) == self._buffer.maxlen:
            evicted = self._buffer[0]
        self._buffer.append(turn)
        return evicted
    
    def get_recent_context(self, n: int = 5) -> List[ConversationTurn]:
        """Get last N turns for agent context."""
        return list(self._buffer)[-n:]
    
    def compress_to_summary(self) -> str:
        """Compress buffer to summary for long-term storage."""
        # Use LLM to summarize conversation
        pass
```

**Key Features**:
- Fixed-size deque (FIFO eviction)
- Automatic eviction of old turns
- Configurable window size
- Token counting for budget management

### Long-Term Memory

**Purpose**: Persistent semantic memory for cross-session retrieval.

**Design**:
```python
# memory/long_term_memory.py

from typing import List, Dict, Optional
import chromadb

class LongTermMemory:
    """
    Persistent semantic memory for cross-session retrieval.
    
    Design:
    - Store conversation summaries, artifacts, decisions
    - Semantic search for relevant past context
    - Indexed by session_id, document_type, tags
    """
    
    def __init__(self, persist_directory: str):
        self._client = chromadb.PersistentClient(path=persist_directory)
        self._collection = self._client.get_or_create_collection(
            name="qa_assistant_memory",
            metadata={"hnsw:space": "cosine"}
        )
    
    def store_memory(
        self,
        content: str,
        metadata: Dict,
        embedding: Optional[List[float]] = None
    ):
        """Store memory with semantic embedding."""
        if embedding is None:
            # Use OpenAI embeddings or local model
            embedding = self._generate_embedding(content)
        
        self._collection.add(
            documents=[content],
            embeddings=[embedding],
            metadatas=[metadata],
            ids=[metadata["id"]]
        )
    
    def retrieve_relevant(
        self,
        query: str,
        n_results: int = 5,
        filter_metadata: Optional[Dict] = None
    ) -> List[Dict]:
        """Retrieve semantically similar memories."""
        results = self._collection.query(
            query_texts=[query],
            n_results=n_results,
            where=filter_metadata
        )
        return results
    
    def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using OpenAI or local model."""
        # Implementation: Use OpenAI embeddings API
        pass
```

**Key Features**:
- ChromaDB for vector storage (lightweight, embedded)
- Semantic search with cosine similarity
- Metadata filtering (session_id, document_type, tags)
- Automatic embedding generation

### Memory Strategy

| Type | Storage | Retention | Use Case | Token Budget |
|------|---------|-----------|----------|--------------|
| **Short-term** | In-memory deque | Last 10 turns | Recent conversation context | ~2K tokens |
| **Long-term** | Vector DB (ChromaDB) | Permanent | Semantic search across sessions | ~1K tokens (top 2 results) |
| **Offloaded** | File system (indexed) | Session-scoped | Large contexts (GitHub diffs, defects) | ~500 tokens (index summary) |
| **Total** | - | - | **Agent context budget** | **~3.5K tokens** |

**Remaining budget**: ~4.5K tokens for user input + agent response

---

## 📦 Context Offloading

### Problem
Large contexts exceed token limits:
- GitHub PR diffs: 10K-50K lines
- Defect lists: 100-500 defects
- Confluence pages: 20K-100K tokens

### Solution: Chunk + Index + Retrieve

#### Context Offloader

```python
# context/offloader.py

from pathlib import Path
from typing import List, Dict
import json
from datetime import datetime

class ContextOffloader:
    """
    Offload large contexts to files with indexing.
    
    Use Cases:
    - GitHub diff patches (>10K lines)
    - Large defect lists (>100 defects)
    - Confluence pages (>50K tokens)
    
    Strategy:
    - Chunk large content into manageable pieces
    - Create index file with metadata
    - Store chunks as separate files
    - Agent loads only relevant chunks on-demand
    """
    
    def __init__(self, base_path: Path):
        self._base_path = base_path
    
    def offload_large_context(
        self,
        content: str,
        context_type: str,
        session_id: str,
        chunk_size: int = 5000  # tokens
    ) -> Dict:
        """
        Offload large context to chunked files.
        
        Returns:
            Index metadata with chunk references
        """
        chunks = self._chunk_content(content, chunk_size)
        
        context_dir = self._base_path / session_id / context_type
        context_dir.mkdir(parents=True, exist_ok=True)
        
        # Save chunks
        chunk_files = []
        for i, chunk in enumerate(chunks):
            chunk_file = context_dir / f"chunk_{i:03d}.md"
            chunk_file.write_text(chunk)
            chunk_files.append({
                "file": str(chunk_file),
                "summary": self._summarize_chunk(chunk),
                "line_range": self._get_line_range(chunk, i),
                "token_count": self._estimate_tokens(chunk)
            })
        
        # Create index
        index = {
            "context_type": context_type,
            "total_chunks": len(chunks),
            "total_tokens": sum(c["token_count"] for c in chunk_files),
            "chunks": chunk_files,
            "created_at": datetime.now().isoformat()
        }
        
        index_file = context_dir / "index.json"
        index_file.write_text(json.dumps(index, indent=2))
        
        return index
    
    def _chunk_content(self, content: str, chunk_size: int) -> List[str]:
        """
        Smart chunking by logical boundaries.
        
        For code: chunk by functions/classes
        For text: chunk by paragraphs/sections
        For defects: chunk by defect ID
        """
        # Implementation: Semantic chunking based on content type
        pass
    
    def _summarize_chunk(self, chunk: str) -> str:
        """Generate brief summary of chunk (1-2 sentences)."""
        # Use LLM to summarize
        pass
    
    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count (rough: 1 token ≈ 4 chars)."""
        return len(text) // 4
```

#### Context Retriever

```python
# context/retriever.py

from pathlib import Path
from typing import List, Dict
import json

class ContextRetriever:
    """
    Retrieve relevant context chunks on-demand.
    
    Design:
    - Load index file
    - Use semantic search to find relevant chunks
    - Return only necessary chunks to agent
    """
    
    def retrieve_relevant_chunks(
        self,
        query: str,
        index_path: Path,
        max_chunks: int = 3,
        max_tokens: int = 2000
    ) -> List[str]:
        """
        Retrieve most relevant chunks for query.
        
        Args:
            query: User query or agent task
            index_path: Path to index.json
            max_chunks: Maximum number of chunks to return
            max_tokens: Maximum total tokens to return
        
        Returns:
            List of chunk contents
        """
        index = json.loads(index_path.read_text())
        
        # Rank chunks by relevance to query
        ranked_chunks = self._rank_chunks(query, index["chunks"])
        
        # Load top N chunks within token budget
        relevant_content = []
        total_tokens = 0
        
        for chunk_meta in ranked_chunks:
            if len(relevant_content) >= max_chunks:
                break
            if total_tokens + chunk_meta["token_count"] > max_tokens:
                break
            
            chunk_content = Path(chunk_meta["file"]).read_text()
            relevant_content.append(chunk_content)
            total_tokens += chunk_meta["token_count"]
        
        return relevant_content
    
    def _rank_chunks(
        self,
        query: str,
        chunks: List[Dict]
    ) -> List[Dict]:
        """
        Rank chunks by relevance to query.
        
        Strategy:
        - Use embedding similarity (if available)
        - Use keyword matching (fallback)
        - Use chunk summaries for quick filtering
        """
        # Implementation: Semantic ranking
        pass
```

### Offloading Strategy

```python
def should_offload_context(content: str) -> bool:
    """
    Decide if content should be offloaded.
    
    Threshold: 10K tokens (~40K characters)
    """
    estimated_tokens = len(content) / 4
    return estimated_tokens > 10000

# Usage in orchestrator
if should_offload_context(github_diff):
    index = offloader.offload_large_context(
        content=github_diff,
        context_type="github_diff",
        session_id=session_id
    )
    agent_input = f"Analyze GitHub diff (see index: {index['index_path']})"
else:
    agent_input = f"Analyze GitHub diff:\n{github_diff}"
```

---

## 🤝 Agent Coordination

### Orchestrator Design

```python
# core/orchestrator.py

from typing import AsyncGenerator, Dict
from agents import Runner
from agents.extensions.memory import SQLAlchemySession

class QAAssistantOrchestrator:
    """
    Main orchestrator for QA Assistant.
    
    Design:
    - Route commands to appropriate agents
    - Manage memory (short/long-term)
    - Handle context offloading
    - Support pause/resume
    """
    
    def __init__(self, session_id: str):
        self._session_id = session_id
        self._short_memory = ShortTermMemory(max_turns=10)
        self._long_memory = LongTermMemory(persist_directory="./memory")
        self._context_offloader = ContextOffloader(Path("./context"))
        self._context_retriever = ContextRetriever()
        
        # Agent-scoped sessions (reuse existing pattern)
        self._agent_sessions = {}
    
    async def process_command(
        self,
        command: str,
        user_input: str
    ) -> AsyncGenerator[str, None]:
        """
        Process user command with streaming response.
        
        Commands:
        - /generate-qa-plan
        - /review-qa-plan
        - /refactor-qa-plan
        - /analyze-defects
        """
        
        # 1. Check if context needs offloading
        if self._should_offload_context(user_input):
            yield "📦 Context is large, creating index...\n"
            context_index = await self._offload_context(user_input)
            user_input = self._replace_with_index_reference(
                user_input, context_index
            )
        
        # 2. Retrieve relevant long-term memory
        relevant_memories = self._long_memory.retrieve_relevant(
            query=user_input,
            filter_metadata={"session_id": self._session_id}
        )
        
        # 3. Build agent context
        agent_context = self._build_agent_context(
            user_input=user_input,
            short_memory=self._short_memory.get_recent_context(),
            long_memory=relevant_memories
        )
        
        # 4. Route to appropriate agent
        if command == "/generate-qa-plan":
            async for chunk in self._run_qa_plan_agent(agent_context):
                yield chunk
        elif command == "/review-qa-plan":
            async for chunk in self._run_review_agent(agent_context):
                yield chunk
        elif command == "/refactor-qa-plan":
            async for chunk in self._run_refactor_agent(agent_context):
                yield chunk
        elif command == "/analyze-defects":
            async for chunk in self._run_defect_analysis_agent(agent_context):
                yield chunk
        
        # 5. Update memories
        await self._update_memories(user_input, response)
    
    def _build_agent_context(
        self,
        user_input: str,
        short_memory: List[ConversationTurn],
        long_memory: List[Dict]
    ) -> Dict:
        """
        Build agent context with priority:
        1. Current user input (always included)
        2. Last 3 conversation turns (short memory)
        3. Top 2 relevant long-term memories
        4. Offloaded context index (if exists)
        
        Total budget: ~8K tokens (leave room for response)
        """
        context_parts = []
        
        # Priority 1: User input
        context_parts.append(f"User: {user_input}")
        
        # Priority 2: Recent conversation
        for turn in short_memory[-3:]:
            context_parts.append(f"{turn.role}: {turn.content}")
        
        # Priority 3: Relevant memories
        for memory in long_memory[:2]:
            context_parts.append(f"[Memory] {memory['content']}")
        
        return {
            "prompt": "\n\n".join(context_parts),
            "mcp_servers": self._mcp_servers,
            "storage_service": self._storage_service
        }
    
    async def _run_qa_plan_agent(
        self,
        context: Dict
    ) -> AsyncGenerator[str, None]:
        """Run QA plan generation agent."""
        
        # Create agent-scoped session (reuse existing pattern)
        session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.QA_PLAN
        )
        
        # Create agent with MCP tools
        agent = create_qa_plan_agent(
            mcp_servers=context["mcp_servers"],
            storage_service=context["storage_service"],
            session_id=self._session_id
        )
        
        # Stream response
        stream = Runner.run_streamed(
            agent,
            context["prompt"],
            session=session
        )
        
        async for event in stream:
            if event.type == "text_delta":
                yield event.data
```

### Agent Isolation Pattern

**Reuse existing pattern from `qa_plan_orchestrator.py`**:

```python
# Each agent gets isolated session
draft_session = create_agent_scoped_session(
    workflow_session_id=session_id,
    agent_type=AgentType.DRAFT
)

eval_session = create_agent_scoped_session(
    workflow_session_id=session_id,
    agent_type=AgentType.EVALUATION
)

refactor_session = create_agent_scoped_session(
    workflow_session_id=session_id,
    agent_type=AgentType.REFACTOR
)
```

**Session ID format**:
- Workflow session: `qa-assistant-abc123`
- Draft agent: `qa-assistant-abc123::draft`
- Review agent: `qa-assistant-abc123::review`
- Refactor agent: `qa-assistant-abc123::refactor`

**Shared artifacts**:
- All agents use same `session_id` for artifact storage
- Artifacts stored at: `output/qa_plans/{session_id}/`

---

## ⏸️ Human-in-the-Loop

### Session State Management

```python
# core/session_manager.py

from enum import Enum
from dataclasses import dataclass
from typing import List, Dict
import json
from pathlib import Path

class SessionState(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    WAITING_FOR_INPUT = "waiting_for_input"
    COMPLETED = "completed"

@dataclass
class SessionSnapshot:
    """Snapshot of session state for pause/resume."""
    session_id: str
    state: SessionState
    current_workflow: str  # e.g., "generate-qa-plan"
    current_step: int
    short_memory: List[ConversationTurn]
    pending_artifacts: List[str]
    metadata: Dict

class SessionManager:
    """
    Manage session lifecycle for human-in-the-loop.
    
    Features:
    - Pause at any point
    - Save session snapshot
    - Resume from snapshot
    - Handle user approval gates
    """
    
    def __init__(self, snapshot_dir: Path):
        self._snapshot_dir = snapshot_dir
        self._snapshot_dir.mkdir(parents=True, exist_ok=True)
    
    def pause_session(
        self,
        session_id: str,
        orchestrator: QAAssistantOrchestrator
    ) -> SessionSnapshot:
        """Pause session and save snapshot."""
        snapshot = SessionSnapshot(
            session_id=session_id,
            state=SessionState.PAUSED,
            current_workflow=orchestrator._current_workflow,
            current_step=orchestrator._current_step,
            short_memory=orchestrator._short_memory.get_all(),
            pending_artifacts=orchestrator._get_pending_artifacts(),
            metadata={
                "paused_at": datetime.now().isoformat(),
                "user_id": orchestrator._user_id
            }
        )
        
        # Save to disk
        snapshot_file = self._snapshot_dir / f"{session_id}.json"
        snapshot_file.write_text(json.dumps(snapshot.__dict__, indent=2))
        
        return snapshot
    
    def resume_session(
        self,
        session_id: str
    ) -> SessionSnapshot:
        """Resume from saved snapshot."""
        snapshot_file = self._snapshot_dir / f"{session_id}.json"
        
        if not snapshot_file.exists():
            raise ValueError(f"No snapshot found for session: {session_id}")
        
        snapshot_data = json.loads(snapshot_file.read_text())
        snapshot = SessionSnapshot(**snapshot_data)
        
        return snapshot
    
    def list_paused_sessions(self) -> List[str]:
        """List all paused sessions."""
        return [
            f.stem for f in self._snapshot_dir.glob("*.json")
        ]
```

### Pause/Resume Tools

```python
# tools/pause_resume_tools.py

from pydantic import BaseModel, Field

class PauseSessionInput(BaseModel):
    """Input for pause_session tool."""
    reason: str = Field(
        ...,
        description="Reason for pausing (e.g., 'waiting for user input')"
    )

class PauseSessionOutput(BaseModel):
    """Output for pause_session tool."""
    success: bool
    session_id: str
    message: str

def create_pause_resume_tools(session_manager: SessionManager):
    """Create pause/resume tools for agents."""
    
    def pause_session(reason: str) -> PauseSessionOutput:
        """Pause current session and save state."""
        try:
            snapshot = session_manager.pause_session(
                session_id=current_session_id,
                orchestrator=current_orchestrator
            )
            return PauseSessionOutput(
                success=True,
                session_id=snapshot.session_id,
                message=f"Session paused: {reason}"
            )
        except Exception as e:
            return PauseSessionOutput(
                success=False,
                session_id="",
                message=f"Failed to pause: {str(e)}"
            )
    
    def resume_session(session_id: str) -> Dict:
        """Resume paused session."""
        try:
            snapshot = session_manager.resume_session(session_id)
            return {
                "success": True,
                "snapshot": snapshot,
                "message": f"Session resumed from step {snapshot.current_step}"
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"Failed to resume: {str(e)}"
            }
    
    return [pause_session, resume_session]
```

---

## 🔄 Workflow Examples

### /generate-qa-plan Workflow

```python
# workflows/generate_qa_plan.py

from typing import AsyncGenerator

async def generate_qa_plan_workflow(
    orchestrator: QAAssistantOrchestrator,
    user_input: str
) -> AsyncGenerator[str, None]:
    """
    Generate QA plan workflow.
    
    Steps:
    1. Parse user input (Confluence link, Figma link, GitHub PR)
    2. Fetch materials via MCP
    3. Offload large contexts if needed
    4. Generate QA plan with agent
    5. Save as artifact
    6. Return markdown report
    """
    
    # Step 1: Parse input
    yield "📋 Parsing your input...\n"
    materials = await parse_user_input(user_input)
    
    # Step 2: Fetch materials
    if materials.get("confluence_url"):
        yield "🔍 Fetching design docs from Confluence...\n"
        confluence_doc = await fetch_confluence(materials["confluence_url"])
    
    if materials.get("figma_url"):
        yield "🎨 Fetching Figma designs...\n"
        figma_data = await fetch_figma(materials["figma_url"])
    
    if materials.get("github_pr_url"):
        yield "💻 Fetching GitHub PR...\n"
        github_pr = await fetch_github_pr(materials["github_pr_url"])
    
    # Step 3: Check context size
    total_context = "\n\n".join([
        confluence_doc or "",
        figma_data or "",
        github_pr or ""
    ])
    
    if orchestrator._should_offload_context(total_context):
        yield "📦 Context is large, creating index...\n"
        context_index = await orchestrator._offload_context(
            content=total_context,
            context_type="source_materials",
            session_id=orchestrator._session_id
        )
        agent_input = (
            f"Generate QA plan using materials from index: "
            f"{context_index['index_path']}\n\n"
            f"User request: {user_input}"
        )
    else:
        agent_input = (
            f"Generate QA plan based on:\n\n"
            f"{total_context}\n\n"
            f"User request: {user_input}"
        )
    
    # Step 4: Run agent
    yield "\n🤖 Generating QA plan...\n\n"
    response_content = ""
    async for chunk in orchestrator._run_qa_plan_agent({
        "prompt": agent_input,
        "mcp_servers": orchestrator._mcp_servers,
        "storage_service": orchestrator._storage_service
    }):
        yield chunk
        response_content += chunk
    
    # Step 5: Save artifact
    yield "\n\n💾 Saving QA plan as artifact...\n"
    artifact_path = await orchestrator._storage_service.save_artifact(
        session_id=orchestrator._session_id,
        document_type="qa_plan",
        content=response_content,
        filename="qa_plan.md"
    )
    
    yield f"✅ QA plan saved to: {artifact_path}\n"
    yield f"📥 Download: /download qa_plan\n"
```

### /review-qa-plan Workflow

```python
# workflows/review_qa_plan.py

async def review_qa_plan_workflow(
    orchestrator: QAAssistantOrchestrator,
    user_input: str
) -> AsyncGenerator[str, None]:
    """
    Review QA plan workflow.
    
    Steps:
    1. Load existing QA plan from artifacts
    2. Parse review criteria from user input
    3. Run review agent
    4. Save review document
    5. Return markdown report
    """
    
    # Step 1: Load QA plan
    yield "📂 Loading QA plan...\n"
    qa_plan = await orchestrator._storage_service.load_artifact(
        session_id=orchestrator._session_id,
        document_type="qa_plan"
    )
    
    if not qa_plan.success:
        yield f"❌ Error: {qa_plan.message}\n"
        return
    
    # Step 2: Build review prompt
    review_prompt = (
        f"Review the following QA plan:\n\n"
        f"{qa_plan.content}\n\n"
        f"Review criteria: {user_input}\n\n"
        f"Provide detailed feedback on:\n"
        f"- Completeness\n"
        f"- Test coverage\n"
        f"- Risk areas\n"
        f"- Suggestions for improvement"
    )
    
    # Step 3: Run review agent
    yield "\n🔍 Reviewing QA plan...\n\n"
    review_content = ""
    async for chunk in orchestrator._run_review_agent({
        "prompt": review_prompt,
        "mcp_servers": orchestrator._mcp_servers,
        "storage_service": orchestrator._storage_service
    }):
        yield chunk
        review_content += chunk
    
    # Step 4: Save review
    yield "\n\n💾 Saving review document...\n"
    artifact_path = await orchestrator._storage_service.save_artifact(
        session_id=orchestrator._session_id,
        document_type="review",
        content=review_content,
        filename="qa_plan_review.md"
    )
    
    yield f"✅ Review saved to: {artifact_path}\n"
    yield f"📥 Download: /download review\n"
```

### /refactor-qa-plan Workflow

```python
# workflows/refactor_qa_plan.py

async def refactor_qa_plan_workflow(
    orchestrator: QAAssistantOrchestrator,
    user_input: str
) -> AsyncGenerator[str, None]:
    """
    Refactor QA plan workflow.
    
    Steps:
    1. Load QA plan and review document
    2. Parse additional materials from user input
    3. Run refactor agent
    4. Save refined plan
    5. Return markdown report
    """
    
    # Step 1: Load artifacts
    yield "📂 Loading QA plan and review...\n"
    qa_plan = await orchestrator._storage_service.load_artifact(
        session_id=orchestrator._session_id,
        document_type="qa_plan"
    )
    review = await orchestrator._storage_service.load_artifact(
        session_id=orchestrator._session_id,
        document_type="review"
    )
    
    # Step 2: Parse additional materials
    materials = await parse_user_input(user_input)
    additional_context = await fetch_additional_materials(materials)
    
    # Step 3: Build refactor prompt
    refactor_prompt = (
        f"Refactor the QA plan based on review feedback:\n\n"
        f"Original QA Plan:\n{qa_plan.content}\n\n"
        f"Review Feedback:\n{review.content}\n\n"
        f"Additional Materials:\n{additional_context}\n\n"
        f"User Instructions: {user_input}"
    )
    
    # Step 4: Run refactor agent
    yield "\n🔧 Refactoring QA plan...\n\n"
    refined_content = ""
    async for chunk in orchestrator._run_refactor_agent({
        "prompt": refactor_prompt,
        "mcp_servers": orchestrator._mcp_servers,
        "storage_service": orchestrator._storage_service
    }):
        yield chunk
        refined_content += chunk
    
    # Step 5: Save refined plan
    yield "\n\n💾 Saving refined QA plan...\n"
    artifact_path = await orchestrator._storage_service.save_artifact(
        session_id=orchestrator._session_id,
        document_type="refined_plan",
        content=refined_content,
        filename="qa_plan_refined.md"
    )
    
    yield f"✅ Refined plan saved to: {artifact_path}\n"
    yield f"📥 Download: /download refined_plan\n"
```

---

## 🎨 Design Decisions

### 1. Memory Architecture

**Decision**: Three-tier memory system (short-term, long-term, offloaded)

**Rationale**:
- **Short-term**: Fast access to recent context (in-memory deque)
- **Long-term**: Semantic search across sessions (vector DB)
- **Offloaded**: Handle contexts that exceed token limits (file system)

**Trade-offs**:
- ✅ Efficient token budget management
- ✅ Scalable to large contexts
- ❌ Additional complexity in context assembly
- ❌ Requires vector DB setup (ChromaDB)

### 2. Agent Isolation

**Decision**: Reuse existing agent-scoped session pattern

**Rationale**:
- Already implemented and tested
- Proven isolation between agents
- Shared artifact access works well

**Trade-offs**:
- ✅ No new infrastructure needed
- ✅ Consistent with existing codebase
- ✅ Easy to debug and maintain
- ❌ None identified

### 3. Context Offloading

**Decision**: Chunk + Index + Retrieve pattern

**Rationale**:
- Large contexts (GitHub diffs, defect lists) exceed token limits
- Agents can retrieve only relevant chunks
- Summaries in index enable quick filtering

**Trade-offs**:
- ✅ Handles arbitrarily large contexts
- ✅ Reduces token usage
- ✅ Improves response quality (focused context)
- ❌ Requires chunking logic (semantic boundaries)
- ❌ Potential for missing relevant chunks

### 4. Streaming Responses

**Decision**: Use OpenAI Agent SDK's `Runner.run_streamed()`

**Rationale**:
- Real-time feedback improves UX
- Human-in-the-loop requires streaming
- Already supported by SDK

**Trade-offs**:
- ✅ Better user experience
- ✅ Enables pause/resume
- ❌ More complex error handling
- ❌ Requires async/await throughout

### 5. Tool Integration

**Decision**: Reuse existing MCP tools and artifact tools

**Rationale**:
- Confluence, GitHub, Context7 already integrated
- Artifact storage already working
- No need to reinvent the wheel

**Trade-offs**:
- ✅ Faster development
- ✅ Proven reliability
- ✅ Consistent API
- ❌ Limited to existing MCP servers (need Figma MCP)

### 6. Session Management

**Decision**: Snapshot-based pause/resume

**Rationale**:
- Simple to implement (JSON serialization)
- Easy to debug (human-readable snapshots)
- Supports arbitrary pause points

**Trade-offs**:
- ✅ Flexible pause/resume
- ✅ Easy to inspect state
- ❌ Requires careful state management
- ❌ Potential for stale snapshots

---

## 📊 Token Budget Allocation

### Context Window Budget (GPT-4: 128K tokens)

| Component | Tokens | Percentage | Priority |
|-----------|--------|------------|----------|
| **System Prompt** | 1,000 | 0.8% | Critical |
| **Short-term Memory** | 2,000 | 1.6% | High |
| **Long-term Memory** | 1,000 | 0.8% | Medium |
| **Offloaded Context** | 500 | 0.4% | Low |
| **User Input** | 2,000 | 1.6% | Critical |
| **Agent Response** | 4,000 | 3.1% | Critical |
| **Tool Outputs** | 2,000 | 1.6% | High |
| **Reserved** | 115,500 | 90.2% | - |

**Total Used**: ~12,500 tokens (~10% of context window)  
**Reserved**: ~115,500 tokens (for large tool outputs, extended conversations)

### Offloading Thresholds

| Content Type | Threshold | Strategy |
|--------------|-----------|----------|
| **GitHub Diff** | 10K tokens | Chunk by file/function |
| **Defect List** | 5K tokens | Chunk by defect ID (50 defects/chunk) |
| **Confluence Page** | 15K tokens | Chunk by section/heading |
| **Figma Data** | 8K tokens | Chunk by frame/component |

---

## 🚀 Next Steps

### Phase 1: Foundation (Week 1)

#### 1.1 Memory Management
- [ ] Implement `ShortTermMemory` class
  - Deque-based buffer
  - Token counting
  - Eviction logic
- [ ] Implement `LongTermMemory` class
  - ChromaDB integration
  - Embedding generation (OpenAI)
  - Semantic search
- [ ] Write tests for memory components
  - Unit tests for short-term memory
  - Integration tests for long-term memory

#### 1.2 Context Offloading
- [ ] Implement `ContextOffloader` class
  - Chunking logic (semantic boundaries)
  - Index generation
  - File storage
- [ ] Implement `ContextRetriever` class
  - Index loading
  - Chunk ranking
  - Token budget management
- [ ] Write tests for context offloading
  - Test chunking strategies
  - Test retrieval accuracy

#### 1.3 Session Management
- [ ] Implement `SessionManager` class
  - Snapshot creation
  - Snapshot loading
  - State restoration
- [ ] Implement pause/resume tools
  - `pause_session` tool
  - `resume_session` tool
- [ ] Write tests for session management
  - Test pause/resume cycle
  - Test state persistence

### Phase 2: Agent Layer (Week 2)

#### 2.1 Orchestrator
- [ ] Implement `QAAssistantOrchestrator` class
  - Command routing
  - Memory management integration
  - Context offloading integration
  - Agent coordination
- [ ] Implement agent factory functions
  - `create_qa_plan_agent()`
  - `create_review_agent()`
  - `create_refactor_agent()`
  - `create_defect_analysis_agent()`
- [ ] Write tests for orchestrator
  - Test command routing
  - Test memory integration
  - Test context offloading

#### 2.2 Workflows
- [ ] Implement `/generate-qa-plan` workflow
  - Material fetching (Confluence, GitHub, Figma)
  - Context offloading (if needed)
  - Agent execution
  - Artifact saving
- [ ] Implement `/review-qa-plan` workflow
  - Artifact loading
  - Review execution
  - Review saving
- [ ] Implement `/refactor-qa-plan` workflow
  - Multi-artifact loading
  - Refactor execution
  - Refined plan saving
- [ ] Write tests for workflows
  - End-to-end workflow tests
  - Mock MCP tools
  - Verify artifact outputs

### Phase 3: Integration & Polish (Week 3)

#### 3.1 Chat Interface
- [ ] Implement CLI chat interface
  - Command parsing
  - Streaming response display
  - Pause/resume commands
- [ ] Implement web UI (optional)
  - Chat widget
  - Artifact viewer
  - Download buttons

#### 3.2 Export Tools
- [ ] Implement markdown export
  - Download artifact as .md file
- [ ] Implement PDF export (optional)
  - Convert markdown to PDF
  - Styling and formatting

#### 3.3 Documentation
- [ ] Write TDD design docs
  - `1_MEMORY_MANAGEMENT_TDD_DESIGN.md`
  - `2_CONTEXT_OFFLOADING_TDD_DESIGN.md`
  - `3_WORKFLOW_ORCHESTRATION_TDD_DESIGN.md`
- [ ] Write user guide
  - How to use slash commands
  - How to pause/resume
  - How to export artifacts
- [ ] Write developer guide
  - How to add new workflows
  - How to add new agents
  - How to extend memory system

#### 3.4 Testing & Validation
- [ ] Integration tests
  - Full workflow tests
  - Multi-agent coordination tests
  - Memory persistence tests
- [ ] Performance tests
  - Token budget validation
  - Response time benchmarks
  - Concurrent session tests
- [ ] User acceptance testing
  - Real-world QA plan generation
  - Review and refactor cycles
  - Defect analysis

---

## ❓ Open Questions

### 1. User Interface
**Question**: CLI-based chat interface, web UI, or both?

**Options**:
- **CLI only**: Faster to implement, good for power users
- **Web UI only**: Better UX, easier for non-technical users
- **Both**: Maximum flexibility, more development effort

**Recommendation**: Start with CLI, add web UI in Phase 3 if needed

### 2. Deployment
**Question**: Local deployment or server-based?

**Options**:
- **Local**: Easier setup, no server costs, data privacy
- **Server**: Centralized, multi-user support, easier updates
- **Hybrid**: Local CLI + optional server backend

**Recommendation**: Local deployment initially, server option later

### 3. Figma Integration
**Question**: Do you need Figma MCP integration?

**Options**:
- **Yes**: Add Figma MCP server for design spec fetching
- **No**: Use manual file upload for Figma exports
- **Later**: Defer to Phase 2 or 3

**Recommendation**: Clarify if Figma is critical for MVP

### 4. Export Formats
**Question**: Markdown only or PDF as well?

**Options**:
- **Markdown only**: Simple, lightweight, version-control friendly
- **Markdown + PDF**: Better for sharing with non-technical stakeholders
- **Markdown + HTML**: Easier to implement than PDF

**Recommendation**: Start with markdown, add PDF in Phase 3

### 5. Integration vs Standalone
**Question**: Integrate into `qanalyst` or create standalone service?

**Options**:
- **Integrate**: Reuse existing infrastructure, single codebase
- **Standalone**: Cleaner separation, easier to deploy independently
- **Hybrid**: Shared libraries, separate entry points

**Recommendation**: Integrate into `qanalyst` to reuse existing tools

---

## 📚 References

### Existing Codebase
- `qm_app/services/qa_service/qa_plan_service/orchestration/session_manager.py`
  - Agent-scoped session pattern
  - SQLAlchemy session management
- `qm_app/services/qa_service/qa_plan_service/orchestration/qa_plan_orchestrator.py`
  - Multi-agent workflow orchestration
  - MCP integration
- `qm_app/services/shared/models/artifact.py`
  - Artifact tool models
- `qm_app/services/qa_service/qa_plan_service/storage/artifact_storage_service.py`
  - Artifact storage implementation

### External Dependencies
- **OpenAI Agent SDK**: https://github.com/openai/agent-sdk
- **ChromaDB**: https://www.trychroma.com/
- **MCP Protocol**: https://modelcontextprotocol.io/

### Design Patterns
- **Agent-scoped sessions**: Isolate conversation history per agent
- **Artifact sharing**: Share outputs via storage service
- **Context offloading**: Chunk + Index + Retrieve pattern
- **Memory hierarchy**: Short-term (deque) + Long-term (vector DB)

---

## 🎯 Success Criteria

### MVP (Minimum Viable Product)
- [ ] User can chat with QA assistant via CLI
- [ ] `/generate-qa-plan` workflow works end-to-end
- [ ] `/review-qa-plan` workflow works end-to-end
- [ ] `/refactor-qa-plan` workflow works end-to-end
- [ ] Artifacts are saved and can be downloaded
- [ ] Large contexts are offloaded automatically
- [ ] Session can be paused and resumed

### Phase 1 Complete
- [ ] Memory management implemented and tested
- [ ] Context offloading implemented and tested
- [ ] Session management implemented and tested
- [ ] All unit tests passing

### Phase 2 Complete
- [ ] All workflows implemented and tested
- [ ] Agent coordination working correctly
- [ ] MCP tools integrated (Confluence, GitHub)
- [ ] All integration tests passing

### Phase 3 Complete
- [ ] CLI interface polished and user-friendly
- [ ] Documentation complete (TDD, user guide, dev guide)
- [ ] Performance benchmarks met
- [ ] User acceptance testing passed

---

## 📝 Notes

### Design Philosophy
- **Functional style**: Pure functions, immutable data structures
- **Composability**: Small, reusable components
- **Testability**: TDD approach, comprehensive test coverage
- **Observability**: Structured logging, clear error messages
- **Maintainability**: Clear documentation, consistent patterns

### Reuse Existing Patterns
- Agent-scoped sessions (`session_id::agent_type`)
- Artifact storage service
- MCP tool integration
- Streaming response handling
- Pydantic models for tool I/O

### New Patterns to Introduce
- Three-tier memory system
- Context offloading with indexing
- Snapshot-based pause/resume
- Command routing with slash commands

---

**End of Spike Document**
