import multiprocessing
import os

# Uvicorn ASGI server configuration
host = "0.0.0.0"
port = 8000
workers = int(os.environ.get("UVICORN_WORKERS", multiprocessing.cpu_count() * 2 + 1))

# Application settings
app = "quality_management.asgi:application"
reload = False
log_level = "info"
access_log = True

# Performance settings
worker_class = "uvicorn.workers.UvicornWorker"
keepalive = 10  # Increased from 5 to 10 seconds for better connection reuse
timeout = 1800  # Increased to 1800 seconds (30 minutes) for long-running operations like code migration

# Logging
log_config = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s [%(process)d] [%(levelname)s] %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        "access": {
            "format": '%(asctime)s [%(process)d] [%(levelname)s] %(client_addr)s - "%(request_line)s" %(status_code)s',
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        "default": {
            "formatter": "default",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
        },
        "access": {
            "formatter": "access",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
        },
    },
    "loggers": {
        "uvicorn": {"handlers": ["default"], "level": "INFO", "propagate": False},
        "uvicorn.access": {"handlers": ["access"], "level": "INFO", "propagate": False},
    },
}

# SSL settings (for production if needed)
# ssl_keyfile = "/path/to/keyfile"
# ssl_certfile = "/path/to/certfile"

# Headers settings
server_header = True
date_header = True
