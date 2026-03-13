# QA Plan Service

AI-powered QA Plan generation system with human-in-the-loop conversational workflow.

## Features

- **CREATE Workflow**: Generate comprehensive QA plans from research and context
- **EDIT Workflow**: Modify existing QA plans with targeted changes
- **UPDATE_TO_CONFLUENCE**: Publish plans to Confluence pages

## Architecture

- **Document-Centric**: Each stage produces trackable artifacts (background, design, qa_plan, review)
- **Storage-Agnostic**: Local file storage (MVP) and RAG/vector DB (future)
- **Agent-Based**: Specialized agents for research, synthesis, refinement, publishing

## Quick Start

## Documentation

- [Overall Design](docs/0_OVERALL_DESIGN.md)
- [Implementation Plan](docs/IMPLEMENTATION_PLAN.md)
- [Intent Agent Design](docs/1_3_INTENT_CLASSIFICATION_AGENT_TDD_DESIGN.md)
- [TDD Designs](docs/)

## Testing

```bash
# Run all tests
pytest qm_app/services/qa_service/qa_plan_service/tests/


```

## Database Migrations

```bash
cd qm_app/services/qa_service/qa_plan_service

# Generate a new migration (autogenerate)
alembic revision --autogenerate -m "description_here"

# Apply migrations
alembic upgrade head

# Check current version
alembic current
```

## Project Structure

```
qa_plan_service/
├── __init__.py                    # Package initialization
├── agents/                        # Agent implementations
├── orchestration/                 # Orchestrator logic, session management
│   ├── db/                        # Database models and engine
│   └── session_manager.py         # SDK session management
├── storage/                       # Artifact storage services
├── models/                        # Pydantic models (ConversationState)
├── tools/                         # Agent tools (REST APIs, function tools)
├── config/                        # Configuration loading
├── alembic/                       # Database migrations
├── tests/                         # Unit and integration tests
├── docs/                          # Design documents
└── README.md                      # This file
```

## Prompt Templates

All Jinja2 prompt templates are stored in the centralized prompt templates directory:

```
qm_app/services/prompt_templates/prompt_template_files/qa_plan_prompt/
```

This follows the project convention of using `Jinja2PromptTemplateService` for centralized prompt management.
