"""
QA Agent Retrieval - RAG Search for QA Plan Context
IMPORTANT: After testing, seems that it's not good when do rag research when it's on the very beginning of the process.
Because for some issues, it's hard to tell the meaning of the feature.

This module provides RAG-based retrieval of related test points and RCA context
from the Weaviate knowledge base. The LLM agent rewrites natural language input
into targeted search queries (max 3) and returns the aggregated artifacts.

Features:
- Multi-query RAG search with hybrid (vector + keyword) retrieval
- Two-stage re-ranking: category-based filtering + LLM semantic scoring
- Configurable top-k results (default: 3-5 most relevant)

Purpose: Evaluate RAG retrieval quality for QA plan generation.

Usage:
    from qm_app.services.shared.spikes.qa_plan_spike.qa_agent_retrieval import (
        retrieve_qa_context,
        RetrievalResult,
    )

    result = await retrieve_qa_context(
        "Creating QA plan for BCIN-6634 Optimize modern grid layout",
        enable_reranking=True,
        top_k=3
    )
"""

import asyncio
import json
import os
from typing import List, Optional

from pydantic import BaseModel, Field
from agents import Agent, Runner, function_tool

# Import shared utilities
from qm_app.services.shared import SimpleModelFactory


def setup_tracing():
    """Initialize Langfuse tracing (optional)."""
    try:
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client

        OpenAIAgentsInstrumentor().instrument()
        langfuse = get_client()
        print("✅ Langfuse tracing enabled")
        return langfuse
    except (ImportError, AttributeError) as e:
        print(f"⚠️  Langfuse tracing not available: {e}")
        return None

# =============================================================================
# Data Models
# =============================================================================


class RAGArtifact(BaseModel):
    """A single artifact retrieved from RAG search."""

    content: str = Field(description="Document content/text (truncated)")
    category: list[str] = Field(default_factory=list, description="Category tags")
    severity: Optional[str] = Field(default=None, description="Severity level")
    related_issues: list[str] = Field(
        default_factory=list, description="Related JIRA issue keys"
    )
    score: Optional[float] = Field(default=None, description="Relevance score")


class RetrievalResult(BaseModel):
    """Output from the retrieval agent."""

    rewritten_queries: list[str] = Field(
        default_factory=list,
        description="Queries rewritten by the LLM for RAG search",
    )
    feature_title: str = Field(
        default="",
        description="Extracted feature title from user input (without 'Creating QA plan for' prefix and issue key)",
    )
    artifacts: list[RAGArtifact] = Field(
        default_factory=list,
        description="Retrieved RAG artifacts",
    )
    total_results: int = Field(default=0, description="Total artifacts retrieved")
    success: bool = Field(default=True, description="Whether retrieval succeeded")
    error_message: Optional[str] = Field(
        default=None, description="Error details if failed"
    )
    reranking_applied: bool = Field(
        default=False, description="Whether re-ranking was applied"
    )


# =============================================================================
# Re-Ranking Logic - Two-Stage Filtering & Scoring
# =============================================================================


class ReRankingStrategy:
    """
    Two-stage re-ranking strategy for RAG artifacts:

    Stage 1: Category-Based Filtering
    - Analyze query intent to identify relevant categories
    - Boost artifacts matching identified categories
    - Filter out clearly irrelevant categories

    Stage 2: LLM Semantic Scoring
    - Use LLM to score semantic relevance (1-10)
    - Consider: component match, symptom similarity, feature domain overlap
    - Return top-k most relevant artifacts

    Design Philosophy:
    - Stage 1 is fast and reduces noise (category matching is O(1))
    - Stage 2 is slower but highly accurate (LLM semantic understanding)
    - Combined approach balances precision, recall, and latency
    """

    # Category relevance scoring weights
    CATEGORY_EXACT_MATCH_BOOST = 2.0  # Exact category match
    CATEGORY_PARTIAL_MATCH_BOOST = 1.3  # Partial category match
    CATEGORY_MISMATCH_PENALTY = 0.5  # Completely unrelated category

    @staticmethod
    async def rerank_artifacts(
        query: str,
        artifacts: list[RAGArtifact],
        top_k: int = 3,
        use_llm: bool = True,
        model=None,
    ) -> list[RAGArtifact]:
        """
        Re-rank artifacts using two-stage approach.

        Args:
            query: Original user query
            artifacts: Retrieved artifacts from RAG search
            top_k: Number of top results to return (default: 3)
            use_llm: Whether to use LLM semantic scoring (default: True)
            model: LLM model instance (required if use_llm=True)

        Returns:
            Re-ranked list of top-k most relevant artifacts
        """
        if not artifacts:
            return []

        # Stage 1: Category-based scoring
        artifacts_with_category_score = ReRankingStrategy._apply_category_scoring(
            query, artifacts
        )

        # Stage 2: LLM semantic scoring (if enabled)
        if use_llm and model:
            reranked = await ReRankingStrategy._apply_llm_scoring(
                query, artifacts_with_category_score, model
            )
        else:
            # Fallback: Sort by category score only
            reranked = sorted(
                artifacts_with_category_score,
                key=lambda x: x[1],  # category_score
                reverse=True,
            )

        # Return top-k
        return [artifact for artifact, _ in reranked[:top_k]]

    @staticmethod
    def _apply_category_scoring(
        query: str, artifacts: list[RAGArtifact]
    ) -> list[tuple[RAGArtifact, float]]:
        """
        Stage 1: Assign category relevance scores to each artifact.

        Strategy:
        1. Extract key domain terms from query (e.g., "Modern Grid", "dashboard", "filter")
        2. For each artifact, score based on category overlap
        3. Boost artifacts with highly relevant categories, penalize mismatches

        Args:
            query: User query text
            artifacts: List of RAG artifacts

        Returns:
            List of (artifact, category_score) tuples
        """
        query_lower = query.lower()

        # Extract domain keywords from query
        domain_keywords = ReRankingStrategy._extract_domain_keywords(query_lower)

        scored_artifacts = []
        for artifact in artifacts:
            category_score = ReRankingStrategy._calculate_category_score(
                artifact.category, domain_keywords
            )
            scored_artifacts.append((artifact, category_score))

        return scored_artifacts

    @staticmethod
    def _extract_domain_keywords(query_text: str) -> set[str]:
        """
        Extract domain-specific keywords from query text.

        Examples:
        - "Modern Grid layout" → {"modern", "grid", "layout"}
        - "dashboard filter editing" → {"dashboard", "filter", "editing"}
        - "Embed SDK rendering" → {"embed", "sdk", "rendering"}
        """
        # High-signal technical keywords (exclude generic words like "for", "the", etc.)
        stopwords = {
            "creating", "qa", "plan", "for", "the", "in", "to", "a", "an", "and",
            "or", "of", "with", "from", "by", "at", "on", "support", "ability",
        }

        words = query_text.lower().split()
        keywords = {
            word.strip(".,;:!?()[]{}\"'")
            for word in words
            if len(word) > 3 and word not in stopwords
        }

        return keywords

    @staticmethod
    def _calculate_category_score(
        categories: list[str], domain_keywords: set[str]
    ) -> float:
        """
        Calculate relevance score based on category-keyword overlap.

        Scoring Logic:
        - Exact keyword match in category → EXACT_MATCH_BOOST
        - Partial keyword match → PARTIAL_MATCH_BOOST
        - No match → MISMATCH_PENALTY

        Args:
            categories: List of category tags for the artifact
            domain_keywords: Set of domain keywords from query

        Returns:
            Category relevance score (higher = more relevant)
        """
        if not categories:
            return 1.0  # Neutral score for uncategorized

        max_score = 1.0
        for category in categories:
            category_lower = category.lower()

            # Check for exact keyword matches
            exact_matches = sum(
                1 for keyword in domain_keywords if keyword in category_lower
            )

            if exact_matches >= 2:
                # Multiple keyword matches = highly relevant
                max_score = max(max_score, ReRankingStrategy.CATEGORY_EXACT_MATCH_BOOST)
            elif exact_matches == 1:
                # Single keyword match = partially relevant
                max_score = max(max_score, ReRankingStrategy.CATEGORY_PARTIAL_MATCH_BOOST)

        return max_score

    @staticmethod
    async def _apply_llm_scoring(
        query: str,
        artifacts_with_scores: list[tuple[RAGArtifact, float]],
        model,
    ) -> list[tuple[RAGArtifact, float]]:
        """
        Stage 2: Use LLM to score semantic relevance of each artifact.

        The LLM evaluates:
        1. Component match (same technical area?)
        2. Symptom similarity (same bug pattern/behavior?)
        3. Feature domain overlap (same product/workflow?)

        Args:
            query: Original user query
            artifacts_with_scores: List of (artifact, category_score) tuples
            model: LLM model instance for scoring

        Returns:
            Re-ranked list of (artifact, combined_score) tuples
        """
        # Build scoring prompt
        prompt = ReRankingStrategy._build_scoring_prompt(query, artifacts_with_scores)

        try:
            # Call LLM for semantic scoring
            from agents import Runner, Agent

            scoring_agent = Agent(
                name="RelevanceScorer",
                model=model,
                instructions="""You are a relevance scoring expert. Score each artifact's 
                relevance to the query on a scale of 1-10 (1=irrelevant, 10=highly relevant).
                
                Criteria:
                1. Component match (same technical area/product)
                2. Symptom similarity (same bug behavior/pattern)
                3. Feature domain overlap (related functionality)
                
                Output ONLY a JSON array of scores: [score1, score2, score3, ...]
                """,
            )

            result = await Runner.run(scoring_agent, prompt)
            llm_scores = json.loads(result.final_output)

            # Combine category score + LLM score (weighted average)
            CATEGORY_WEIGHT = 0.3
            LLM_WEIGHT = 0.7

            combined_scores = []
            for i, (artifact, category_score) in enumerate(artifacts_with_scores):
                llm_score = llm_scores[i] if i < len(llm_scores) else 5.0

                # Normalize and combine scores
                combined_score = (
                    CATEGORY_WEIGHT * category_score + LLM_WEIGHT * (llm_score / 10.0)
                )
                combined_scores.append((artifact, combined_score))

            # Sort by combined score
            return sorted(combined_scores, key=lambda x: x[1], reverse=True)

        except Exception as e:
            # Fallback: Use category scores only
            print(f"LLM scoring failed: {e}, falling back to category scores")
            return sorted(artifacts_with_scores, key=lambda x: x[1], reverse=True)

    @staticmethod
    def _build_scoring_prompt(
        query: str, artifacts_with_scores: list[tuple[RAGArtifact, float]]
    ) -> str:
        """Build the LLM scoring prompt with query and artifact summaries."""
        artifact_list = "\n".join([
            f"{i + 1}. Category: {art.category}, Issues: {art.related_issues}, "
            f"Content: {art.content[:200]}..."
            for i, (art, _) in enumerate(artifacts_with_scores)
        ])

        return f"""Query: {query}

Artifacts to score:
{artifact_list}

Score each artifact's relevance (1-10) based on the query. Return JSON array: [score1, score2, ...]"""


# =============================================================================
# Query Tracker (module-level state for agent run)
# =============================================================================

_tracked_queries: list[str] = []


# =============================================================================
# Tool Definitions - RAG Search
# =============================================================================


@function_tool
async def search_related_test_points(query: str) -> str:
    """
    Search the RAG knowledge base for test points related to the query.

    Uses hybrid search (vector + keyword) via Weaviate to find relevant
    historical RCA context and test strategies. Use this to find existing
    test approaches for similar features or components.

    Args:
        query: Natural language search query describing the feature or
               component to find test points for (e.g., "Modern Grid
               layout optimization fit to container")

    Returns:
        JSON string with search results containing related test points,
        categories, and severity information.
    """
    from qm_app.services.qa_service.qa_assistant_agent.context.rca_search import (
        search_rca_context,
    )

    # Track the query for evaluation
    _tracked_queries.append(query)

    try:
        result = await search_rca_context(
            query=query,
            alpha=0.7,
            limit=3,
        )

        if not result.success:
            return json.dumps({
                "success": False,
                "error": result.error_message or "Search failed",
            })

        items = [
            {
                "content": item.content[:500],
                "category": item.category,
                "severity": item.severity,
                "related_issues": item.related_issues,
                "score": float(item.score) if item.score is not None else None,
            }
            for item in result.items
        ]

        return json.dumps({
            "success": True,
            "total_count": result.total_count,
            "items": items,
        })
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


# =============================================================================
# Agent Instructions
# =============================================================================


QA_RETRIEVAL_INSTRUCTION = """
You are a QA Context Retriever specialized in searching a RAG knowledge base
for test-relevant information to support QA plan creation.

## Your Task:
Given a natural language request about creating a QA plan for a feature,
1. Extract the feature title from the input
2. use the extracted feature title and execute it against the RAG knowledge base using the `search_related_test_points` tool.

## Feature Title Extraction:
From inputs like "Creating QA plan for BCIN-6634 Optimize the layout of the modern grid for less cut-offs",
extract ONLY the feature description: "Optimize the layout of the modern grid for less cut-offs"
- Remove the "Creating QA plan for" prefix
- Remove the issue key (e.g., BCIN-6634)
- Keep the entire feature description intact


## Execution:
1. Analyze the user input to understand the feature domain
2. Extract the feature title (as described above)
3. Call `search_related_test_points` for the feature title
4. Return the searched results with the feature title listed in `feature_title`

## Output:
Return a RetrievalResult with:
- `feature_title`: The extracted feature title (without prefix and issue key)
- `rewritten_queries`: empty list
- `artifacts`: All retrieved artifacts (deduplicated by content if needed)
- `total_results`: Total number of artifacts
- `success`: True if at least one search succeeded
"""


# =============================================================================
# Retrieval Agent
# =============================================================================


def create_qa_retrieval_agent(model) -> Agent:
    """
    Create the retrieval agent that searches RAG for QA context.

    Args:
        model: LLM model instance

    Returns:
        Agent configured for RAG retrieval
    """
    return Agent(
        name="QARetriever",
        model=model,
        instructions=QA_RETRIEVAL_INSTRUCTION,
        tools=[search_related_test_points],
        output_type=RetrievalResult,
    )


# =============================================================================
# Main Retrieval Function
# =============================================================================


async def retrieve_qa_context(
    user_input: str,
    model_name: str = "azure/5.1",
    enable_reranking: bool = True,
    top_k: int = 3,
    use_llm_reranking: bool = False,
) -> RetrievalResult:
    """
    Retrieve QA-relevant context from RAG for a given feature description.

    The LLM agent rewrites the input into targeted search queries and
    executes them against the Weaviate RAG knowledge base. Optionally
    applies two-stage re-ranking (category + LLM) to improve precision.

    Args:
        user_input: Natural language input describing the feature
                    (e.g., "Creating QA plan for BCIN-6634 Optimize modern grid layout")
        model_name: LLM model name (default: 'azure/5.1')
        enable_reranking: Whether to apply re-ranking (default: True)
        top_k: Number of top results to return after re-ranking (default: 3)
        use_llm_reranking: Whether to use LLM for Stage 2 scoring (default: False, 
                           uses category-only scoring for speed)

    Returns:
        RetrievalResult with rewritten queries and (optionally re-ranked) RAG artifacts
    """
    global _tracked_queries
    _tracked_queries = []  # Reset for this run

    bundle = SimpleModelFactory.create_model_bundle_v2(name=model_name)
    agent = create_qa_retrieval_agent(model=bundle.model)

    try:
        result = await Runner.run(agent, user_input)
        final_output = result.final_output

        # Parse output to RetrievalResult
        retrieval_result = None

        if isinstance(final_output, RetrievalResult):
            retrieval_result = final_output
        elif isinstance(final_output, dict):
            retrieval_result = RetrievalResult(**final_output)
        elif isinstance(final_output, str):
            try:
                data = json.loads(final_output)
                retrieval_result = RetrievalResult(**data)
            except (json.JSONDecodeError, ValueError):
                pass

        if retrieval_result is None:
            return RetrievalResult(
                rewritten_queries=list(_tracked_queries),
                success=False,
                error_message=f"Unexpected output type: {type(final_output).__name__}",
            )

        # Ensure tracked queries are included
        if not retrieval_result.rewritten_queries and _tracked_queries:
            retrieval_result.rewritten_queries = list(_tracked_queries)

        # Apply re-ranking if enabled and we have artifacts
        if enable_reranking and retrieval_result.artifacts:
            print(f"[Re-ranking] Original artifacts: {len(retrieval_result.artifacts)}")

            # Use extracted feature title for re-ranking query (better semantic matching)
            rerank_query = retrieval_result.feature_title if retrieval_result.feature_title else user_input
            print(f"[Re-ranking] Using query: {rerank_query}")

            reranked_artifacts = await ReRankingStrategy.rerank_artifacts(
                query=rerank_query,
                artifacts=retrieval_result.artifacts,
                top_k=top_k,
                use_llm=use_llm_reranking,
                model=bundle.model if use_llm_reranking else None,
            )

            print(f"[Re-ranking] After re-ranking: {len(reranked_artifacts)} (top-{top_k})")

            retrieval_result.artifacts = reranked_artifacts
            retrieval_result.total_results = len(reranked_artifacts)
            retrieval_result.reranking_applied = True

        return retrieval_result

    except Exception as e:
        return RetrievalResult(
            rewritten_queries=list(_tracked_queries),
            success=False,
            error_message=str(e),
        )


# =============================================================================
# CLI Entry Point
# =============================================================================


if __name__ == "__main__":
    import sys
    import django
    from django.conf import settings

    # ========================================================================
    # Django Setup
    # ========================================================================
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    django.setup()

    # ========================================================================
    # Configuration
    # ========================================================================
    TEST_INPUTS = [
        "Creating QA plan for BCED-3541 Unify elements icons in Dashboard to enhance consistency and clarity",
        "Creating QA plan for BCEN-4386 Dashboard contextual link configuration for attributes and metrics",
        "Creating QA plan for BCIN-6634 Cross-feature: Modern Grid export to Excel risk areas",
    ]
    MODEL_NAME = "azure/5.1"

    # ========================================================================
    # Main Execution
    # ========================================================================
    async def main():
        import django

        # ========================================================================
        # Django Setup
        # ========================================================================
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
        django.setup()

        # ========================================================================
        # setup langfuse
        # ========================================================================
        LANGFUSE_PUBLIC_KEY = settings.LANGFUSE_PUBLIC_KEY
        LANGFUSE_SECRET_KEY = settings.LANGFUSE_SECRET_KEY
        LANGFUSE_BASE_URL = settings.LANGFUSE_BASE_URL
        setup_tracing()

        """Run retrieval on sample inputs."""
        print("=" * 80)
        print("QA AGENT RETRIEVAL - Testing RAG Search Quality")
        print("=" * 80)
        print(f"Model: {MODEL_NAME}\n")

        for i, test_input in enumerate(TEST_INPUTS, 1):
            print(f"\n{'─' * 80}")
            print(f"Test {i}/{len(TEST_INPUTS)}")
            print(f"{'─' * 80}")
            print(f"Input: {test_input}\n")

            try:
                result = await retrieve_qa_context(
                    user_input=test_input,
                    model_name=MODEL_NAME,
                )

                print(f"  Success: {result.success}")
                print(f"  Feature Title: {result.feature_title}")
                print(f"  Rewritten Queries: {result.rewritten_queries}")
                print(f"  Total Artifacts: {result.total_results}")

                for j, artifact in enumerate(result.artifacts, 1):
                    print(f"\n  [{j}] Score: {artifact.score}")
                    print(f"      Category: {artifact.category}")
                    print(f"      Severity: {artifact.severity}")
                    print(f"      Issues: {artifact.related_issues}")
                    print(f"      Content: {artifact.content[:150]}...")

            except Exception as e:
                print(f"  Error: {str(e)}")
                import traceback
                traceback.print_exc()

        print(f"\n{'=' * 80}")
        print("All tests complete!")
        print(f"{'=' * 80}\n")

    # Run with asyncio
    asyncio.run(main())
