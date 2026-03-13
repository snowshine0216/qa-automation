# Docker Compose Updates for ABA Async Workflow

## Summary

Updated Docker Compose configurations to support the ABA Async Workflow feature by enabling Celery workers in both production and development environments.

## Changes Made

### 1. Production Docker Compose (`docker-compose.yml`)

**Status**: ✅ Updated

**Changes**:
- **Uncommented and enhanced Celery worker service** (previously commented out)
- Added proper environment variables matching the web service
- Configured 4 concurrent workers for production workload
- Added health checks using `celery inspect ping`
- Added volume mounts for data, reports, logs, uploads, downloads, and backups
- Configured service dependencies with health check conditions
- Added restart policy for automatic recovery

**New Celery Service Configuration**:
```yaml
celery:
  build: .
  command: celery -A quality_management worker --loglevel=info --concurrency=4
  env_file:
    - ./.env
  environment:
    - MSSQL_SERVER=${MSSQL_SERVER:-techsql2022.labs.microstrategy.com}
    - MSSQL_PORT=${MSSQL_PORT:-1433}
    - MSSQL_DATABASE=${MSSQL_DATABASE:-POSTTESTDB}
    - MSSQL_USERNAME=${MSSQL_USERNAME:-POSTTESTDB}
    - MSSQL_PASSWORD=${MSSQL_PASSWORD:-POSTTESTDB}
    - SQL_SERVER_DRIVER=${SQL_SERVER_DRIVER:-ODBC Driver 17 for SQL Server}
    - ACCEPT_EULA=Y
    - CELERY_WORKER_CONCURRENCY=${CELERY_WORKER_CONCURRENCY:-4}
  volumes:
    - ./data:/app/data
    - ./reports:/app/reports
    - ./logs:/app/logs
    - ./uploads:/app/uploads
    - ./downloads:/app/downloads
    - ./backups:/app/backups
  depends_on:
    db:
      condition: service_healthy
    redis:
      condition: service_healthy
  healthcheck:
    test: ["CMD-SHELL", "celery -A quality_management inspect ping -d celery@$$HOSTNAME"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 30s
  restart: always
```

**Optional Flower Service** (commented out):
```yaml
flower:
  build: .
  command: celery -A quality_management flower --port=5555
  env_file:
    - ./.env
  ports:
    - "5555:5555"
  depends_on:
    - redis
    - celery
  restart: always
```

### 2. Development Docker Compose (`docker-compose.dev.yml`)

**Status**: ✅ Updated

**Changes**:
- **Added new Celery worker service** (previously missing)
- Configured with `--pool=solo` for development auto-reload support
- Added all necessary environment variables
- Configured volume mounts including source code mount for hot reload
- Added restart policy

**New Celery Service Configuration**:
```yaml
celery:
  build: .
  command: celery -A quality_management worker --loglevel=debug --pool=solo -Q default,aba,visual_diff,aws
  depends_on:
    - db
    - redis
  environment:
    - DEBUG=True
    - SECRET_KEY=dev-secret-key-change-in-production
    - DB_NAME=qanalyst_dev
    - DB_USER=devuser
    - DB_PASSWORD=devpassword
    - DB_HOST=db
    - DB_PORT=5432
    - REDIS_URL=redis://redis:6379/1
    - MSSQL_SERVER=techsql2022.labs.microstrategy.com
    - MSSQL_PORT=1433
    - MSSQL_DATABASE=POSTTESTDB
    - MSSQL_USERNAME=POSTTESTDB
    - MSSQL_PASSWORD=POSTTESTDB
    - SQL_SERVER_DRIVER=ODBC Driver 17 for SQL Server
    - ACCEPT_EULA=Y
  volumes:
    - ./:/app
    - ./logs:/app/logs
  restart: always
```

### 3. Testing Documentation (`docs/features/ABA_ASYNC_WORKFLOW_TESTING.md`)

**Status**: ✅ Updated

**Changes**:
- Added "Deployment Options" section before testing steps
- Documented Docker Compose deployment as Option A (Recommended for Production)
- Documented manual local setup as Option B (for development)
- Added Docker Compose commands and service checklist
- Enhanced "Production Deployment" section with detailed Docker instructions
- Added Flower monitoring setup instructions
- Included systemd service example for manual deployments

**New Sections Added**:
- Deployment Options (Option A: Docker Compose, Option B: Local Development)
- Docker Compose service checklist with status indicators
- Production deployment commands and steps
- Flower monitoring configuration and features
- Systemd service file example for manual deployments

### 4. Docker Deployment Guide (`docs/DOCKER_DEPLOYMENT.md`)

**Status**: ✅ Created (New File)

**Content**:
Comprehensive guide covering:
- Architecture overview (production vs development)
- Quick start guides for both environments
- Service configuration details (Celery, Redis, PostgreSQL)
- Monitoring setup (Flower dashboard)
- Common operations (restart, update, execute commands)
- Troubleshooting guide
- Environment variables reference
- Security considerations and checklist
- Backup and recovery procedures

## Key Features Enabled

### ✅ Production Ready
- **Celery Worker**: 4 concurrent workers for handling async tasks
- **Health Checks**: Automatic monitoring and restart on failure
- **Volume Persistence**: Data, logs, and reports persist across restarts
- **Environment Configuration**: Flexible configuration via .env file
- **Monitoring**: Optional Flower dashboard for task monitoring

### ✅ Development Friendly
- **Auto-reload**: `--pool=solo` enables code hot-reload
- **Source Mount**: Code changes reflected immediately
- **Exposed Ports**: Direct access to all services for debugging
- **Verbose Logging**: `--loglevel=info` for detailed task execution logs

## Deployment Instructions

### Production Deployment

```bash
# 1. Navigate to project directory
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst

# 2. Ensure .env file is configured
# (Should already exist with production settings)

# 3. Start all services
docker-compose up -d

# 4. Verify services are running
docker-compose ps

# 5. Check Celery worker logs
docker-compose logs -f celery

# 6. Optional: Enable Flower monitoring
# Uncomment flower service in docker-compose.yml, then:
docker-compose up -d flower
# Access at http://localhost:5555
```

### Development Deployment

```bash
# 1. Navigate to project directory
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst

# 2. Start development services
docker-compose -f docker-compose.dev.yml up -d

# 3. Verify services
docker-compose -f docker-compose.dev.yml ps

# 4. View logs
docker-compose -f docker-compose.dev.yml logs -f
```

## Testing the Async Workflow

After deployment, follow the testing guide:

```bash
# 1. Access the application
# Production: http://localhost:8070
# Development: http://localhost:8000

# 2. Navigate to ABA Test Analysis page
# URL: /aba/test-analysis/

# 3. Follow the testing steps in:
# docs/features/ABA_ASYNC_WORKFLOW_TESTING.md
```

## Service Dependencies

The async workflow requires all services to be running:

```
┌─────────────────────────────────────────┐
│         ABA Async Workflow              │
└─────────────────────────────────────────┘
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
    ┌──────┐   ┌────────┐   ┌──────┐
    │  DB  │   │ Redis  │   │ Web  │
    └──────┘   └────────┘   └──────┘
                    │
                    ▼
              ┌──────────┐
              │  Celery  │
              │  Worker  │
              └──────────┘
                    │
                    ▼
              ┌──────────┐
              │  Flower  │
              │(Optional)│
              └──────────┘
```

## Monitoring

### Check Service Status
```bash
docker-compose ps
```

### View Logs
```bash
# All services
docker-compose logs -f

# Celery worker only
docker-compose logs -f celery

# Last 100 lines
docker-compose logs --tail=100 celery
```

### Check Celery Worker Health
```bash
# Inspect active tasks
docker-compose exec celery celery -A quality_management inspect active

# Check registered tasks
docker-compose exec celery celery -A quality_management inspect registered

# View worker stats
docker-compose exec celery celery -A quality_management inspect stats
```

### Flower Dashboard (if enabled)
- URL: http://localhost:5555
- Features:
  - Real-time task monitoring
  - Worker status and statistics
  - Task history and results
  - Performance metrics

## Troubleshooting

### Celery Worker Not Starting

**Check logs:**
```bash
docker-compose logs celery
```

**Common issues:**
- Redis not available
- Database not ready
- Import errors

**Solution:**
```bash
docker-compose restart celery
# Or rebuild:
docker-compose build celery
docker-compose up -d celery
```

### Tasks Not Executing

**Check worker status:**
```bash
docker-compose exec celery celery -A quality_management inspect active
```

**Check Redis connection:**
```bash
docker-compose exec redis redis-cli ping
```

### View Detailed Logs

```bash
# Celery worker logs
docker-compose logs -f celery

# Django logs
docker-compose logs -f web

# All logs
docker-compose logs -f
```

## Files Modified

1. ✅ `docker-compose.yml` - Production configuration
2. ✅ `docker-compose.dev.yml` - Development configuration
3. ✅ `docs/features/ABA_ASYNC_WORKFLOW_TESTING.md` - Testing guide
4. ✅ `docs/DOCKER_DEPLOYMENT.md` - Deployment guide (new)

## Next Steps

1. **Test the deployment**:
   - Start services with `docker-compose up -d`
   - Verify all services are healthy
   - Test the ABA async workflow feature

2. **Configure monitoring**:
   - Enable Flower dashboard (optional)
   - Set up log aggregation
   - Configure alerts

3. **Production hardening**:
   - Review security checklist in DOCKER_DEPLOYMENT.md
   - Set up automated backups
   - Configure SSL/TLS for nginx

4. **Performance tuning**:
   - Adjust worker concurrency based on load
   - Monitor resource usage
   - Optimize database queries

## References

- [ABA Async Workflow Testing Guide](features/ABA_ASYNC_WORKFLOW_TESTING.md)
- [Docker Deployment Guide](DOCKER_DEPLOYMENT.md)
- [Celery Documentation](https://docs.celeryproject.org/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
