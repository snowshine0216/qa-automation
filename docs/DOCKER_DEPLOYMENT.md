# Docker Deployment Guide

## Overview

This guide covers deploying the QAnalyst application using Docker Compose, including all required services for the ABA Async Workflow feature.

## Architecture

The Docker Compose setup includes the following services:

### Production (`docker-compose.yml`)
- **PostgreSQL** - Primary database
- **Redis** - Message broker and result backend for Celery
- **Django Web** - Application server (Gunicorn/Uvicorn)
- **Nginx** - Reverse proxy and static file server
- **Celery Worker** - Background task processor (4 concurrent workers)
- **Flower** (optional) - Celery monitoring dashboard

### Development (`docker-compose.dev.yml`)
- **PostgreSQL** - Development database
- **Redis** - Message broker and result backend
- **Django Web** - Development server with hot reload
- **Celery Worker** - Background task processor (solo pool for auto-reload)

## Quick Start

### Production Deployment

```bash
# 1. Clone the repository
cd /path/to/qanalyst

# 2. Create and configure .env file
cp .env.example .env
# Edit .env with your production settings

# 3. Build and start all services
docker-compose up -d

# 4. Check service status
docker-compose ps

# 5. View logs
docker-compose logs -f

# 6. Run database migrations (first time only)
docker-compose exec web python manage.py migrate

# 7. Create superuser (first time only)
docker-compose exec web python manage.py createsuperuser

# 8. Collect static files (first time only)
docker-compose exec web python manage.py collectstatic --noinput
```

### Development Deployment

```bash
# 1. Start development services
docker-compose -f docker-compose.dev.yml up -d

# 2. Check status
docker-compose -f docker-compose.dev.yml ps

# 3. View logs
docker-compose -f docker-compose.dev.yml logs -f

# 4. Access the application
# Web: http://localhost:8000
# Database: localhost:5432
# Redis: localhost:6379
```

## Service Configuration

### Celery Worker

**Production Configuration:**
```yaml
celery:
  command: celery -A quality_management worker --loglevel=info --concurrency=4
  environment:
    - CELERY_WORKER_CONCURRENCY=4  # Adjust based on CPU cores
```

**Development Configuration:**
```yaml
celery:
  command: celery -A quality_management worker --loglevel=info --pool=solo -Q default,aba,visual_diff,aws
  # --pool=solo enables auto-reload for development
```

**Scaling Workers:**
```bash
# Scale to 8 workers
docker-compose up -d --scale celery=2

# Or adjust concurrency via environment variable
CELERY_WORKER_CONCURRENCY=8 docker-compose up -d
```

### Redis Configuration

Redis is used as both the message broker and result backend for Celery.

**Default Configuration:**
- Port: 6379 (internal), not exposed in production
- Data persistence: Enabled with volume mount
- Health checks: Every 10 seconds

**Monitoring Redis:**
```bash
# Connect to Redis CLI
docker-compose exec redis redis-cli

# Check memory usage
docker-compose exec redis redis-cli INFO memory

# Monitor commands in real-time
docker-compose exec redis redis-cli MONITOR
```

### PostgreSQL Configuration

**Production:**
- Port: 8069 (mapped from internal 5432)
- Data persistence: Volume mount at `postgres_data`
- Health checks: Every 10 seconds

**Development:**
- Port: 5432 (directly exposed)
- Data persistence: Volume mount at `postgres_data_dev`

**Database Backup:**
```bash
# Backup production database
docker-compose exec db pg_dump -U $DB_USER $DB_NAME > backup_$(date +%Y%m%d_%H%M%S).sql

# Restore from backup
docker-compose exec -T db psql -U $DB_USER $DB_NAME < backup.sql
```

## Monitoring

### Flower Dashboard (Optional)

Flower provides a web-based UI for monitoring Celery workers and tasks.

**Enable Flower:**

1. Uncomment the flower service in `docker-compose.yml`:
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

2. Start the service:
```bash
docker-compose up -d flower
```

3. Access the dashboard:
```
http://localhost:5555
```

**Flower Features:**
- Real-time task monitoring
- Worker status and statistics
- Task history and results
- Performance metrics and graphs
- Task rate limiting controls

### Viewing Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f celery
docker-compose logs -f web
docker-compose logs -f redis

# Last 100 lines
docker-compose logs --tail=100 celery

# Since specific time
docker-compose logs --since 2024-12-01T10:00:00 celery
```

### Health Checks

All services include health checks:

```bash
# Check service health
docker-compose ps

# Inspect specific service health
docker inspect qanalyst_celery_1 | grep -A 10 Health

# View health check logs
docker-compose logs celery | grep health
```

## Common Operations

### Restart Services

```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart celery

# Restart with rebuild
docker-compose up -d --build
```

### Update Application

```bash
# 1. Pull latest code
git pull

# 2. Rebuild and restart services
docker-compose up -d --build

# 3. Run migrations
docker-compose exec web python manage.py migrate

# 4. Collect static files
docker-compose exec web python manage.py collectstatic --noinput

# 5. Restart workers to load new code
docker-compose restart celery
```

### Execute Commands

```bash
# Django management commands
docker-compose exec web python manage.py <command>

# Shell access
docker-compose exec web python manage.py shell

# Database shell
docker-compose exec web python manage.py dbshell

# Celery commands
docker-compose exec celery celery -A quality_management inspect active
docker-compose exec celery celery -A quality_management inspect stats
```

## Troubleshooting

### Celery Worker Not Starting

**Check logs:**
```bash
docker-compose logs celery
```

**Common issues:**
- Redis not available: Check `docker-compose logs redis`
- Database not ready: Check `docker-compose logs db`
- Import errors: Rebuild image with `docker-compose build celery`

**Solution:**
```bash
# Restart with fresh build
docker-compose stop celery
docker-compose build celery
docker-compose up -d celery
```

### Tasks Not Executing

**Check worker status:**
```bash
docker-compose exec celery celery -A quality_management inspect active
docker-compose exec celery celery -A quality_management inspect registered
```

**Check Redis connection:**
```bash
docker-compose exec celery python -c "from django.core.cache import cache; print(cache.get('test'))"
```

**Purge task queue:**
```bash
docker-compose exec celery celery -A quality_management purge
```

### Database Connection Issues

**Check database health:**
```bash
docker-compose exec db pg_isready -U $DB_USER
```

**Check connection from web service:**
```bash
docker-compose exec web python manage.py dbshell
```

**Reset database (development only):**
```bash
docker-compose down -v  # WARNING: Deletes all data
docker-compose up -d
docker-compose exec web python manage.py migrate
```

### Redis Memory Issues

**Check memory usage:**
```bash
docker-compose exec redis redis-cli INFO memory
```

**Clear Redis cache:**
```bash
docker-compose exec redis redis-cli FLUSHDB
```

**Increase Redis memory limit:**
Edit `docker-compose.yml`:
```yaml
redis:
  command: redis-server --maxmemory 2gb --maxmemory-policy allkeys-lru
```

### Port Conflicts

If ports are already in use:

**Production:**
- Change port 8070 (nginx) in docker-compose.yml
- Change port 8069 (postgres) in docker-compose.yml

**Development:**
- Change port 8000 (web) in docker-compose.dev.yml
- Change port 5432 (postgres) in docker-compose.dev.yml
- Change port 6379 (redis) in docker-compose.dev.yml

### Performance Tuning

**Celery Worker Concurrency:**
```yaml
environment:
  - CELERY_WORKER_CONCURRENCY=8  # Adjust based on CPU cores
```

**Gunicorn Workers (Production):**
```yaml
environment:
  - WORKERS=8  # Adjust based on CPU cores (2-4 x cores)
```

**Database Connection Pool:**
Edit `quality_management/settings.py`:
```python
DATABASES = {
    'default': {
        # ...
        'CONN_MAX_AGE': 600,  # Connection pooling
        'OPTIONS': {
            'connect_timeout': 10,
        }
    }
}
```

## Environment Variables

### Required Variables (.env file)

```bash
# Database
DB_NAME=qanalyst_prod
DB_USER=qanalyst
DB_PASSWORD=<secure-password>
DB_HOST=db
DB_PORT=5432

# Redis
REDIS_URL=redis://redis:6379/0

# Django
SECRET_KEY=<generate-secure-key>
DEBUG=False
ALLOWED_HOSTS=your-domain.com,localhost

# Celery
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0
CELERY_WORKER_CONCURRENCY=4

# MSSQL (for ABA testing)
MSSQL_SERVER=your-mssql-server.com
MSSQL_PORT=1433
MSSQL_DATABASE=POSTTESTDB
MSSQL_USERNAME=<username>
MSSQL_PASSWORD=<password>
SQL_SERVER_DRIVER=ODBC Driver 17 for SQL Server

# Deployment
DEPLOYMENT_MODE=gunicorn  # or uvicorn
WORKERS=4
```

## Security Considerations

### Production Checklist

- [ ] Set `DEBUG=False` in .env
- [ ] Use strong `SECRET_KEY`
- [ ] Use strong database passwords
- [ ] Restrict `ALLOWED_HOSTS` to your domain
- [ ] Enable HTTPS (configure nginx)
- [ ] Restrict Flower access (add authentication)
- [ ] Regular security updates: `docker-compose pull && docker-compose up -d`
- [ ] Regular backups of database and volumes
- [ ] Monitor logs for suspicious activity
- [ ] Use Docker secrets for sensitive data (advanced)

### Flower Authentication

Add basic auth to Flower:

```yaml
flower:
  command: celery -A quality_management flower --port=5555 --basic_auth=user:password
```

Or use nginx reverse proxy with authentication.

## Backup and Recovery

### Automated Backup Script

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backups"
DATE=$(date +%Y%m%d_%H%M%S)

# Backup database
docker-compose exec -T db pg_dump -U $DB_USER $DB_NAME > "$BACKUP_DIR/db_$DATE.sql"

# Backup volumes
docker run --rm -v qanalyst_postgres_data:/data -v $BACKUP_DIR:/backup alpine tar czf /backup/postgres_data_$DATE.tar.gz -C /data .
docker run --rm -v qanalyst_redis_data:/data -v $BACKUP_DIR:/backup alpine tar czf /backup/redis_data_$DATE.tar.gz -C /data .

# Keep only last 7 days
find $BACKUP_DIR -name "*.sql" -mtime +7 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +7 -delete
```

### Recovery

```bash
# Restore database
docker-compose exec -T db psql -U $DB_USER $DB_NAME < backup.sql

# Restore volumes
docker run --rm -v qanalyst_postgres_data:/data -v /backups:/backup alpine tar xzf /backup/postgres_data_20241201.tar.gz -C /data
```

## Next Steps

After successful deployment:

1. **Test the ABA Async Workflow**: Follow the [ABA_ASYNC_WORKFLOW_TESTING.md](features/ABA_ASYNC_WORKFLOW_TESTING.md) guide
2. **Set up monitoring**: Enable Flower and configure log aggregation
3. **Configure backups**: Set up automated backup scripts
4. **Performance tuning**: Adjust worker concurrency based on load
5. **Security hardening**: Follow the security checklist above

## Support

For issues or questions:
1. Check service logs: `docker-compose logs -f`
2. Verify service health: `docker-compose ps`
3. Review this documentation
4. Check Django and Celery logs in the `logs/` directory
