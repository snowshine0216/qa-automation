"""
Database Backup API Views
Provides RESTful interface for managing database backups
"""

import os
import logging
from pathlib import Path
from django.conf import settings
from django.http import JsonResponse, HttpResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status

# # Add backup directory to Python path
# backup_dir = Path(settings.BASE_DIR) / 'qm_app' / 'services' / 'db_service' / 'backup'
# sys.path.insert(0, str(backup_dir))
backup_dir = Path('/app/backups')

try:
    from qm_app.services.db_service.backup.db_backup import DatabaseBackup
except ImportError as e:
    logging.error(f"Failed to import backup module: {e}")
    DatabaseBackup = None

logger = logging.getLogger(__name__)


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def create_backup(request):
    """
    Create database backup

    POST /api/backup/create/
    {
        "type": "full|schema|data",  // Backup type, default full
        "retention_days": 7          // Retention days, default 7
    }
    """
    if not DatabaseBackup:
        return Response(
            {"error": "Backup module not available"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        # Parse request parameters
        backup_type = request.data.get('type', 'full')
        retention_days = request.data.get('retention_days', 7)

        # Validate parameters
        if backup_type not in ['full', 'schema', 'data']:
            return Response(
                {"error": "Invalid backup type, supported: full, schema, data"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create backup instance
        backup = DatabaseBackup(
            retention_days=retention_days
        )

        # Execute backup
        result = backup.run_backup(
            backup_type=backup_type
        )

        if result['success']:
            # Get backup file information
            backup_info = None
            if result['backup_path'] and os.path.exists(result['backup_path']):
                stat = os.stat(result['backup_path'])
                backup_info = {
                    'path': result['backup_path'],
                    'filename': os.path.basename(result['backup_path']),
                    'size_bytes': stat.st_size,
                    'size_mb': round(stat.st_size / 1024 / 1024, 2),
                    'created_at': result['timestamp']
                }

            logger.info(f"Created {backup_type} backup")

            return Response({
                "success": True,
                "message": result['message'],
                "backup": backup_info,
                "timestamp": result['timestamp']
            }, status=status.HTTP_201_CREATED)
        else:
            logger.error(f"Backup creation failed: {result['message']}")
            return Response(
                {"error": result['message']},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    except Exception as e:
        logger.error(f"Error occurred during backup creation: {str(e)}")
        return Response(
            {"error": f"Backup creation failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def list_backups(request):
    """
    Get backup file list

    GET /api/backup/list/
    """
    if not DatabaseBackup:
        return Response(
            {"error": "Backup module not available"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        backup = DatabaseBackup()
        backups = backup.get_backup_list()

        # Calculate statistics
        total_files = len(backups)
        total_size = sum(b['size'] for b in backups)

        return Response({
            "success": True,
            "backups": backups,
            "statistics": {
                "total_files": total_files,
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / 1024 / 1024, 2)
            }
        })

    except Exception as e:
        logger.error(f"Error occurred while getting backup list: {str(e)}")
        return Response(
            {"error": f"Failed to get backup list: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['DELETE'])
@permission_classes([AllowAny])
def delete_backup(request, filename):
    """
    Delete specified backup file

    DELETE /api/backup/delete/<filename>/
    """
    try:
        # backup_dir = Path('/Users/xuyin/Documents/Repository')
        backup_file = backup_dir / filename

        # Security check: ensure filename is a backup file
        if not (filename.startswith('pg_backup_') and filename.endswith('.dump')) or not backup_file.exists():
            return Response(
                {"error": "Backup file does not exist"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Delete file
        backup_file.unlink()

        logger.info(f"Deleted backup file: {filename}")

        return Response({
            "success": True,
            "message": f"Backup file {filename} has been deleted"
        })

    except Exception as e:
        logger.error(f"Error occurred while deleting backup file: {str(e)}")
        return Response(
            {"error": f"Failed to delete backup file: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def download_backup(request, filename):
    """
    Download backup file

    GET /api/backup/download/<filename>/
    """
    try:
        # backup_dir = Path('/Users/xuyin/Documents/Repository')
        backup_file = backup_dir / filename

        # Security check: ensure filename is a backup file
        if not (filename.startswith('pg_backup_') and filename.endswith('.dump')) or not backup_file.exists():
            raise Http404("Backup file does not exist")

        # Read file content
        with open(backup_file, 'rb') as f:
            response = HttpResponse(f.read(), content_type='application/octet-stream')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'

        logger.info(f"Downloaded backup file: {filename}")

        return response

    except Exception as e:
        logger.error(f"Error occurred while downloading backup file: {str(e)}")
        raise Http404("File download failed")


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def cleanup_backups(request):
    """
    Clean up expired backup files

    POST /api/backup/cleanup/
    {
        "retention_days": 7  // Retention days, default 7
    }
    """
    if not DatabaseBackup:
        return Response(
            {"error": "Backup module not available"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    try:
        retention_days = request.data.get('retention_days', 7)

        backup = DatabaseBackup(
            retention_days=retention_days
        )

        # Get file list before cleanup
        before_cleanup = backup.get_backup_list()
        before_count = len(before_cleanup)
        before_size = sum(b['size'] for b in before_cleanup)

        # Execute cleanup
        backup.cleanup_old_backups()

        # Get file list after cleanup
        after_cleanup = backup.get_backup_list()
        after_count = len(after_cleanup)
        after_size = sum(b['size'] for b in after_cleanup)

        deleted_count = before_count - after_count
        freed_size = before_size - after_size

        logger.info(f"Executed backup cleanup, deleted {deleted_count} files")

        return Response({
            "success": True,
            "message": f"Cleanup completed, deleted {deleted_count} files",
            "statistics": {
                "deleted_files": deleted_count,
                "freed_size_bytes": freed_size,
                "freed_size_mb": round(freed_size / 1024 / 1024, 2),
                "remaining_files": after_count,
                "remaining_size_mb": round(after_size / 1024 / 1024, 2)
            }
        })

    except Exception as e:
        logger.error(f"Error occurred while cleaning up backup files: {str(e)}")
        return Response(
            {"error": f"Failed to cleanup backup files: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def backup_status(request):
    """
    Get backup system status

    GET /api/backup/status/
    """
    try:
        # backup_dir = Path('/Users/xuyin/Documents/Repository')

        # Check backup directory
        backup_dir_exists = backup_dir.exists()
        backup_dir_writable = backup_dir.is_dir() and os.access(backup_dir, os.W_OK) if backup_dir_exists else False

        # Check database connection
        db_settings = settings.DATABASES['default']
        db_config = {
            'host': db_settings.get('HOST', 'localhost'),
            'port': db_settings.get('PORT', '5432'),
            'name': db_settings.get('NAME', 'quality_management'),
            'user': db_settings.get('USER', 'postgres'),
        }

        # Check pg_dump command
        import subprocess
        try:
            subprocess.run(['pg_dump', '--version'], capture_output=True, check=True)
            pg_dump_available = True
        except (subprocess.CalledProcessError, FileNotFoundError):
            pg_dump_available = False

        # Get backup statistics
        backup_stats = {"total_files": 0, "total_size_mb": 0, "latest_backup": None}
        if DatabaseBackup:
            try:
                backup = DatabaseBackup()
                backups = backup.get_backup_list()
                backup_stats = {
                    "total_files": len(backups),
                    "total_size_mb": round(sum(b['size'] for b in backups) / 1024 / 1024, 2),
                    "latest_backup": backups[0]['name'] if backups else None
                }
            except Exception:
                pass

        overall_status = (
            backup_dir_exists and
            backup_dir_writable and
            pg_dump_available and
            DatabaseBackup is not None
        )

        return Response({
            "success": True,
            "status": "healthy" if overall_status else "unhealthy",
            "checks": {
                "backup_directory_exists": backup_dir_exists,
                "backup_directory_writable": backup_dir_writable,
                "pg_dump_available": pg_dump_available,
                "backup_module_loaded": DatabaseBackup is not None
            },
            "database_config": {
                "host": db_config['host'],
                "port": db_config['port'],
                "database": db_config['name'],
                "user": db_config['user']
            },
            "backup_statistics": backup_stats
        })

    except Exception as e:
        logger.error(f"Error occurred while getting backup status: {str(e)}")
        return Response(
            {"error": f"Failed to get backup status: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# For backward compatibility, keep class-based view
@method_decorator([csrf_exempt], name='dispatch')
class BackupManagementView(View):
    """Backup management view base class"""

    def get(self, request):
        """Get backup management page (if web interface is needed)"""
        # This can render a management page template
        # Currently only returns JSON response
        return JsonResponse({
            "message": "Please use API endpoints for backup management",
            "endpoints": {
                "create": "/api/backup/create/",
                "list": "/api/backup/list/",
                "status": "/api/backup/status/",
                "cleanup": "/api/backup/cleanup/"
            }
        })
