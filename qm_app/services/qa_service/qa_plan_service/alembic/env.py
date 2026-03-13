"""
Alembic environment configuration for QA Plan Service session management.

Supports:
- Autogenerate migrations from SQLAlchemy ORM models
- Dynamic database URL from environment variables or SessionConfig
- Both offline (SQL script generation) and online (direct DB) modes
"""
import os
from logging.config import fileConfig

from sqlalchemy import create_engine
from sqlalchemy import pool

from alembic import context

# Import Base metadata directly to avoid importing SessionManager
# which has a dependency on agents.extensions.memory (not available during migrations)
#
# IMPORTANT: We use importlib.util to load models.py directly because:
# - The orchestration package __init__.py imports session_manager.py
# - session_manager.py imports agents.extensions.memory (OpenAI Agents SDK)
# - This SDK may not be installed during migration runs
import sys
import importlib.util
from pathlib import Path

# Get the path to models.py directly
_current_dir = Path(__file__).parent
_models_path = _current_dir.parent / "orchestration" / "db" / "models.py"

# Load the models module directly without importing the orchestration package
_spec = importlib.util.spec_from_file_location("alembic_db_models", _models_path)
_models_module = importlib.util.module_from_spec(_spec)
sys.modules["alembic_db_models"] = _models_module
_spec.loader.exec_module(_models_module)

# Extract Base from the loaded module
Base = _models_module.Base

# This is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set target_metadata for autogenerate support
# This allows Alembic to detect model changes automatically
target_metadata = Base.metadata

# =============================================================================
# Table Filter for Autogenerate
# =============================================================================
# IMPORTANT: This filter ensures Alembic only manages QA Plan Service tables.
# Without this, autogenerate would try to DROP all existing Django tables!

# Prefix for all QA Plan Service tables
QA_PLAN_TABLE_PREFIX = "qm_app_qa_plan_"


def include_object(obj, name, type_, reflected, compare_to):
    """
    Filter function for Alembic autogenerate.

    Only includes objects (tables, indexes, etc.) that belong to QA Plan Service.
    This prevents Alembic from trying to drop existing Django/other app tables.

    Args:
        obj: The SQLAlchemy object being inspected
        name: Name of the object
        type_: Type of object ('table', 'index', 'unique_constraint', etc.)
        reflected: True if the object was reflected from the database
        compare_to: The object being compared to (for autogenerate)

    Returns:
        True to include the object in migrations, False to skip
    """
    if type_ == "table":
        # Only include tables with our namespace prefix
        return name.startswith(QA_PLAN_TABLE_PREFIX)

    # For indexes and constraints, check if they belong to our tables
    if hasattr(obj, "table") and obj.table is not None:
        return obj.table.name.startswith(QA_PLAN_TABLE_PREFIX)

    # Include by default for other types (but this shouldn't happen often)
    return True


def get_database_url() -> str:
    """
    Get the database URL from environment variables or SessionConfig.

    Priority:
    1. Environment variable DATABASE_URL (for Docker/CI environments)
    2. Constructed from individual DB_* environment variables
    3. alembic.ini sqlalchemy.url (fallback)

    Returns:
        Synchronous database URL (postgresql:// not postgresql+asyncpg://)
    """
    # Option 1: Direct DATABASE_URL
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        # Convert async URL to sync if needed
        return database_url.replace("postgresql+asyncpg://", "postgresql://")

    # Option 2: Construct from individual env vars
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME")

    if all([db_user, db_password, db_host, db_name]):
        return f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"

    # Option 3: Try to get from SessionConfig (for local development)
    try:
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            SessionConfig,
        )
        from qm_app.services.configuration_service import get_config_service

        config_service = get_config_service()
        session_config = SessionConfig.from_config(config_service)
        async_url = session_config.get_async_database_url()
        # Convert async URL to sync
        return async_url.replace("postgresql+asyncpg://", "postgresql://")
    except ImportError:
        pass

    # Option 4: Fallback to alembic.ini
    return config.get_main_option("sqlalchemy.url")


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    This configures the context with just a URL and not an Engine,
    generating SQL script output without connecting to the database.
    Useful for generating migration scripts to review before applying.

    Usage:
        alembic upgrade head --sql > migration.sql
    """
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        # Only include QA Plan Service tables in autogenerate
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode.

    Creates an Engine and runs migrations directly against the database.
    Uses NullPool to avoid connection pooling issues during migrations.

    Usage:
        alembic upgrade head
    """
    url = get_database_url()

    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            # Compare types during autogenerate
            compare_type=True,
            # Only include QA Plan Service tables in autogenerate
            include_object=include_object,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
