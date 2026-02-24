"""Docker-based sandbox for secure command execution.

This module provides a Docker-based sandboxing system for executing shell commands
in isolated containers. It ensures safe execution of potentially untrusted code by
running commands in ephemeral Docker containers with controlled access to the host
filesystem.
"""

import asyncio
import uuid
from pathlib import Path
from typing import Callable, Optional

try:
    import docker
    from docker.errors import DockerException, ImageNotFound, APIError
    DOCKER_AVAILABLE = True
except ImportError:
    DOCKER_AVAILABLE = False
    docker = None  # type: ignore
    DockerException = Exception  # type: ignore
    ImageNotFound = Exception  # type: ignore
    APIError = Exception  # type: ignore


def check_docker_available() -> tuple[bool, str]:
    """Check if Docker daemon is accessible.

    This function verifies that:
    1. Docker Python SDK is installed
    2. Docker daemon is running
    3. Docker daemon is accessible (permissions)

    Returns:
        Tuple of (is_available, error_message).
        If available: (True, "")
        If unavailable: (False, "descriptive error message")

    Example:
        >>> available, msg = check_docker_available()
        >>> if not available:
        ...     print(f"Docker check failed: {msg}")
    """
    if not DOCKER_AVAILABLE:
        return (False, "Error: Docker Python SDK not installed. Install with: pip install docker")

    try:
        client = docker.from_env(timeout=1)
        client.ping()
        return (True, "")
    except DockerException as e:
        error_str = str(e).lower()
        if "permission denied" in error_str:
            return (False, "Error: Permission denied accessing Docker. Try running with sudo or add user to docker group.")
        elif "connection refused" in error_str or "connect" in error_str:
            return (False, "Error: Docker daemon not running. Please start Docker.")
        else:
            return (False, f"Error: Docker unavailable - {str(e)}")
    except FileNotFoundError:
        return (False, "Error: Docker not installed. Install from: https://docs.docker.com/get-docker/")
    except Exception as e:
        return (False, f"Error: Failed to connect to Docker - {str(e)}")


class DockerSandbox:
    """Docker-based sandbox for executing commands in isolated containers.

    This class provides a secure execution environment by running commands in
    ephemeral Docker containers. Each command execution creates a new container
    that is automatically removed after completion.

    Features:
    - Ephemeral containers (created per-command, auto-removed)
    - Workspace mounting at /workspace (read-write access)
    - Timeout enforcement for long-running commands
    - Optional output streaming via callback
    - Guaranteed cleanup even on errors

    Example:
        >>> import asyncio
        >>> sandbox = DockerSandbox(workdir="/tmp/myproject")
        >>> stdout, stderr, code = asyncio.run(sandbox.run("echo 'hello'"))
        >>> print(f"Output: {stdout}, Exit: {code}")
        Output: hello
        , Exit: 0

        >>> # With timeout
        >>> stdout, stderr, code = asyncio.run(
        ...     sandbox.run("sleep 10", timeout=2)
        ... )
        >>> print(stderr)
        Error: Command timed out after 2 seconds

        >>> # With streaming
        >>> def print_output(chunk: str):
        ...     print(chunk, end='')
        >>> asyncio.run(sandbox.run("echo 'streaming'", stream_callback=print_output))
    """

    def __init__(self, workdir: str, image: str = "python:3.11-slim"):
        """Initialize Docker sandbox.

        Args:
            workdir: Host directory to mount at /workspace in container
            image: Docker image to use for containers (default: python:3.11-slim)

        Raises:
            ValueError: If workdir doesn't exist
        """
        self._workdir = Path(workdir).resolve()
        if not self._workdir.exists():
            raise ValueError(f"Working directory does not exist: {self._workdir}")

        self._image = image
        self._client = None  # Lazy initialization

    def _get_client(self):
        """Get Docker client (lazy initialization)."""
        if self._client is None:
            self._client = docker.from_env()
        return self._client

    async def run(
        self,
        command: str,
        timeout: int = 30,
        stream_callback: Optional[Callable[[str], None]] = None
    ) -> tuple[str, str, int]:
        """Execute command in Docker container.

        Args:
            command: Shell command to execute
            timeout: Maximum execution time in seconds (default: 30)
            stream_callback: Optional callback for streaming output chunks

        Returns:
            Tuple of (stdout, stderr, exit_code)
            - stdout: Command standard output (empty string if none)
            - stderr: Command standard error (empty string if none)
            - exit_code: Command exit code (0 = success, -1 = error/timeout)

        Example:
            >>> sandbox = DockerSandbox(workdir="/tmp")
            >>> stdout, stderr, code = await sandbox.run("ls -la")
            >>> print(f"Files: {stdout}")

            >>> # With timeout
            >>> stdout, stderr, code = await sandbox.run("sleep 100", timeout=5)
            >>> assert code == -1
            >>> assert "timeout" in stderr.lower()
        """
        # Check Docker availability first
        available, msg = check_docker_available()
        if not available:
            return ("", msg, -1)

        # Validate command
        if not command or not command.strip():
            return ("", "Error: Empty command provided", -1)

        # Run with timeout enforcement
        try:
            result = await asyncio.wait_for(
                self._run_container(command, stream_callback),
                timeout=timeout
            )
            return result
        except asyncio.TimeoutError:
            return ("", f"Error: Command timed out after {timeout} seconds", -1)
        except Exception as e:
            return ("", f"Error: Unexpected error during execution - {str(e)}", -1)

    async def _run_container(
        self,
        command: str,
        stream_callback: Optional[Callable[[str], None]]
    ) -> tuple[str, str, int]:
        """Internal: run container via asyncio.to_thread.

        This method wraps the synchronous Docker SDK calls in asyncio.to_thread
        to avoid blocking the event loop.
        """
        return await asyncio.to_thread(
            self._run_container_sync, command, stream_callback
        )

    def _run_container_sync(
        self,
        command: str,
        stream_callback: Optional[Callable[[str], None]]
    ) -> tuple[str, str, int]:
        """Synchronous container execution (runs in thread pool).

        This is the actual implementation that interacts with Docker SDK.
        It creates an ephemeral container, executes the command, collects
        output, and ensures proper cleanup.
        """
        client = self._get_client()
        container = None

        try:
            # Create and start container
            container = client.containers.run(
                self._image,
                command=["sh", "-c", command],
                volumes={str(self._workdir): {'bind': '/workspace', 'mode': 'rw'}},
                working_dir="/workspace",
                detach=True,
                auto_remove=False,  # Manual cleanup for better control
                stdout=True,
                stderr=True,
                network_mode="bridge",
                name=f"fusion-sandbox-{uuid.uuid4().hex[:8]}"
            )

            # Collect output
            stdout_data = []
            stderr_data = []

            # Get logs (stdout and stderr are combined in Docker logs)
            # We need to get them separately
            try:
                # Wait for container to finish
                result = container.wait(timeout=None)  # No timeout here, handled by asyncio.wait_for
                exit_code = result.get('StatusCode', -1)

                # Get output
                logs = container.logs(stdout=True, stderr=False)
                if logs:
                    stdout_text = logs.decode('utf-8', errors='replace')
                    stdout_data.append(stdout_text)
                    if stream_callback:
                        stream_callback(stdout_text)

                logs = container.logs(stdout=False, stderr=True)
                if logs:
                    stderr_text = logs.decode('utf-8', errors='replace')
                    stderr_data.append(stderr_text)
                    if stream_callback:
                        stream_callback(stderr_text)

            except Exception as e:
                return ("", f"Error: Failed to collect container output - {str(e)}", -1)

            stdout = ''.join(stdout_data)
            stderr = ''.join(stderr_data)

            return (stdout, stderr, exit_code)

        except ImageNotFound:
            return (
                "",
                f"Error: Docker image '{self._image}' not found. Pull it with: docker pull {self._image}",
                -1
            )
        except APIError as e:
            error_str = str(e).lower()
            if "connection" in error_str or "refused" in error_str:
                return (
                    "",
                    "Error: Docker daemon unavailable. Please restart Docker and try again.",
                    -1
                )
            return ("", f"Error: Docker API error - {str(e)}", -1)
        except Exception as e:
            error_str = str(e).lower()
            # Detect Docker daemon crash or connection issues
            if any(term in error_str for term in ["connection", "refused", "reset", "broken pipe"]):
                return (
                    "",
                    "Error: Docker daemon connection lost. Please restart Docker and try again.",
                    -1
                )
            return ("", f"Error: Failed to run container - {str(e)}", -1)
        finally:
            # Always cleanup container
            if container:
                try:
                    container.remove(force=True)
                except Exception:
                    # Silently ignore cleanup errors
                    pass
