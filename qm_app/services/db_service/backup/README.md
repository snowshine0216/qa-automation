# Database Backup Service

A comprehensive PostgreSQL database backup solution with REST API support, file management, and automated cleanup capabilities.

## Features

- ✅ **Full Backup Support**: Supports full database, schema-only, and data-only backup modes
- ✅ **Automatic Compression**: Optional gzip compression to save storage space
- ✅ **File Cleanup**: Automatic cleanup of expired backup files (default 7 days)
- ✅ **RESTful API**: Complete API interface for client integration
- ✅ **No Authentication Required**: Direct API access without login requirements
- ✅ **Persistent Storage**: Uses Docker persistent volumes for backup file storage
- ✅ **Detailed Logging**: Comprehensive operation logging and error handling
- ✅ **Jenkins Integration**: Designed for Jenkins scheduled backup jobs

## Directory Structure

```
qm_app/services/db_service/backup/
├── README.md              # This documentation
└── db_backup.py           # Core backup service
```

## Quick Start

### 1. Deploy Requirements

Ensure Docker Compose configuration includes backup volume:

```yaml
services:
  web:
    volumes:
      - backup_volume:/app/backups
volumes:
  backup_volume:
```

### 2. Restart Services

```bash
docker-compose down
docker-compose up -d
```

### 3. Test Backup

```bash
# Using Django management command
python manage.py db_backup --type full

# Or using script directly
python /app/qm_app/services/db_service/backup/db_backup.py --type full
```

## API Interface

### Authentication

**No authentication required** - All API endpoints are accessible without login credentials.

### Endpoint List

#### 1. Create Backup

```http
POST /api/backup/create/
Content-Type: application/json

{
    "type": "full",          // Backup type: full|schema|data
    "compress": true,        // Whether to compress
    "retention_days": 7      // Retention days
}
```

**Response Example:**
```json
{
    "success": true,
    "message": "full backup created successfully",
    "backup": {
        "path": "/app/backups/pg_backup_full_20241201_143022.sql.gz",
        "filename": "pg_backup_full_20241201_143022.sql.gz",
        "size_bytes": 1048576,
        "size_mb": 1.0,
        "created_at": "20241201_143022"
    },
    "timestamp": "20241201_143022"
}
```

#### 2. Get Backup List

```http
GET /api/backup/list/
```

**Response Example:**
```json
{
    "success": true,
    "backups": [
        {
            "name": "pg_backup_full_20241201_143022.sql.gz",
            "path": "/app/backups/pg_backup_full_20241201_143022.sql.gz",
            "size": 1048576,
            "size_mb": 1.0,
            "created": "2024-12-01T14:30:22",
            "type": "compressed"
        }
    ],
    "statistics": {
        "total_files": 1,
        "total_size_bytes": 1048576,
        "total_size_mb": 1.0
    }
}
```

#### 3. Download Backup File

```http
GET /api/backup/download/{filename}/
```

#### 4. Delete Backup File

```http
DELETE /api/backup/delete/{filename}/
```

#### 5. Cleanup Expired Backups

```http
POST /api/backup/cleanup/
Content-Type: application/json

{
    "retention_days": 7
}
```

#### 6. Get System Status

```http
GET /api/backup/status/
```

**Response Example:**
```json
{
    "success": true,
    "status": "healthy",
    "checks": {
        "backup_directory_exists": true,
        "backup_directory_writable": true,
        "pg_dump_available": true,
        "backup_module_loaded": true
    },
    "database_config": {
        "host": "db",
        "port": "5432",
        "database": "quality_management",
        "user": "postgres"
    },
    "backup_statistics": {
        "total_files": 5,
        "total_size_mb": 150.5,
        "latest_backup": "pg_backup_full_20241201_143022.sql.gz"
    }
}
```

## Django Management Command

### Basic Usage

```bash
# Full backup (default)
python manage.py db_backup

# Specify backup type
python manage.py db_backup --type schema
python manage.py db_backup --type data

# No compression
python manage.py db_backup --no-compress

# Custom backup directory and retention
python manage.py db_backup --backup-dir /custom/path --retention-days 14

# List existing backups
python manage.py db_backup --list
```

## Jenkins Integration

The backup service is designed to be triggered by Jenkins scheduled jobs instead of cron tasks.

### Example Jenkins Pipeline

```groovy
pipeline {
    agent any
    
    triggers {
        // Daily backup at 2 AM
        cron('0 2 * * *')
    }
    
    stages {
        stage('Database Backup') {
            steps {
                script {
                    // Create full backup
                    sh '''
                        curl -X POST http://qanalyst:8070/api/backup/create/ \
                             -H "Content-Type: application/json" \
                             -d '{"type": "full", "compress": true}'
                    '''
                }
            }
        }
        
        stage('Cleanup Old Backups') {
            steps {
                script {
                    // Cleanup backups older than 7 days
                    sh '''
                        curl -X POST http://qanalyst:8070/api/backup/cleanup/ \
                             -H "Content-Type: application/json" \
                             -d '{"retention_days": 7}'
                    '''
                }
            }
        }
    }
    
    post {
        failure {
            emailext (
                subject: "Database Backup Failed",
                body: "The database backup job has failed. Please check the logs.",
                to: "admin@company.com"
            )
        }
    }
}
```

## Environment Variables

The system uses the following environment variables for database connection:

```bash
DB_HOST=db                    # Database host
DB_PORT=5432                  # Database port
DB_NAME=quality_management    # Database name
DB_USER=postgres              # Database user
DB_PASSWORD=postgres          # Database password
```

## Storage Configuration

### Persistent Volume

Backup files are stored in Docker persistent volume:

```yaml
volumes:
  backup_volume:
    driver: local
```

### Storage Locations

- **Container Path**: `/app/backups`
- **Backup Logs**: `/app/logs/backup.log` (within backup directory)
- **System Logs**: Integrated into Django logging system

## Security Considerations

1. **No Authentication**: APIs are publicly accessible by design for Jenkins integration
2. **File Security**: Backup filename validation prevents path traversal attacks
3. **Minimal Permissions**: Backup process uses minimal necessary privileges
4. **Password Security**: Database passwords passed through environment variables

## Troubleshooting

### Common Issues

1. **Permission Denied**
   ```bash
   # Check backup directory permissions
   ls -la /app/backups
   
   # Fix permissions
   chmod 755 /app/backups
   ```

2. **pg_dump Not Available**
   ```bash
   # Check if pg_dump is installed
   which pg_dump
   
   # Install PostgreSQL client tools
   apt-get update && apt-get install -y postgresql-client
   ```

3. **Database Connection Failed**
   ```bash
   # Check environment variables
   env | grep DB_
   
   # Test database connection
   pg_isready -h $DB_HOST -p $DB_PORT -U $DB_USER
   ```

### Log Viewing

```bash
# View backup logs
tail -f /app/backups/backup.log

# View Django logs
tail -f /app/logs/qm_app.log
```

## Client Examples

### Python Client

```python
import requests

# Create backup
response = requests.post('http://localhost:8070/api/backup/create/', json={
    'type': 'full',
    'compress': True
})

print(response.json())

# Get backup list
response = requests.get('http://10.23.35.208:8070/api/backup/list/')
print(response.json())
```

### curl Examples

```bash
# Get backup list
curl -X GET http://10.23.35.208:8070/api/backup/list/

# Create backup
curl -X POST http://10.23.35.208:8070/api/backup/create/ \
  -H "Content-Type: application/json" \
  -d '{"type": "full", "compress": true}'

# Get system status
curl -X GET http://10.23.35.208:8070/api/backup/status/

# Cleanup old backups
curl -X POST http://10.23.35.208:8070/api/backup/cleanup/ \
  -H "Content-Type: application/json" \
  -d '{"retention_days": 7}'
```

## Best Practices

1. **Backup Strategy**
   - Schedule daily full backups via Jenkins
   - Create manual backups before important changes
   - Test backup restoration regularly

2. **Storage Management**
   - Monitor storage space usage
   - Adjust retention period based on requirements
   - Consider off-site backup storage

3. **Monitoring & Alerting**
   - Monitor backup job execution in Jenkins
   - Set up failure notifications
   - Regular health checks via status API

4. **Performance Optimization**
   - Schedule backups during low-traffic periods
   - Consider incremental backups for large databases
   - Use compression to reduce storage overhead

## Integration Examples

### Jenkins Job Configuration

Create a Jenkins job with these build steps:

1. **Create Daily Backup**:
   ```bash
   curl -X POST http://localhost:8000/api/backup/create/ \
        -H "Content-Type: application/json" \
        -d '{"type": "full", "compress": true, "retention_days": 7}'
   ```

2. **Check Status**:
   ```bash
   curl -X GET http://localhost:8000/api/backup/status/
   ```

3. **Cleanup Old Files**:
   ```bash
   curl -X POST http://localhost:8000/api/backup/cleanup/ \
        -H "Content-Type: application/json" \
        -d '{"retention_days": 7}'
   ```

### Monitoring Script

```bash
#!/bin/bash
# backup_monitor.sh

BACKUP_API="http://qanalyst:8070/api/backup"

# Check system status
STATUS=$(curl -s "$BACKUP_API/status/" | jq -r '.status')

if [ "$STATUS" != "healthy" ]; then
    echo "ALERT: Backup system unhealthy"
    exit 1
fi

# Check recent backups
LATEST=$(curl -s "$BACKUP_API/list/" | jq -r '.backups[0].name // "none"')

if [ "$LATEST" = "none" ]; then
    echo "ALERT: No backup files found"
    exit 1
fi

echo "Backup system healthy, latest: $LATEST"
```

This backup service provides a robust, Jenkins-integrated solution for PostgreSQL database backups with comprehensive API support and no authentication barriers.
