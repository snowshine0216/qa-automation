# Quality Management Dashboard

A Django-based web application for monitoring Jenkins CI jobs and displaying quality metrics.
`

## Requirements

- Python 3.13 (for dev and 3.11 for production)
- Django 5.1+
- Django REST Framework
- PostgreSQL database
- Redis for caching
- MinIO for image storage
- Requests library
- install mysql driver for pyodbc

```bash
brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
brew update
brew install microsoft/mssql-release/msodbcsql17
```

- CHROMA_DB uses : 10.23.35.208:8071

## Development Environment Setup

### Prerequisites

- Python 3.11+ (3.13 recommended for development, 3.11 for production parity)
- Node.js and npm (for frontend build)
- Git
- **uv** (fast Python package installer & virtual environment manager) - [Installation Guide](https://docs.astral.sh/uv/getting-started/installation/)

### Install uv (Package Manager)

```bash
# macOS (using Homebrew)
brew install uv

# Linux/macOS (using official installer)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Verify installation
uv --version
```

### Setup Steps

1. **Clone the repository:**

   ```bash
   git clone https://github.com/yourusername/quality_management.git
   cd quality_management
   ```

2. **Create and activate virtual environment using uv:**

   ```bash
   # Create virtual environment with Python 3.13 (development)
   uv venv --python 3.13

   # Activate the virtual environment
   source .venv/bin/activate  # Linux/macOS
   # .venv\Scripts\activate   # Windows
   ```

3. **Install dependencies using uv sync:**

   ```bash
   # Install all dependencies including dev tools (pytest, pytest-asyncio)
   uv sync --extra dev

   # For production-like environment (without dev dependencies)
   # uv sync
   ```

4. **Install MySQL/SQL Server ODBC driver (macOS):**

   ```bash
   brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
   brew update
   brew install microsoft/mssql-release/msodbcsql17
   ```

5. **Create `.env` file for development:**

   Create a `.env` file in the project root. If a `.env.dev.example` file exists, you can copy it:

   ```bash
   cp .env.dev.example .env
   ```

6. **Install Node.js dependencies:**

   ```bash
   npm install
   ```

7. **Run database migrations:**

   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

8. **Build frontend assets:**

   ```bash
   npm run build:dev
   ```

9. **Collect static files (only in production mode):**

   ```bash
   python manage.py collectstatic --noinput
   ```

10. **Create a superuser (optional):**

    ```bash
    python manage.py createsuperuser
    ```

11. **Run the development server:**

    ```bash
    python manage.py runserver
    ```

12. **Access the application:**
    - Main application: http://127.0.0.1:8000/
    - Admin panel: http://127.0.0.1:8000/admin/

### Migration Management

**Clear migration history:**

```bash
python manage.py migrate qm_app zero
```

**Reset migration history:**

```bash
python reset_migrations.py
```

**Show all migrations:**

```bash
python manage.py showmigrations qm_app
```

**Fake migration apply:**

```bash
python manage.py migrate --fake qm_app 0004
```

**Merge conflicting migrations:**

```bash
python manage.py makemigrations --merge
```

**Make and apply migrations:**

```bash
python manage.py makemigrations
python manage.py migrate
```

## Jira Job Views - Celery Integration

The Jira test set copy job views now use Celery for asynchronous task processing instead of threading, providing better scalability, reliability, and observability.

### Setup Celery Worker

1. **Start Redis (if not already running):**

   ```bash
   redis-server
   ```

2. **Start Celery worker:**

   ```bash
   # Development
   celery -A quality_management worker -l info

   # Production (with more workers)
   celery -A quality_management worker -l info --concurrency=4
   ```

### API Usage

**Submit and confirm a job:**

```bash
# 1. Submit job for preview
curl -X POST http://localhost:8000/api/jira/jobs/submit/ \
  -H "Content-Type: application/json" \
  -d '{
    "filter_criteria": {"project": "BL"},
    "sprint_mapping": {"Sprint 1": 123},
    "target_release": {"name": "26.01"}
  }'

# Response: {"job_id": "uuid", "status": "pending_confirmation", "preview": {...}}

# 2. Confirm job (dispatches Celery task)
curl -X POST http://localhost:8000/api/jira/jobs/{job_id}/confirm/

# Response: {"success": true, "task_id": "celery-task-uuid", "status": "STARTED"}

# 3. Poll task status
curl http://localhost:8000/api/jira/jobs/task/{task_id}/

# Response: {"success": true, "status": "COPYING", "progress": {"percent": 50, ...}}
```

### Testing

```bash
# Run Celery integration tests
pytest qm_app/views/jira_views/tests/test_jira_job_views_celery.py -v

# Run serializer tests
pytest qm_app/serializers/tests/test_jira_copy_serializers.py -v

# Manual testing with debug playground
python qm_app/views/jira_views/debug_playground.py
```

### Documentation

- **Implementation README**: `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_README.md`
- **Design Document**: `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md`

## Health Check Endpoints

The application provides several health check endpoints for monitoring and deployment:

- **`/health/`** - Comprehensive health check with component status (PostgreSQL, Redis, MSSQL)
- **`/health/live/`** - Simple liveness probe (application running)
- **`/health/ready/`** - Readiness probe (ready to serve traffic)
- **`/healthz/`** - Kubernetes-style health check
- **`/ping/`** - Simple ping endpoint

### Example Health Check Response:

```json
{
  "status": "healthy",
  "timestamp": 1703123456.789,
  "application": "Quality Management Dashboard",
  "version": "1.0.0",
  "components": {
    "database": {
      "status": "healthy",
      "type": "postgresql",
      "message": "Connected successfully"
    },
    "redis": {
      "status": "healthy",
      "type": "redis",
      "message": "Connected successfully"
    },
    "mssql": {
      "status": "healthy",
      "type": "mssql",
      "message": "Connected successfully"
    }
  }
}
```

### Testing Health Endpoints:

```bash
# Test all health endpoints
python test_health_check.py

# Or test manually
curl http://localhost:8000/health/
curl http://localhost:8000/health/live/
curl http://localhost:8000/health/ready/
```

## Deployment with Docker Compose

This application is configured to be deployed using Docker Compose with ASGI support, which will set up:

- Django application with ASGI deployment (Gunicorn + Uvicorn workers)
- PostgreSQL database
- Redis for caching
- Nginx for serving static files and as a reverse proxy
- MySQL/SQL Server ODBC driver support

### Prerequisites

- Docker and Docker Compose installed on your server
- Git installed on your server

### Deployment Steps

1. Clone the repository:

```bash
git clone <repository-url>
cd quality_management
```

2. Create a `.env` file based on the example:

```bash
cp .env.example .env
```

3. Edit the `.env` file with your production settings:
   - Set a strong `SECRET_KEY`
   - Update `ALLOWED_HOSTS` with your domain
   - Set database credentials
   - Configure Jenkins server URLs and credentials

4. Create the required directories:

```bash
mkdir -p logs nginx/logs
```

5. Start the application:

```bash
# Production deployment (default: Gunicorn + Uvicorn workers)
docker compose up -d --build

# Development deployment with auto-reload
docker compose -f docker-compose.dev.yml up -d --build

# Custom deployment mode
DEPLOYMENT_MODE=uvicorn docker compose up -d --build
```

The application supports multiple ASGI deployment modes:

- `gunicorn` (default): Production-ready with Gunicorn + Uvicorn workers
- `uvicorn`: Direct Uvicorn deployment
- `uvicorn-dev`: Development mode with auto-reload

See `DEPLOYMENT.md` for detailed deployment configuration.

6. Run migrations and create an admin user:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

7. Initialize the database with Jenkins server information:

```bash
docker compose exec web python manage.py initialize_db
```

### Scaling

For higher traffic scenarios, you can scale the web service:

```bash
docker compose up -d --scale web=3
```

Note: If you scale beyond a single web instance, you'll need to configure sticky sessions in Nginx.

### Backups

To back up the PostgreSQL database:

```bash
docker compose exec db pg_dump -U $DB_USER $DB_NAME > backup_$(date +%Y-%m-%d).sql
```

To restore from a backup:

```bash
cat backup_file.sql | docker compose exec -T db psql -U $DB_USER $DB_NAME
```

8. to show all migrations

```
python manage.py showmigrations qm_app
```

9. to fake migrations zero

```
python manage.py migrate qm_app zero
```

10. to fake migration apply

```
python manage.py migrate --fake qm_app 0004
```

11. to merge the conflicting migrations

```
python manage.py makemigrations --merge
```

12. to make migrations and apply

```
python manage.py makemigrations
python manage.py migrate
```

13. update css and js in production

```
docker compose exec web python manage.py collectstatic --noinput

# Future workflow (after the fix):
<!-- 1. Update CSS/JS files locally -->
2. docker compose build web
3. docker compose up -d web
<!-- 4. collectstatic runs automatically during container startup -->
```

### Monitoring

You can add monitoring by integrating Prometheus and Grafana. Example configurations are not included in this base setup.

## Development

### Local Development (Conda Environment)

For local development using Conda, follow the [Development Environment Setup](#development-environment-setup) section above.

### Docker Development

Alternatively, for local development using Docker, you can use:

```bash
docker compose -f docker-compose.dev.yml up
```

This will start the application with auto-reload enabled and development-friendly settings.

## Updates

To update the application:

1. Pull the latest changes:

```bash
git pull
```

2. Rebuild and restart the containers:

```bash
docker compose down
docker compose up -d --build

docker compose down -v
docker compose build --no-cache
docker compose up -d
```

3. Run migrations if needed:

```bash
docker compose exec web python manage.py migrate
```

## Troubleshooting

Check logs:

```bash
docker compose logs web
docker compose logs nginx
docker compose logs db
docker compose logs redis
```

## License

[Specify your license here]

echo "DEBUG=True" > .env.override
echo "SECURE_SSL_REDIRECT=False" >> .env.override
docker compose --env-file .env.override up -d --build

### Troubleshooting the Cron Job

If the cron job isn't working:

1. Check script permissions: `ls -l scripts/fetch_jenkins_data.sh`
2. Verify the user has Docker permissions: `groups`
3. Check logs directory exists and is writable: `ls -ld logs/`
4. Ensure Docker containers are running: `docker compose ps`
5. Try running the script manually: `./scripts/fetch_jenkins_data.sh`
6. Check the logs: `tail -f logs/cron.log`

### Monitoring

The cron job's activity is logged in several places:

1. `logs/cron.log` - Direct output from the cron job
2. Application logs - Detailed fetch operation logs
3. Database - Each server's last sync timestamp
4. Settings page - Shows last sync time for each server

## MCP Server

### Configuration

```json
{
  "mcpServers": {
    "context7": {
      "type": "stdio",
      "command": "~/.nvm/versions/node/v20.18.2/bin/node",
      "args": [
        "~/.nvm/versions/node/v20.18.2/lib/node_modules/@upstash/context7-mcp/dist/index.js"
      ]
    },
    "mcp-atlassian": {
      "command": "uvx",
      "args": [
        "mcp-atlassian",
        "--enabled-tools",
        "confluence_search,confluence_get_page,confluence_create_page,confluence_update_page,jira_get_issue,jira_search,jira_update_issue"
      ],
      "env": {
        "JIRA_URL": "https://strategyagile.atlassian.net",
        "JIRA_USERNAME": "xuyin@microstrategy.com",
        "JIRA_API_TOKEN": "<JIRA_API_TOKEN>",
        "CONFLUENCE_URL": "https://your-company.atlassian.net/wiki",
        "CONFLUENCE_USERNAME": "xuyin@microstrategy.com",
        "CONFLUENCE_API_TOKEN": "<CONFLUENCE_API_TOKEN>"
      }
    }
  }
}
```

### Github MCP Installation

1. download

```bash
curl -L https://github.com/github/github-mcp-server/releases/download/v0.29.0/github-mcp-server_Darwin_x86_64.tar.gz -o mcp.tar.gz \
&& tar -xzf mcp.tar.gz \
&& chmod +x github-mcp-server
```

2. move to local bin

```bash
# Move the binary to a global location
sudo mv github-mcp-server /usr/local/bin/

# trust the binary-optional
sudo xattr -rd com.apple.quarantine github-mcp-server

# Verify it works from any directory
github-mcp-server --version
```

### Atlassian MCP 
- https://personal-1d37018d.mintlify.app/docs/tools-reference 