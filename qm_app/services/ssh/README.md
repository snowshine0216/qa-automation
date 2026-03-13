# SSH Service

SSH connection and execution utilities.

## Overview

Provides:
- SSH connection management
- Remote command execution
- File transfer over SSH

## Quick Start

```python
from qm_app.services.ssh import SSHService

ssh = SSHService()

# Execute remote command
result = await ssh.execute_command(
    host='server.example.com',
    command='ls -la'
)

print(result['stdout'])
```

## Configuration

```python
SSH_CONFIG = {
    'username': 'your-user',
    'private_key_path': '/path/to/key',
    'known_hosts_path': '/path/to/known_hosts',
}
```

## Support

For issues, check documentation or open an issue.
