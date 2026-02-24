"""Tests for ShellTool functionality.

This module tests the ShellTool class, ensuring proper integration with
DockerSandbox and correct output formatting.
"""

import tempfile
from pathlib import Path
from unittest.mock import patch, AsyncMock

import pytest

from fusion.sandbox.docker import DockerSandbox, check_docker_available, DOCKER_AVAILABLE
from fusion.tools.shell import ShellTool
from fusion.tools.base import ToolRegistry


# Skip all tests if Docker is not available
pytestmark = pytest.mark.skipif(
    not DOCKER_AVAILABLE or not check_docker_available()[0],
    reason="Docker not available or not running"
)


class TestBasicFunctionality:
    """Test basic ShellTool functionality."""

    @pytest.mark.asyncio
    async def test_simple_command_execution(self):
        """Test executing a simple command through ShellTool."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="echo 'hello world'")

            assert "hello world" in result
            assert "exit code: 0" in result.lower()
            assert "stdout:" in result.lower()

    @pytest.mark.asyncio
    async def test_command_with_error(self):
        """Test command that returns non-zero exit code."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="exit 1")

            assert "exit code: 1" in result.lower()

    @pytest.mark.asyncio
    async def test_output_formatting(self):
        """Test that output is properly formatted."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            # Command with both stdout and stderr
            result = await tool.execute(
                command="echo 'to stdout' && echo 'to stderr' >&2"
            )

            assert "[Exit code:" in result
            assert "Stdout:" in result
            assert "to stdout" in result
            assert "Stderr:" in result
            assert "to stderr" in result

    @pytest.mark.asyncio
    async def test_command_with_no_output(self):
        """Test command that produces no output."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="true")

            assert "[Exit code: 0]" in result
            assert "(No output)" in result


class TestToolProperties:
    """Test Tool interface implementation."""

    def test_tool_name(self):
        """Test that tool name is correct."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            assert tool.name == "shell"

    def test_tool_description(self):
        """Test that tool description is informative."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            description = tool.description
            assert "shell" in description.lower()
            assert "sandbox" in description.lower() or "docker" in description.lower()
            assert len(description) > 20

    def test_tool_parameters(self):
        """Test that parameters are properly defined."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            params = tool.parameters
            assert params["type"] == "object"
            assert "command" in params["properties"]
            assert "timeout" in params["properties"]
            assert "command" in params["required"]
            assert params["properties"]["command"]["type"] == "string"
            assert params["properties"]["timeout"]["type"] == "integer"

    def test_openai_schema_generation(self):
        """Test conversion to OpenAI function calling format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            schema = tool.to_openai_schema()

            assert schema["type"] == "function"
            assert schema["function"]["name"] == "shell"
            assert "description" in schema["function"]
            assert "parameters" in schema["function"]


class TestTimeout:
    """Test timeout handling."""

    @pytest.mark.asyncio
    async def test_custom_timeout(self):
        """Test that custom timeout is respected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="sleep 5", timeout=2)

            assert "timeout" in result.lower()
            assert "exit code: -1" in result.lower()

    @pytest.mark.asyncio
    async def test_timeout_validation(self):
        """Test that invalid timeouts are rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            # Test timeout too small
            result = await tool.execute(command="echo 'test'", timeout=0)
            assert "error" in result.lower()
            assert "timeout" in result.lower()

            # Test timeout too large
            result = await tool.execute(command="echo 'test'", timeout=999)
            assert "error" in result.lower()
            assert "timeout" in result.lower()


class TestOutputTruncation:
    """Test output truncation for long outputs."""

    @pytest.mark.asyncio
    async def test_long_output_truncation(self):
        """Test that very long output is truncated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            # Generate long output (5000+ characters)
            result = await tool.execute(
                command="for i in $(seq 1 200); do echo 'This is line number '$i' with some extra text to make it longer'; done"
            )

            # Output should be truncated
            assert "truncated" in result.lower()

    @pytest.mark.asyncio
    async def test_short_output_not_truncated(self):
        """Test that short output is not truncated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="echo 'short output'")

            assert "truncated" not in result.lower()
            assert "short output" in result


class TestErrorHandling:
    """Test error handling scenarios."""

    @pytest.mark.asyncio
    async def test_docker_unavailable(self):
        """Test behavior when Docker is unavailable."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            # Mock check_docker_available to return False
            with patch('fusion.tools.shell.check_docker_available') as mock_check:
                mock_check.return_value = (False, "Error: Docker not running")

                result = await tool.execute(command="echo 'test'")

                assert "error" in result.lower()
                assert "docker" in result.lower()

    @pytest.mark.asyncio
    async def test_sandbox_error_propagation(self):
        """Test that sandbox errors are properly propagated."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir, image="nonexistent:image")
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="echo 'test'")

            assert "exit code: -1" in result.lower()
            assert "error" in result.lower()


class TestRegistryIntegration:
    """Test integration with ToolRegistry."""

    @pytest.mark.asyncio
    async def test_register_and_retrieve(self):
        """Test registering ShellTool in registry."""
        registry = ToolRegistry()
        registry.clear()  # Clear any existing tools

        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            registry.register(tool)

            # Retrieve by name
            retrieved_tool = registry.get("shell")
            assert retrieved_tool is tool
            assert retrieved_tool.name == "shell"

    @pytest.mark.asyncio
    async def test_openai_schemas_include_shell(self):
        """Test that ShellTool appears in OpenAI schemas."""
        registry = ToolRegistry()
        registry.clear()

        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            registry.register(tool)
            schemas = registry.to_openai_schemas()

            # Find shell tool in schemas
            shell_schema = next(
                (s for s in schemas if s["function"]["name"] == "shell"),
                None
            )

            assert shell_schema is not None
            assert shell_schema["type"] == "function"
            assert shell_schema["function"]["name"] == "shell"


class TestWorkspaceAccess:
    """Test workspace file access through ShellTool."""

    @pytest.mark.asyncio
    async def test_access_workspace_files(self):
        """Test that shell commands can access workspace files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a test file
            test_file = Path(tmpdir) / "test.txt"
            test_file.write_text("workspace content")

            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="cat /workspace/test.txt")

            assert "workspace content" in result
            assert "exit code: 0" in result.lower()

    @pytest.mark.asyncio
    async def test_create_files_in_workspace(self):
        """Test creating files in workspace from shell."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(
                command="echo 'created content' > /workspace/new.txt"
            )

            assert "exit code: 0" in result.lower()

            # Verify file was created
            new_file = Path(tmpdir) / "new.txt"
            assert new_file.exists()
            assert "created content" in new_file.read_text()
