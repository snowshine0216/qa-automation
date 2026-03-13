# Alembic Database Migrations

This directory contains Alembic migrations for the QA Plan Service session management tables.

## Key Features

- **Namespace Isolation**: Only manages tables with prefix `qm_app_qa_plan_`
- **Django Coexistence**: Safely coexists with Django migrations (won't drop Django tables)
- **Dynamic Database URL**: Supports multiple environments via env vars or SessionConfig

## Configuration

The `env.py` is configured with:

1. **Direct Model Import**: Uses `importlib.util` to load `models.py` directly, avoiding import chain issues with `agents.extensions` SDK
2. **Table Prefix Filter**: `include_object()` function ensures only `qm_app_qa_plan_*` tables are managed
3. **Database URL Priority**:
   - `DATABASE_URL` environment variable
   - Individual `DB_*` env vars (`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`)
   - `SessionConfig.from_config()` (for local development)
   - Fallback to `alembic.ini` `sqlalchemy.url`

## Commands

### Generate a new migration (autogenerate)

```bash
cd qm_app/services/qa_service/qa_plan_service
source .venv/bin/activate  # Activate Python venv
alembic revision --autogenerate -m "description_of_change"
```

### Apply all pending migrations

```bash
alembic upgrade head
```

### Rollback last migration

```bash
alembic downgrade -1
```

### Rollback to specific revision

```bash
alembic downgrade <revision_id>
```

### Generate SQL script only (offline mode)

```bash
alembic upgrade head --sql > migration.sql
```

### Check current version

```bash
alembic current
```

### View migration history

```bash
alembic history --verbose
```

## Environment Variables

| Variable       | Description                   | Example                                   |
| -------------- | ----------------------------- | ----------------------------------------- |
| `DATABASE_URL` | Full PostgreSQL URL           | `postgresql://user:pass@host:5432/dbname` |
| `DB_USER`      | Database username             | `devuser`                                 |
| `DB_PASSWORD`  | Database password             | `devpassword`                             |
| `DB_HOST`      | Database host                 | `localhost` or `db`                       |
| `DB_PORT`      | Database port (default: 5432) | `5432`                                    |
| `DB_NAME`      | Database name                 | `qanalyst`                                |

## Docker Compose Integration

The project uses the **init container pattern** where migrations run before the web service starts:

### Production (`docker-compose.yml`)

```yaml
services:
  # Migration service - runs once before web starts
  qa-plan-migrate:
    build: .
    command: >
      sh -c "cd /app/qm_app/services/qa_service/qa_plan_service &&
             alembic upgrade head"
    env_file:
      - ./.env
    environment:
      - DB_NAME=${DB_NAME}
      - DB_USER=${DB_USER}
      - DB_PASSWORD=${DB_PASSWORD}
      - DB_HOST=db
      - DB_PORT=5432
    depends_on:
      db:
        condition: service_healthy
    restart: "no" # Run once and exit

  web:
    # ... existing configuration ...
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
      qa-plan-migrate:
        condition: service_completed_successfully # Wait for migrations
```

### Development (`docker-compose.dev.yml`)

```yaml
services:
  qa-plan-migrate:
    build: .
    command: >
      sh -c "cd /app/qm_app/services/qa_service/qa_plan_service &&
             alembic upgrade head"
    environment:
      - DB_NAME=qanalyst_dev
      - DB_USER=devuser
      - DB_PASSWORD=devpassword
      - DB_HOST=db
      - DB_PORT=5432
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  web:
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
      qa-plan-migrate:
        condition: service_completed_successfully
```

### Deployment Commands

```bash
# Production deployment (migrations run automatically)
docker-compose up -d

# Force re-run migrations only
docker-compose up qa-plan-migrate

# Check migration status
docker-compose logs qa-plan-migrate

# Rollback last migration (manual operation)
docker-compose run --rm qa-plan-migrate sh -c \
  "cd /app/qm_app/services/qa_service/qa_plan_service && alembic downgrade -1"
```

## Managed Tables

Currently managed tables:

- `qm_app_qa_plan_conversation_states` - Stores conversation workflow state

## Troubleshooting

### ModuleNotFoundError: agents.extensions

This error occurs when importing the orchestration package. The `env.py` is configured to bypass this by directly loading `models.py` with `importlib.util`. If you still see this error, ensure:

1. You're running alembic from the correct directory
2. The path in `env.py` correctly points to `orchestration/db/models.py`

### Autogenerate tries to drop existing tables

The `include_object()` filter should prevent this. Verify:

1. Tables you want to manage have the `qm_app_qa_plan_` prefix
2. The `include_object` is passed to `context.configure()` in both `run_migrations_offline()` and `run_migrations_online()`
