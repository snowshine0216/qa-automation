import multiprocessing

# Gunicorn application settings
bind = "0.0.0.0:8000"
workers = multiprocessing.cpu_count() * 2 + 1
timeout = 1800  # Increased to 1800 seconds (30 minutes) for long-running operations like code migration
keepalive = 10  # Increased from 5 to 10 seconds for better connection reuse

# Logging settings
errorlog = "-"  # Redirect to stderr
accesslog = "-"  # Redirect to stdout
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# Worker settings for ASGI
worker_class = "uvicorn.workers.UvicornWorker"
worker_tmp_dir = "/dev/shm"  # Using shared memory for worker heartbeat

# Security settings
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# ASGI specific settings
max_requests = 1000  # Restart worker after handling this many requests
max_requests_jitter = 100  # Add randomness to max_requests to avoid thundering herd
preload_app = True  # Load application code before worker processes are forked
