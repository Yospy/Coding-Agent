"""Tests for Docker sandbox functionality.

This module tests the DockerSandbox class and check_docker_available function,
ensuring secure and reliable command execution in isolated containers.
"""

import asyncio
import os
import tempfile
import time
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from fusion.sandbox.docker import DockerSandbox, check_docker_available, DOCKER_AVAILABLE


# Skip all tests if Docker is not available
pytestmark = pytest.mark.skipif(
    not DOCKER_AVAILABLE or not check_docker_available()[0],
    reason="Docker not available or not running"
)


class TestDockerAvailability:
    """Test Docker availability checking."""

    def test_check_docker_available_when_running(self):
        """Test that Docker is detected when running."""
        available, msg = check_docker_available()
        assert available is True
        assert msg == ""

    def test_check_docker_available_fast(self):
        """Test that availability check completes quickly."""
        start = time.time()
        check_docker_available()
        duration = time.time() - start
        assert duration < 2.0, "Availability check should complete in < 2 seconds"

    @patch('fusion.sandbox.docker.DOCKER_AVAILABLE', False)
    def test_check_docker_unavailable_no_sdk(self):
        """Test error message when Docker SDK not installed."""
        available, msg = check_docker_available()
        assert available is False
        assert "not installed" in msg.lower()


class TestBasicExecution:
    """Test basic command execution."""

    @pytest.mark.asyncio
    async def test_simple_command(self):
        """Test execution of a simple echo command."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("echo 'test'")

            assert "test" in stdout
            assert code == 0
            assert stderr == ""

    @pytest.mark.asyncio
    async def test_command_with_error_exit_code(self):
        """Test command that exits with non-zero code."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("exit 42")

            assert code == 42

    @pytest.mark.asyncio
    async def test_command_with_stderr_output(self):
        """Test command that writes to stderr."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("echo 'error message' >&2")

            assert "error message" in stderr
            assert code == 0

    @pytest.mark.asyncio
    async def test_empty_command(self):
        """Test that empty command returns error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("")

            assert code == -1
            assert "empty command" in stderr.lower()

    @pytest.mark.asyncio
    async def test_multiline_command(self):
        """Test execution of multi-line commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            command = """
            echo 'line1'
            echo 'line2'
            echo 'line3'
            """
            stdout, stderr, code = await sandbox.run(command)

            assert "line1" in stdout
            assert "line2" in stdout
            assert "line3" in stdout
            assert code == 0


class TestTimeout:
    """Test timeout handling."""

    @pytest.mark.asyncio
    async def test_timeout_enforcement(self):
        """Test that long-running commands are terminated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            start = time.time()
            stdout, stderr, code = await sandbox.run("sleep 10", timeout=2)
            duration = time.time() - start

            assert code == -1
            assert "timeout" in stderr.lower()
            assert duration < 3.0, "Timeout should enforce 2 second limit"

    @pytest.mark.asyncio
    async def test_command_completes_before_timeout(self):
        """Test that fast commands complete normally even with timeout."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("echo 'fast'", timeout=5)

            assert "fast" in stdout
            assert code == 0


class TestWorkspaceMount:
    """Test workspace mounting and file access."""

    @pytest.mark.asyncio
    async def test_read_file_from_host(self):
        """Test reading a file created on host from container."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create file on host
            test_file = Path(tmpdir) / "test.txt"
            test_file.write_text("hello from host")

            # Read from container
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("cat /workspace/test.txt")

            assert "hello from host" in stdout
            assert code == 0

    @pytest.mark.asyncio
    async def test_write_file_from_container(self):
        """Test writing a file from container that appears on host."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # Write from container
            stdout, stderr, code = await sandbox.run(
                "echo 'hello from container' > /workspace/output.txt"
            )
            assert code == 0

            # Verify on host
            output_file = Path(tmpdir) / "output.txt"
            assert output_file.exists()
            assert "hello from container" in output_file.read_text()

    @pytest.mark.asyncio
    async def test_bidirectional_file_access(self):
        """Test reading and writing files bidirectionally."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create input file on host
            input_file = Path(tmpdir) / "input.txt"
            input_file.write_text("original content")

            # Modify from container
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run(
                "cat /workspace/input.txt > /workspace/output.txt && "
                "echo ' modified' >> /workspace/output.txt"
            )
            assert code == 0

            # Verify on host
            output_file = Path(tmpdir) / "output.txt"
            assert output_file.exists()
            content = output_file.read_text()
            assert "original content" in content
            assert "modified" in content

    @pytest.mark.asyncio
    async def test_workspace_is_working_directory(self):
        """Test that container starts in /workspace directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            stdout, stderr, code = await sandbox.run("pwd")

            assert "/workspace" in stdout
            assert code == 0


class TestContainerCleanup:
    """Test container lifecycle and cleanup."""

    @pytest.mark.asyncio
    async def test_no_orphaned_containers_after_success(self):
        """Test that containers are removed after successful execution."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            await sandbox.run("echo 'cleanup test'")

            # Check for orphaned containers
            import docker
            client = docker.from_env()
            containers = client.containers.list(
                all=True,
                filters={"name": "fusion-sandbox"}
            )

            assert len(containers) == 0, "No fusion-sandbox containers should remain"

    @pytest.mark.asyncio
    async def test_cleanup_after_timeout(self):
        """Test that containers are removed even after timeout."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            await sandbox.run("sleep 10", timeout=1)

            # Check for orphaned containers
            import docker
            client = docker.from_env()
            containers = client.containers.list(
                all=True,
                filters={"name": "fusion-sandbox"}
            )

            assert len(containers) == 0, "Containers should be cleaned up after timeout"


class TestOutputStreaming:
    """Test output streaming functionality."""

    @pytest.mark.asyncio
    async def test_streaming_callback(self):
        """Test that streaming callback receives output."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            received_chunks = []
            def callback(chunk: str):
                received_chunks.append(chunk)

            stdout, stderr, code = await sandbox.run(
                "echo 'streaming test'",
                stream_callback=callback
            )

            assert code == 0
            # Callback should have been called with output
            all_output = ''.join(received_chunks)
            assert "streaming test" in all_output


class TestErrorHandling:
    """Test error handling scenarios."""

    @pytest.mark.asyncio
    async def test_missing_docker_image(self):
        """Test error when Docker image doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir, image="nonexistent:invalid")
            stdout, stderr, code = await sandbox.run("echo 'test'")

            assert code == -1
            assert "not found" in stderr.lower()
            assert "docker pull" in stderr.lower()

    @pytest.mark.asyncio
    async def test_invalid_workdir(self):
        """Test error when workdir doesn't exist."""
        with pytest.raises(ValueError, match="does not exist"):
            DockerSandbox(workdir="/nonexistent/path/to/nowhere")

    @pytest.mark.asyncio
    async def test_command_with_special_characters(self):
        """Test command with special shell characters."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # Test various special characters
            stdout, stderr, code = await sandbox.run("echo 'test$VAR'")
            assert "test$VAR" in stdout
            assert code == 0

            stdout, stderr, code = await sandbox.run('echo "quotes test"')
            assert "quotes test" in stdout
            assert code == 0


class TestConcurrentExecution:
    """Test concurrent command execution."""

    @pytest.mark.asyncio
    async def test_concurrent_commands(self):
        """Test running multiple commands concurrently."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # Run multiple commands concurrently
            tasks = [
                sandbox.run(f"echo 'command {i}'")
                for i in range(5)
            ]

            results = await asyncio.gather(*tasks)

            # All should succeed
            for i, (stdout, stderr, code) in enumerate(results):
                assert f"command {i}" in stdout
                assert code == 0


class TestCustomImage:
    """Test using custom Docker images."""

    @pytest.mark.asyncio
    async def test_custom_image(self):
        """Test using a different Docker image."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Use alpine image (lighter than python)
            sandbox = DockerSandbox(workdir=tmpdir, image="alpine:latest")
            stdout, stderr, code = await sandbox.run("echo 'alpine test'")

            assert "alpine test" in stdout
            assert code == 0
