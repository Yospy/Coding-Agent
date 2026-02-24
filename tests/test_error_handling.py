"""
Error Handling Tests for Fusion CLI

Tests error scenarios including:
- Network retry exhaustion
- Docker daemon crashes
- Session corruption recovery
- Permission errors
- Keyboard interrupt cleanup
"""

import os
import sys
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

# Add fusion to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from fusion.agent import (
    OpenAIClient,
    ContextLengthExceededError,
    APIKeyInvalidError,
    RateLimitError,
    NetworkError,
    ModelNotFoundError,
)
from fusion.session import SessionStorage
from fusion.tools.write_file import WriteFileTool
from fusion.sandbox.docker import DockerSandbox, check_docker_available


class TestNetworkRetryExhaustion:
    """Test network error handling and retry logic."""

    @pytest.mark.asyncio
    async def test_rate_limit_error_detected(self):
        """Test that rate limit errors are properly detected and wrapped."""
        # Test the error type detection logic
        client = OpenAIClient(api_key="sk-test", model="gpt-4")

        # Create a mock that raises RateLimitError-style exception
        mock_create = AsyncMock(side_effect=Exception("RateLimitError: Too many requests"))
        client.client.chat.completions.create = mock_create

        with pytest.raises(RateLimitError):
            await client.create_completion(
                messages=[{"role": "user", "content": "test"}],
                max_retries=0  # No retries
            )

    @pytest.mark.asyncio
    async def test_authentication_error_detected(self):
        """Test that authentication errors are properly detected."""
        client = OpenAIClient(api_key="sk-invalid", model="gpt-4")

        mock_create = AsyncMock(side_effect=Exception("AuthenticationError: Invalid API key"))
        client.client.chat.completions.create = mock_create

        with pytest.raises(APIKeyInvalidError):
            await client.create_completion(
                messages=[{"role": "user", "content": "test"}]
            )

    @pytest.mark.asyncio
    async def test_model_not_found_detected(self):
        """Test that model not found errors are properly detected."""
        client = OpenAIClient(api_key="sk-test", model="gpt-5-nonexistent")

        mock_create = AsyncMock(side_effect=Exception("NotFoundError: Model not found"))
        client.client.chat.completions.create = mock_create

        with pytest.raises(ModelNotFoundError):
            await client.create_completion(
                messages=[{"role": "user", "content": "test"}]
            )

    @pytest.mark.asyncio
    async def test_network_error_detected(self):
        """Test that network errors are detected for retry."""
        client = OpenAIClient(api_key="sk-test", model="gpt-4")

        mock_create = AsyncMock(side_effect=Exception("NetworkError: Connection refused"))
        client.client.chat.completions.create = mock_create

        # Should raise NetworkError after retries exhausted
        with pytest.raises(NetworkError):
            await client.create_completion(
                messages=[{"role": "user", "content": "test"}],
                max_retries=0  # No retries
            )


class TestContextLengthErrors:
    """Test context length handling."""

    @pytest.mark.asyncio
    async def test_context_too_large(self):
        """Test that large context raises error before API call."""
        client = OpenAIClient(api_key="sk-test", model="gpt-4")

        # Create messages that exceed token limit
        large_message = "x " * 10000  # ~10000 tokens

        with pytest.raises(ContextLengthExceededError):
            await client.create_completion(
                messages=[{"role": "user", "content": large_message}]
            )


class TestDockerCrashDetection:
    """Test Docker daemon crash detection."""

    @pytest.mark.asyncio
    async def test_docker_connection_refused(self):
        """Test handling of Docker connection refused."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # Mock connection refused
            with patch('fusion.sandbox.docker.check_docker_available',
                       return_value=(False, "Error: Docker daemon not running")):
                stdout, stderr, code = await sandbox.run("echo test")

                assert code == -1
                assert "Docker" in stderr

    def test_docker_sdk_not_installed(self):
        """Test handling when Docker SDK not installed."""
        with patch('fusion.sandbox.docker.DOCKER_AVAILABLE', False):
            available, msg = check_docker_available()
            assert not available
            assert "not installed" in msg.lower() or "sdk" in msg.lower()

    @pytest.mark.asyncio
    async def test_docker_daemon_crash_mid_execution(self):
        """Test detection of Docker daemon crash during execution."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # First check says Docker is available
            with patch('fusion.sandbox.docker.check_docker_available', return_value=(True, "")):
                # But container run fails with connection error
                with patch.object(sandbox, '_run_container_sync') as mock_run:
                    mock_run.side_effect = Exception("Connection reset by peer")

                    stdout, stderr, code = await sandbox.run("echo test")

                    assert code == -1


class TestSessionCorruptionRecovery:
    """Test session file corruption handling."""

    def test_corrupted_chat_file_recovery(self):
        """Test recovery from corrupted chat.md."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            # Create a corrupted file (invalid UTF-8)
            with open(storage.chat_file, 'wb') as f:
                f.write(b'\x80\x81\x82\x83\x84')  # Invalid UTF-8 bytes

            # Try to read - should recover gracefully
            turns = storage.get_recent_turns()
            assert turns == []  # Returns empty, not crash

            # Backup should be created
            backup_files = list(storage.session_dir.glob("chat.md.corrupted.*"))
            assert len(backup_files) == 1

    def test_missing_chat_file_handled(self):
        """Test handling of missing chat.md."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            # No chat file exists
            turns = storage.get_recent_turns()
            assert turns == []

    def test_summary_read_with_missing_file(self):
        """Test reading summary when file doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            summary = storage.read_summary()
            assert summary == ""


class TestPermissionErrors:
    """Test permission error handling."""

    @pytest.mark.asyncio
    async def test_write_to_readonly_directory(self):
        """Test writing to read-only directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a read-only subdirectory
            readonly_dir = Path(tmpdir) / "readonly"
            readonly_dir.mkdir()
            os.chmod(readonly_dir, 0o444)

            try:
                write_tool = WriteFileTool(workdir=tmpdir)
                result = await write_tool.execute(
                    path="readonly/file.txt",
                    content="test"
                )

                # Should return error, not raise
                assert "Error" in result or "Permission" in result or "denied" in result.lower()
            finally:
                # Restore permissions for cleanup
                os.chmod(readonly_dir, 0o755)

    @pytest.mark.asyncio
    async def test_write_to_readonly_file(self):
        """Test overwriting read-only file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a read-only file
            file_path = Path(tmpdir) / "readonly.txt"
            file_path.write_text("original")
            os.chmod(file_path, 0o444)

            try:
                write_tool = WriteFileTool(workdir=tmpdir)
                result = await write_tool.execute(
                    path="readonly.txt",
                    content="new content"
                )

                # Should return error with helpful message
                assert "Error" in result or "Permission" in result
            finally:
                # Restore permissions for cleanup
                os.chmod(file_path, 0o644)

    @pytest.mark.asyncio
    async def test_path_traversal_blocked(self):
        """Test that path traversal is blocked."""
        with tempfile.TemporaryDirectory() as tmpdir:
            write_tool = WriteFileTool(workdir=tmpdir)
            result = await write_tool.execute(
                path="../../../etc/passwd",
                content="hacked"
            )

            # Should return error about access denied
            assert "Error" in result
            assert "denied" in result.lower() or "access" in result.lower()


class TestLoggingSanitization:
    """Test that sensitive data is sanitized in logs."""

    def test_api_key_sanitized(self):
        """Test that API keys are masked in logs."""
        from fusion.logging_config import SanitizingFilter

        sanitizer = SanitizingFilter()

        # Create a mock record with API key
        import logging
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="API key is sk-abc123def456ghi789jkl012mno345",
            args=(),
            exc_info=None
        )

        sanitizer.filter(record)

        assert "sk-abc123def456ghi789jkl012mno345" not in record.msg
        assert "sk-***" in record.msg

    def test_bearer_token_sanitized(self):
        """Test that Bearer tokens are masked."""
        from fusion.logging_config import SanitizingFilter

        sanitizer = SanitizingFilter()

        import logging
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="test.py",
            lineno=1,
            msg="Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.secret",
            args=(),
            exc_info=None
        )

        sanitizer.filter(record)

        assert "eyJhbGciOiJIUzI1NiJ9" not in record.msg
        assert "***" in record.msg


class TestToolExecutionErrors:
    """Test tool execution error handling."""

    @pytest.mark.asyncio
    async def test_tool_timeout(self):
        """Test that tool execution respects timeout."""
        from fusion.agent import ToolExecutor
        from fusion.tools.base import Tool, ToolRegistry
        import asyncio

        class SlowTool(Tool):
            @property
            def name(self):
                return "slow_tool"

            @property
            def description(self):
                return "A slow tool"

            @property
            def parameters(self):
                return {"type": "object", "properties": {}}

            async def execute(self):
                await asyncio.sleep(10)  # Very slow
                return "done"

        registry = ToolRegistry()
        registry.register(SlowTool())

        executor = ToolExecutor(registry)

        tool_calls = [{
            "id": "call_1",
            "function": {
                "name": "slow_tool",
                "arguments": "{}"
            }
        }]

        results = await executor.execute_tool_calls(tool_calls, timeout_per_tool=1)

        assert len(results) == 1
        assert "timeout" in results[0]["content"].lower()

    @pytest.mark.asyncio
    async def test_tool_not_found(self):
        """Test handling of non-existent tool."""
        from fusion.agent import ToolExecutor
        from fusion.tools.base import ToolRegistry

        registry = ToolRegistry()
        executor = ToolExecutor(registry)

        tool_calls = [{
            "id": "call_1",
            "function": {
                "name": "nonexistent_tool",
                "arguments": "{}"
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)

        assert len(results) == 1
        assert "not found" in results[0]["content"].lower()

    @pytest.mark.asyncio
    async def test_invalid_json_arguments(self):
        """Test handling of invalid JSON in tool arguments."""
        from fusion.agent import ToolExecutor
        from fusion.tools.base import ToolRegistry
        from fusion.tools.read_file import ReadFileTool

        with tempfile.TemporaryDirectory() as tmpdir:
            # Use from_tools to avoid singleton issues
            registry = ToolRegistry.from_tools([ReadFileTool(workdir=tmpdir)])

            executor = ToolExecutor(registry)

            tool_calls = [{
                "id": "call_1",
                "function": {
                    "name": "read_file",
                    "arguments": "{invalid json}"
                }
            }]

            results = await executor.execute_tool_calls(tool_calls)

            assert len(results) == 1
            assert "Invalid JSON" in results[0]["content"] or "invalid" in results[0]["content"].lower()
