# Database Service

Multi-database support (PostgreSQL, MySQL, MSSQL) with query builders and ETL operations.

## Overview

Provides:
- Multiple database connectivity
- Query builders
- Migration utilities
- ETL operations
- Backup functionality

## Quick Start

```python
from qm_app.services.db_service import DatabaseService

db = DatabaseService()

# Execute query
results = await db.execute_query(
    "SELECT * FROM test_results WHERE status = ?",
    ['passed']
)

# Bulk insert
await db.bulk_insert(
    'test_results',
    rows=[...]
)
```

## Core Components

### Database Connections

```python
# PostgreSQL (default)
from qm_app.services.db_service.postgres_conn import PostgresConnection

# MySQL
from qm_app.services.db_service.mysql_conn import MySQLConnection

# SQL Server
from qm_app.services.db_service.sqlserver_conn import SQLServerConnection
```

### Query Builder

```python
from qm_app.services.db_service.query_builder import QueryBuilder

builder = QueryBuilder()
query = builder.select('*').from_table('users').where('status', '=', 'active')
results = await db.execute(query)
```

## Running Tests

```bash
pytest qm_app/services/db_service/tests/ -v
```

## Configuration

```python
DATABASE_CONFIG = {
    'default': 'postgresql',  # or 'mysql', 'mssql'
    'postgresql': {
        'host': 'localhost',
        'port': 5432,
        'database': 'qanalyst',
    }
}
```

## Common Operations

```python
db = DatabaseService()

# Get single record
user = await db.get_one('users', {'id': 123})

# Get multiple records
users = await db.get_many('users', {'status': 'active'})

# Update
await db.update('users', {'status': 'inactive'}, {'id': 123})

# Delete
await db.delete('users', {'id': 123})

# Transactions
async with db.transaction():
    await db.insert('logs', {'message': 'test'})
    await db.update('users', {...})
```

## ETL Operations

```python
from qm_app.services.db_service.etl_service import ETLService

etl = ETLService()

# Extract from source
data = await etl.extract('source_table')

# Transform
transformed = etl.transform(data, rules=[...])

# Load to destination
await etl.load('dest_table', transformed)
```

## Backup Operations

```python
from qm_app.services.db_service.backup import DatabaseBackup

backup = DatabaseBackup()

# Create backup
backup_path = await backup.create_backup('database_name')

# Restore backup
await backup.restore('database_name', backup_path)
```

## Support

For issues, check test files or open an issue.
