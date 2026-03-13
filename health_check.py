#!/usr/bin/env python3
"""
Simple health check script that validates Django is running
without making HTTP requests that could interfere with API calls.
"""
import os
import sys
import psutil
import socket


def check_process_running():
    """Check if Django/gunicorn/uvicorn process is running"""
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = ' '.join(proc.info['cmdline'] or [])
            if any(keyword in cmdline.lower() for keyword in ['manage.py', 'gunicorn', 'uvicorn', 'wsgi', 'asgi']):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return False


def check_port_listening():
    """Check if port 8000 is listening without making HTTP requests"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)  # Very short timeout to minimize interference
        result = sock.connect_ex(('127.0.0.1', 8000))
        sock.close()
        return result == 0
    except Exception:
        return False


def main():
    """Main health check function - silent to avoid log spam"""
    checks = [
        check_process_running(),
        check_port_listening(),
    ]

    # Exit silently to avoid interfering with application logs
    all_passed = all(checks)
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
