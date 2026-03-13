#!/usr/bin/env python
"""
PostgreSQL Database Backup Service
Supports full backup, file cleanup, logging and error handling
"""


import os
import sys
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List


# Django setup for accessing settings
import django
from django.conf import settings
# Add project root to path
sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.utils.logger import app_logger as logger


class DatabaseBackup:
    def __init__(self, backup_dir: str = "/app/backups", retention_days: int = 7):
        """
        Initialize backup service

        Args:
            backup_dir: Directory to store backup files, default: /app/backups
            retention_days: Number of days to retain backup files
        """
        self.backup_dir = Path(backup_dir)
        self.retention_days = retention_days
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Ensure backup directory exists
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        # # Setup logging
        # self.setup_logging()

        # Get database configuration from Django settings
        db_settings = settings.DATABASES['default']
        self.db_config = {
            'host': db_settings.get('HOST', 'localhost'),
            'port': db_settings.get('PORT', '5432'),
            'name': db_settings.get('NAME', 'quality_management'),
            'user': db_settings.get('USER', 'postgres'),
            'password': db_settings.get('PASSWORD', 'postgres'),
        }

    def create_backup(self, backup_type: str = "full") -> Optional[str]:
        """
        Create database backup using custom format

        Args:
            backup_type: Type of backup (full/schema/data)

        Returns:
            Backup file path or None if failed
        """
        backup_filename = f"pg_backup_{backup_type}_{self.timestamp}.sql"
        backup_path = self.backup_dir / backup_filename

        # Build pg_dump command with SQL format
        cmd = [
            'pg_dump',
            f'--host={self.db_config["host"]}',
            f'--port={self.db_config["port"]}',
            f'--username={self.db_config["user"]}',
            f'--dbname={self.db_config["name"]}',
            '-b',   # Include large objects
            '-v',   # Verbose output
            '-f', str(backup_path),  # Output file
            '--no-owner',
            '--no-privileges',
        ]

        # Add parameters based on backup type
        if backup_type == "schema":
            cmd.append('--schema-only')
        elif backup_type == "data":
            cmd.append('--data-only')
        # full backup doesn't need additional parameters

        # Set environment variables
        env = os.environ.copy()
        env['PGPASSWORD'] = self.db_config['password']

        try:
            logger.info(f"Starting {backup_type} backup: {backup_filename}")

            result = subprocess.run(
                cmd,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                timeout=3600  # 1 hour timeout
            )

            if result.returncode == 0:
                file_size = backup_path.stat().st_size
                logger.info(
                    f"Backup created successfully: {backup_path} (size: {file_size / 1024 / 1024:.2f} MB)")
                return str(backup_path)
            else:
                logger.error(f"Backup creation failed: {result.stderr}")
                if backup_path.exists():
                    backup_path.unlink()  # Remove failed backup file
                return None

        except subprocess.TimeoutExpired:
            logger.error("Backup operation timed out")
            if backup_path.exists():
                backup_path.unlink()
            return None
        except Exception as e:
            logger.error(f"Error during backup process: {str(e)}")
            if backup_path.exists():
                backup_path.unlink()
            return None

    def cleanup_old_backups(self):
        """Clean up expired backup files"""
        cutoff_date = datetime.now() - timedelta(days=self.retention_days)
        cutoff_timestamp = cutoff_date.strftime("%Y%m%d")

        try:
            deleted_count = 0
            total_size_freed = 0

            for backup_file in self.backup_dir.glob("pg_backup_*.sql*"):
                # Extract timestamp from filename
                try:
                    parts = backup_file.stem.split('_')
                    if len(parts) >= 3:
                        # Remove possible extension
                        file_timestamp = parts[-2].split('.')[0]
                        # Extract date part YYYYMMDD
                        file_date = file_timestamp[:8]

                        if file_date < cutoff_timestamp:
                            file_size = backup_file.stat().st_size
                            backup_file.unlink()
                            deleted_count += 1
                            total_size_freed += file_size
                            logger.info(
                                f"Deleted expired backup: {backup_file.name}")
                except (ValueError, IndexError) as e:
                    logger.warning(
                        f"Unable to parse backup file timestamp: {backup_file.name}, error: {e}")
                    continue

            if deleted_count > 0:
                logger.info(
                    f"Cleanup completed: deleted {deleted_count} files, freed {total_size_freed / 1024 / 1024:.2f} MB")
            else:
                logger.info("No expired backup files to clean up")

        except Exception as e:
            logger.error(f"Error during backup cleanup: {str(e)}")

    def get_backup_list(self) -> List[dict]:
        """
        Get list of backup files

        Returns:
            List of backup file information
        """
        backups = []

        try:
            for backup_file in sorted(self.backup_dir.glob("pg_backup_*.sql*"), reverse=True):
                stat = backup_file.stat()
                backups.append({
                    'name': backup_file.name,
                    'path': str(backup_file),
                    'size': stat.st_size,
                    'size_mb': round(stat.st_size / 1024 / 1024, 2),
                    'created': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    'type': 'sql' if backup_file.suffix == '.sql' else 'compressed'
                })
        except Exception as e:
            logger.error(f"Error getting backup list: {str(e)}")

        return backups

    def run_backup(self, backup_type: str = "full") -> dict:
        """
        Execute complete backup workflow

        Args:
            backup_type: Type of backup

        Returns:
            Backup result information
        """
        result = {
            'success': False,
            'backup_path': None,
            'message': '',
            'timestamp': self.timestamp
        }

        try:
            # Create backup in SQL format
            backup_path = self.create_backup(backup_type)
            if not backup_path:
                result['message'] = 'Backup creation failed'
                return result

            # Clean up old backups
            self.cleanup_old_backups()

            result.update({
                'success': True,
                'backup_path': backup_path,
                'message': f'{backup_type} backup created successfully'
            })

        except Exception as e:
            result['message'] = f'Error during backup process: {str(e)}'
            logger.error(result['message'])

        return result


def main():

    backup = DatabaseBackup(
    )

    # Execute backup
    result = backup.run_backup(

    )

    if result['success']:
        print(f"✅ {result['message']}")
        print(f"📁 Backup file: {result['backup_path']}")
    else:
        print(f"❌ {result['message']}")
        sys.exit(1)


if __name__ == '__main__':
    main()
