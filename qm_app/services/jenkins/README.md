# Jenkins Service

Jenkins CI/CD job monitoring and integration.

## Overview

Provides:
- Jenkins API integration
- Job monitoring
- Build result tracking
- Build artifact access

## Quick Start

```python
from qm_app.services.jenkins import JenkinsService

jenkins = JenkinsService()

# Get latest build
build = await jenkins.get_latest_build('MyApp-Tests')

# Get build details
details = await jenkins.get_build_details('MyApp-Tests', 123)

# Get build artifacts
artifacts = await jenkins.get_build_artifacts('MyApp-Tests', 123)
```

## Configuration

```python
JENKINS_CONFIG = {
    'url': 'https://jenkins.example.com',
    'username': 'your-username',
    'api_token': 'your-api-token',
}
```

## Support

For issues, check documentation or open an issue.
