# Security Service

Credential and security management for QAnalyst.

## Overview

Provides:
- Credential management
- Secure password storage
- API key management

## Quick Start

```python
from qm_app.services.security import CredentialService

credential_service = CredentialService()

# Store credential
await credential_service.store_credential(
    service='github',
    credential_type='token',
    value='secret-token'
)

# Retrieve credential
token = await credential_service.get_credential('github', 'token')
```

## Support

For issues, check documentation or open an issue.
