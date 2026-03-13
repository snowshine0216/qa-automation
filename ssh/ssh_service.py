import asyncio
import logging
from pathlib import Path
from typing import Optional

import asyncssh

from qm_app.utils.logger import app_logger as LOGGER


class SimpleSSHServer(asyncssh.SSHServer):
    """A very small SSH server implementation with password authentication."""

    def __init__(self, username: str, password: str) -> None:
        self._username = username
        self._password = password

    # Authentication -----------------------------------------------------------------
    def connection_made(self, conn: asyncssh.SSHServerConnection) -> None:  # noqa: D401, N802
        LOGGER.info('SSH connection received from %s', conn.get_extra_info('peername'))

    def begin_auth(self, username: str) -> bool:  # noqa: D401, N802
        # Trigger password auth if username matches
        return True

    def password_auth_supported(self) -> bool:  # noqa: D401, N802
        return True

    def validate_password(self, username: str, password: str) -> bool:  # noqa: D401, N802
        return username == self._username and password == self._password


class SimpleSSHServerSession(asyncssh.SSHServerSession):
    """Session handler which simply runs commands on the underlying OS shell."""

    def __init__(self) -> None:  # noqa: D401
        self._process: Optional[asyncio.subprocess.Process] = None

    # Session lifecycle -------------------------------------------------------------
    async def shell_requested(self):  # noqa: D401
        """Handle interactive shell sessions (PTY)."""
        self._process = await asyncio.create_subprocess_shell(
            '/bin/bash',
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        return True

    async def exec_requested(self, command: str):  # noqa: D401
        """Execute a single command and connect pipes."""
        self._process = await asyncio.create_subprocess_shell(
            command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        return True

    def data_received(self, data, datatype):  # noqa: D401, N802
        if self._process and self._process.stdin:
            self._process.stdin.write(data.encode())

    def connection_lost(self, exc):  # noqa: D401, N802
        if self._process and self._process.returncode is None:
            self._process.kill()

    async def session_started(self):  # noqa: D401
        if not self._process:
            return

        # Read from process STDOUT and forward to client.
        try:
            while True:
                data = await self._process.stdout.read(1024)
                if not data:
                    break
                self._chan.write(data)
        finally:
            await self._process.wait()
            self._chan.exit(self._process.returncode or 0)


async def _start_server(
    host_key_path: Path,
    host: str = '0.0.0.0',
    port: int = 8022,
    username: str = 'test',
    password: str = 'password',
):
    """Internal helper to start the AsyncSSH server."""
    # Ensure host key exists -----------------------------------------------------------------
    if not host_key_path.exists():
        LOGGER.info('Generating SSH host key at %s', host_key_path)
        host_key = asyncssh.generate_private_key('ssh-rsa', 2048)
        host_key.write_private_key_file(host_key_path)

    server = await asyncssh.listen(
        host,
        port,
        server_factory=lambda: SimpleSSHServer(username, password),
        session_factory=SimpleSSHServerSession,
        server_host_keys=[str(host_key_path)],
    )

    LOGGER.info('SSH server listening on %s:%d - username="%s" password="%s"', host, port, username, password)
    await server.wait_closed()


def start_ssh_server(
    host: str = '0.0.0.0',
    port: int = 8022,
    username: str = 'test',
    password: str = 'password',
    host_key_file: str | Path | None = None,
) -> None:
    """Public API to start the SSH server.

    Usage (from command line):
    --------------------------------------------------------------------
        python -m ssh.ssh_service  # Starts server with defaults

        or programmatically:

        from ssh.ssh_service import start_ssh_server
        start_ssh_server(port=2222, username='admin', password='secret')
    """
    if host_key_file is None:
        host_key_file = Path(__file__).with_name('ssh_host_key')
    else:
        host_key_file = Path(host_key_file)

    try:
        asyncio.run(_start_server(host_key_file, host, port, username, password))
    except (OSError, asyncssh.Error) as exc:
        LOGGER.error('SSH server failed: %s', exc)


if __name__ == '__main__':
    start_ssh_server()
