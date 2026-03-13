from django.http import JsonResponse
from django.db import connection
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
import redis
import time


@csrf_exempt
@require_http_methods(["GET"])
def health_check(request):
    """
    Comprehensive health check endpoint for the Django application.

    Checks:
    - Application status
    - Database connectivity (PostgreSQL)
    - Redis connectivity
    - MSSQL/SQL Server connectivity (if configured)

    Returns:
        JsonResponse with health status and component details
    """
    health_data = {
        "status": "healthy",
        "timestamp": time.time(),
        "application": "Quality Management Dashboard",
        "version": "1.0.0",
        "components": {}
    }

    overall_healthy = True

    # Check PostgreSQL database
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        health_data["components"]["database"] = {
            "status": "healthy",
            "type": "postgresql",
            "message": "Connected successfully"
        }
    except Exception as e:
        health_data["components"]["database"] = {
            "status": "unhealthy",
            "type": "postgresql",
            "message": f"Database connection failed: {str(e)}"
        }
        overall_healthy = False

    # Check Redis cache
    try:
        redis_config = getattr(settings, 'CACHES', {}).get('default', {})
        if redis_config.get('BACKEND') == 'django_redis.cache.RedisCache':
            location = redis_config.get('LOCATION', 'redis://localhost:6379/1')
            # Parse Redis URL
            redis_url = location.replace('redis://', '')
            if '/' in redis_url:
                host_port, db = redis_url.split('/')
                db = int(db)
            else:
                host_port = redis_url
                db = 0

            if ':' in host_port:
                host, port = host_port.split(':')
                port = int(port)
            else:
                host = host_port
                port = 6379

            # Test Redis connection
            r = redis.Redis(host=host, port=port, db=db, socket_connect_timeout=5)
            r.ping()
            health_data["components"]["redis"] = {
                "status": "healthy",
                "type": "redis",
                "message": "Connected successfully"
            }
        else:
            health_data["components"]["redis"] = {
                "status": "not_configured",
                "type": "redis",
                "message": "Redis not configured or using dummy cache"
            }
    except Exception as e:
        health_data["components"]["redis"] = {
            "status": "unhealthy",
            "type": "redis",
            "message": f"Redis connection failed: {str(e)}"
        }
        # Redis failure is not critical for basic functionality
        # overall_healthy remains True

    # Check MSSQL/SQL Server connectivity (if configured)
    try:
        aba_sql_server = getattr(settings, 'ABA_SQL_SERVER', None)
        if aba_sql_server:
            try:
                import pyodbc
            except ImportError:
                health_data["components"]["mssql"] = {
                    "status": "not_available",
                    "type": "mssql",
                    "message": "pyodbc not available (unixODBC not installed)"
                }
                raise ImportError("pyodbc not available")

            sql_server_driver = getattr(settings, 'SQL_SERVER_DRIVER', 'ODBC Driver 17 for SQL Server')
            aba_sql_database = getattr(settings, 'ABA_SQL_SERVER_DATABASE', '')
            aba_sql_username = getattr(settings, 'ABA_SQL_SERVER_USERNAME', '')
            aba_sql_password = getattr(settings, 'ABA_SQL_SERVER_PASSWORD', '')
            aba_sql_port = getattr(settings, 'ABA_SQL_SERVER_PORT', 1433)

            # Build connection string
            conn_str = (
                f"DRIVER={{{sql_server_driver}}};"
                f"SERVER={aba_sql_server},{aba_sql_port};"
                f"DATABASE={aba_sql_database};"
                f"UID={aba_sql_username};"
                f"PWD={aba_sql_password};"
                "TrustServerCertificate=yes;"
            )

            # Test connection
            conn = pyodbc.connect(conn_str, timeout=10)
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            conn.close()

            health_data["components"]["mssql"] = {
                "status": "healthy",
                "type": "mssql",
                "message": "Connected successfully"
            }
        else:
            health_data["components"]["mssql"] = {
                "status": "not_configured",
                "type": "mssql",
                "message": "MSSQL not configured"
            }
    except Exception as e:
        health_data["components"]["mssql"] = {
            "status": "unhealthy",
            "type": "mssql",
            "message": f"MSSQL connection failed: {str(e)}"
        }
        # MSSQL failure is not critical for basic functionality
        # overall_healthy remains True

    # Set overall status
    if not overall_healthy:
        health_data["status"] = "unhealthy"

    # Return appropriate HTTP status code
    status_code = 200 if overall_healthy else 503

    return JsonResponse(health_data, status=status_code)


@csrf_exempt
@require_http_methods(["GET"])
def simple_health_check(request):
    """
    Simple health check that only verifies the application is running.
    Useful for basic liveness probes.

    Returns:
        JsonResponse with basic status
    """
    return JsonResponse({
        "status": "healthy",
        "message": "Application is running",
        "timestamp": time.time()
    })


@csrf_exempt
@require_http_methods(["GET"])
def readiness_check(request):
    """
    Readiness check that verifies the application is ready to serve traffic.
    Checks critical dependencies like database connectivity.

    Returns:
        JsonResponse with readiness status
    """
    try:
        # Check critical dependency: Database
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()

        return JsonResponse({
            "status": "ready",
            "message": "Application is ready to serve traffic",
            "timestamp": time.time()
        })
    except Exception as e:
        return JsonResponse({
            "status": "not_ready",
            "message": f"Application not ready: {str(e)}",
            "timestamp": time.time()
        }, status=503)
