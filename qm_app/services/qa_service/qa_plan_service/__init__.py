"""
QA Plan Service

AI-powered QA Plan generation system with human-in-the-loop workflow.

Workflow Support:
- CREATE: Generate new QA plans from research and context
- EDIT: Modify existing QA plans
- UPDATE_TO_CONFLUENCE: Publish plans to Confluence

Architecture:
- Document-centric: Each stage produces separate artifacts (background, design, qa_plan, review)
- Storage-agnostic: Supports local file storage (MVP) and RAG/vector DB (future)
- Agent-based: Specialized agents for research, synthesis, refinement, publishing

Design References:
- docs/0_OVERALL_DESIGN.md: High-level architecture
- docs/IMPLEMENTATION_PLAN.md: Phased implementation plan
"""

__version__ = "0.1.0"
__author__ = "QualityTool Suite Team"

# Lazy imports - avoid importing everything at package level
# Modules should be imported when needed to prevent circular dependencies
