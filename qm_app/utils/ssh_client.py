"""
Simple SSH Client for AWS operations - migrated from env_manage
"""

from pathlib import Path
import paramiko
import logging

logger = logging.getLogger(__name__)


class SshClient:
    """Simple SSH client for remote operations"""

    def __init__(self, host: str, username: str, password: str, port: int = 22):
        self.host = host
        self.username = username
        self.password = password
        self.port = port
        self.client = None
        self.connect()

    def connect(self):
        """Establish SSH connection"""
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.client.connect(
                hostname=self.host,
                username=self.username,
                password=self.password,
                port=self.port,
                timeout=30
            )
            logger.info(f"SSH connection established to {self.host}")
        except Exception as e:
            logger.error(f"Failed to connect to {self.host}: {str(e)}")
            raise

    def execute_command(self, command: str):
        """Execute command on remote server"""
        if not self.client:
            raise Exception("SSH client not connected")

        try:
            stdin, stdout, stderr = self.client.exec_command(command)
            return {
                'stdout': stdout.read().decode('utf-8'),
                'stderr': stderr.read().decode('utf-8'),
                'exit_code': stdout.channel.recv_exit_status()
            }
        except Exception as e:
            logger.error(f"Failed to execute command '{command}': {str(e)}")
            raise

    def upload_file(self, local_path: str, remote_path: str):
        """Upload file to remote server"""
        if not self.client:
            raise Exception("SSH client not connected")

        try:
            sftp = self.client.open_sftp()
            sftp.put(local_path, remote_path)
            sftp.close()
            logger.info(f"File uploaded: {local_path} -> {remote_path}")
        except Exception as e:
            logger.error(f"Failed to upload file: {str(e)}")
            raise

    def download_file(self, remote_path: str, local_path: str):
        """Download file from remote server"""
        if not self.client:
            raise Exception("SSH client not connected")

        try:
            sftp = self.client.open_sftp()
            sftp.get(remote_path, local_path)
            sftp.close()
            logger.info(f"File downloaded: {remote_path} -> {local_path}")
        except Exception as e:
            logger.error(f"Failed to download file: {str(e)}")
            raise

    def close(self):
        """Close SSH connection"""
        if self.client:
            self.client.close()
            logger.info(f"SSH connection closed to {self.host}")

    def _copy_dir(self, sftp, src_dir: Path, dest_dir: Path):
        for item in src_dir.rglob('*'):
            relative_path = item.relative_to(src_dir)
            remote_path = dest_dir / relative_path

            if item.is_dir():
                try:
                    sftp.mkdir(str(remote_path))
                except IOError:
                    pass
            else:
                sftp.put(str(item), str(remote_path))

    def copy(self, src_path: str, dest_path: str):
        try:
            sftp = self.client.open_sftp()
            src_path = Path(src_path)
            dest_path = Path(dest_path)

            if src_path.is_dir():
                self._copy_dir(sftp, src_path, dest_path)
            else:
                sftp.put(str(src_path), str(dest_path))
            sftp.close()
        except Exception as e:
            print("Error copying file:", str(e))
