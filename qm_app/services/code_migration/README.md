# Code Migration Service

AST-based code parsing and migration utilities.

## Overview

Provides:
- Abstract Syntax Tree (AST) parsing
- Code analysis
- Code migration utilities

## Quick Start

```python
from qm_app.services.code_migration import CodeMigrationService

migration = CodeMigrationService()

# Parse Python code
ast = await migration.parse_code('python_file.py')

# Analyze code
analysis = await migration.analyze_code(ast)

# Migrate code
migrated = await migration.migrate_code(ast)
```

## Support

For issues, check documentation or open an issue.
