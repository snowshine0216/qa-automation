#!/usr/bin/env python
"""
Run the Django application with Uvicorn ASGI server.
This script starts the ASGI server with your Django application
using the Uvicorn server, allowing for async/await and httpx.
"""

import os
import sys
import argparse
from pathlib import Path

import uvicorn


def main():
    """Run the ASGI server with the specified parameters."""
    parser = argparse.ArgumentParser(description="Run Django with Uvicorn ASGI server")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload on code changes")
    parser.add_argument("--workers", type=int, default=1, help="Number of worker processes (default: 1)")
    parser.add_argument("--log-level", default="info",
                        choices=["critical", "error", "warning", "info", "debug", "trace"],
                        help="Log level (default: info)")

    args = parser.parse_args()

    # Add the project root to the Python path
    sys.path.insert(0, str(Path(__file__).resolve().parent))

    # Set the DJANGO_SETTINGS_MODULE environment variable
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

    # Run the ASGI server
    uvicorn.run(
        "quality_management.asgi:application",
        host=args.host,
        port=args.port,
        reload=args.reload,
        workers=args.workers,
        log_level=args.log_level,
    )


if __name__ == "__main__":
    main()
