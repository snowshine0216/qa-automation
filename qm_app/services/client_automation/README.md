# Client Automation Service

Client automation database connectivity and ETL operations.

## Overview

Provides:
- Client automation database connections
- ETL operations for client data
- Data synchronization

## Quick Start

```python
from qm_app.services.client_automation import ClientAutomationService

client_auto = ClientAutomationService()

# Get client data
clients = await client_auto.get_clients()

# Execute ETL
result = await client_auto.run_etl(
    source='client_db',
    destination='analytics_db'
)
```

## Support

For issues, check documentation or open an issue.
