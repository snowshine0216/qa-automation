# AWS Service

AWS operations and infrastructure management for QAnalyst.

## Overview

Provides:
- AWS API operations
- Infrastructure monitoring
- Configuration management
- Cost tracking

## Quick Start

```python
from qm_app.services.aws_service import AWSService

aws = AWSService()

# List EC2 instances
instances = await aws.list_ec2_instances()

# Get CloudWatch metrics
metrics = await aws.get_metrics('MyApplication')

# Manage S3 buckets
buckets = await aws.list_s3_buckets()
```

## Configuration

```python
AWS_CONFIG = {
    'region': 'us-east-1',
    'access_key_id': 'YOUR_KEY',
    'secret_access_key': 'YOUR_SECRET',
}
```

## Running Tests

```bash
pytest qm_app/services/aws_service/tests/ -v
```

## Common Operations

```python
aws = AWSService()

# EC2 operations
await aws.start_instance('instance-id')
await aws.stop_instance('instance-id')
await aws.describe_instance('instance-id')

# S3 operations
await aws.upload_to_s3('local_file', 'bucket/key')
await aws.download_from_s3('bucket/key', 'local_file')

# Lambda operations
result = await aws.invoke_lambda('function-name', {'data': '...'})
```

## Support

For issues, check test files or open an issue.
