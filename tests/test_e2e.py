"""
End-to-End Integration Tests for Fusion CLI

Tests complete workflows including:
- New session creation
- Session resume
- File tool operations
- CLI argument parsing
- Error handling scenarios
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
    parse_arguments,
    validate_environment,
    generate_session_id,
    MessageHistory,
    Agent,
    ToolExecutor,
)
from fusion.session import SessionStorage
from fusion.tools.base import ToolRegistry
from fusion.tools.read_file import ReadFileTool
from fusion.tools.write_file import WriteFileTool
from fusion.tools.glob import GlobTool


class TestCLIArguments:
    """Test CLI argument parsing."""

    def test_default_arguments(self):
        """Test default argument values."""
        with patch('sys.argv', ['fusion']):
            args = parse_arguments()
            assert args.workdir == os.getcwd()
            assert args.session is None
            assert args.model is None
            assert args.timeout == 30
            assert args.debug is False
            assert args.log_file is None

    def test_workdir_argument(self):
        """Test --workdir argument."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('sys.argv', ['fusion', '--workdir', tmpdir]):
                args = parse_arguments()
                assert args.workdir == tmpdir

    def test_session_argument(self):
        """Test --session argument."""
        with patch('sys.argv', ['fusion', '--session', 'abc12345']):
            args = parse_arguments()
            assert args.session == 'abc12345'

    def test_model_argument(self):
        """Test --model argument."""
        with patch('sys.argv', ['fusion', '--model', 'gpt-4']):
            args = parse_arguments()
            assert args.model == 'gpt-4'

    def test_timeout_argument(self):
        """Test --timeout argument."""
        with patch('sys.argv', ['fusion', '--timeout', '60']):
            args = parse_arguments()
            assert args.timeout == 60

    def test_debug_argument(self):
        """Test --debug flag."""
        with patch('sys.argv', ['fusion', '--debug']):
            args = parse_arguments()
            assert args.debug is True

    def test_log_file_argument(self):
        """Test --log-file argument."""
        with patch('sys.argv', ['fusion', '--log-file', '/tmp/fusion.log']):
            args = parse_arguments()
            assert args.log_file == '/tmp/fusion.log'

    def test_combined_arguments(self):
        """Test multiple arguments together."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('sys.argv', [
                'fusion',
                '--workdir', tmpdir,
                '--model', 'gpt-4-turbo',
                '--timeout', '120',
                '--debug'
            ]):
                args = parse_arguments()
                assert args.workdir == tmpdir
                assert args.model == 'gpt-4-turbo'
                assert args.timeout == 120
                assert args.debug is True

    def test_short_flags(self):
        """Test short flag versions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('sys.argv', [
                'fusion', '-w', tmpdir, '-m', 'gpt-4', '-t', '45', '-d'
            ]):
                args = parse_arguments()
                assert args.workdir == tmpdir
                assert args.model == 'gpt-4'
                assert args.timeout == 45
                assert args.debug is True


class TestNewSessionFlow:
    """Test new session creation flow."""

    def test_session_id_generation(self):
        """Test that session IDs are generated correctly."""
        session_id = generate_session_id()
        assert len(session_id) == 8
        assert session_id.isalnum()

    def test_session_id_uniqueness(self):
        """Test that session IDs are unique."""
        ids = [generate_session_id() for _ in range(100)]
        assert len(set(ids)) == 100  # All unique

    def test_session_storage_creation(self):
        """Test SessionStorage creates correct directory structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            assert storage.session_dir.exists()
            assert storage.session_dir.is_dir()
            assert ".fusion" in str(storage.session_dir)
            assert "sessions" in str(storage.session_dir)

    def test_session_files_created_on_append(self):
        """Test that chat.md is created on first append."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            # Initially no chat file
            assert not storage.chat_file.exists()

            # Append a turn
            storage.append_turn(
                turn_number=1,
                user_input="Hello",
                assistant_response="Hi there!"
            )

            # Now chat file exists
            assert storage.chat_file.exists()
            content = storage.chat_file.read_text()
            assert "Hello" in content
            assert "Hi there!" in content


class TestSessionResumeFlow:
    """Test session resume functionality."""

    def test_session_exists_check(self):
        """Test session existence checking."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir, session_id="test-session")

            # Initially doesn't exist
            assert not storage.exists()

            # Create directories
            storage.ensure_directories()
            assert storage.exists()

    def test_list_sessions(self):
        """Test listing available sessions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a few sessions
            for i in range(3):
                storage = SessionStorage(workdir=tmpdir, session_id=f"session-{i}")
                storage.ensure_directories()

            # List sessions
            sessions = SessionStorage.list_sessions(tmpdir)
            assert len(sessions) == 3
            assert "session-0" in sessions
            assert "session-1" in sessions
            assert "session-2" in sessions

    def test_get_recent_turns(self):
        """Test parsing recent turns from chat.md."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            storage.ensure_directories()

            # Add some turns
            for i in range(5):
                storage.append_turn(
                    turn_number=i + 1,
                    user_input=f"Question {i}",
                    assistant_response=f"Answer {i}"
                )

            # Get recent turns
            turns = storage.get_recent_turns(n=3)

            # Should have user + assistant pairs (6 messages for 3 turns)
            assert len(turns) >= 4  # At least 2 turns worth


class TestFileToolsFlow:
    """Test file tool operations in workflow."""

    @pytest.mark.asyncio
    async def test_write_then_read_file(self):
        """Test writing and reading back a file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            write_tool = WriteFileTool(workdir=tmpdir)
            read_tool = ReadFileTool(workdir=tmpdir)

            # Write a file
            content = "Hello, World!\nThis is a test."
            result = await write_tool.execute(path="test.txt", content=content)
            assert "Successfully" in result

            # Read it back
            result = await read_tool.execute(path="test.txt")
            assert "Hello, World!" in result
            assert "This is a test." in result

    @pytest.mark.asyncio
    async def test_write_creates_directories(self):
        """Test that write_file creates parent directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            write_tool = WriteFileTool(workdir=tmpdir)

            result = await write_tool.execute(
                path="nested/deep/path/file.txt",
                content="Content"
            )
            assert "Successfully" in result

            # Verify file exists
            file_path = Path(tmpdir) / "nested" / "deep" / "path" / "file.txt"
            assert file_path.exists()

    @pytest.mark.asyncio
    async def test_glob_finds_files(self):
        """Test glob tool finds files correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create some files
            (Path(tmpdir) / "file1.py").write_text("print(1)")
            (Path(tmpdir) / "file2.py").write_text("print(2)")
            (Path(tmpdir) / "file3.txt").write_text("text")

            glob_tool = GlobTool(workdir=tmpdir)
            result = await glob_tool.execute(pattern="*.py")

            assert "file1.py" in result
            assert "file2.py" in result
            assert "file3.txt" not in result


class TestDockerUnavailable:
    """Test graceful handling when Docker is not available."""

    def test_check_docker_available_handles_missing(self):
        """Test that Docker check returns helpful message when unavailable."""
        from fusion.sandbox.docker import check_docker_available

        # Mock Docker being unavailable
        with patch('fusion.sandbox.docker.DOCKER_AVAILABLE', False):
            available, msg = check_docker_available()
            assert not available
            assert "not installed" in msg.lower() or "sdk" in msg.lower()

    @pytest.mark.asyncio
    async def test_sandbox_run_without_docker(self):
        """Test that sandbox run returns error without Docker."""
        from fusion.sandbox.docker import DockerSandbox

        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir)

            # Mock Docker being unavailable
            with patch('fusion.sandbox.docker.check_docker_available', return_value=(False, "Docker not running")):
                stdout, stderr, code = await sandbox.run("echo test")

                assert code == -1
                assert "Docker" in stderr or "not running" in stderr


class TestEnvironmentValidation:
    """Test environment validation."""

    def test_validate_missing_api_key(self):
        """Test validation fails without API key."""
        from rich.console import Console

        with tempfile.TemporaryDirectory() as tmpdir:
            console = Console(force_terminal=True, no_color=True)

            with patch.dict(os.environ, {'OPENAI_API_KEY': ''}, clear=False):
                # Remove key if set
                if 'OPENAI_API_KEY' in os.environ:
                    del os.environ['OPENAI_API_KEY']

                valid, docker_available = validate_environment(tmpdir, console)
                assert not valid

    def test_validate_with_api_key(self):
        """Test validation passes with API key."""
        from rich.console import Console

        with tempfile.TemporaryDirectory() as tmpdir:
            console = Console(force_terminal=True, no_color=True)

            with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test123'}, clear=False):
                valid, docker_available = validate_environment(tmpdir, console)
                assert valid  # Should pass with API key set


class TestMessageHistory:
    """Test message history management."""

    def test_system_prompt_preserved(self):
        """Test that system prompt is always first."""
        history = MessageHistory(max_turns=5)
        history.set_system_prompt("You are a helpful assistant.")
        history.add_user_message("Hello")
        history.add_assistant_message("Hi!")

        messages = history.get_messages()
        assert messages[0]["role"] == "system"
        assert "helpful assistant" in messages[0]["content"]

    def test_rolling_window(self):
        """Test that rolling window evicts old turns."""
        history = MessageHistory(max_turns=3)
        history.set_system_prompt("System")

        # Add more turns than max
        for i in range(5):
            history.add_user_message(f"Message {i}")
            history.add_assistant_message(f"Response {i}")

        messages = history.get_messages()

        # Should have system + last 3 turns (6 messages)
        # System prompt + 3 turns * 2 messages = 7
        assert len(messages) <= 7

    def test_clear_keeps_system_prompt(self):
        """Test that clear() preserves system prompt."""
        history = MessageHistory()
        history.set_system_prompt("System")
        history.add_user_message("Hello")
        history.clear()

        messages = history.get_messages()
        assert len(messages) == 1
        assert messages[0]["role"] == "system"


class TestToolRegistry:
    """Test tool registry functionality."""

    def test_from_tools_factory(self):
        """Test creating registry from tool list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tools = [
                ReadFileTool(workdir=tmpdir),
                WriteFileTool(workdir=tmpdir),
                GlobTool(workdir=tmpdir),
            ]

            # from_tools creates a fresh registry with just these tools
            registry = ToolRegistry.from_tools(tools)
            tool_names = registry.list_tools()

            assert "read_file" in tool_names
            assert "write_file" in tool_names
            assert "glob" in tool_names

    def test_get_tool_from_registry(self):
        """Test retrieving tools from registry."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tools = [ReadFileTool(workdir=tmpdir)]
            registry = ToolRegistry.from_tools(tools)

            retrieved = registry.get("read_file")
            assert retrieved.name == "read_file"

    def test_get_tool_schemas(self):
        """Test getting tool schemas for API."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tools = [ReadFileTool(workdir=tmpdir)]
            registry = ToolRegistry.from_tools(tools)

            schemas = registry.get_tool_schemas()
            # Find read_file schema
            read_file_schemas = [s for s in schemas if s["function"]["name"] == "read_file"]
            assert len(read_file_schemas) == 1
            assert read_file_schemas[0]["type"] == "function"


class TestAgentIntegration:
    """Test Agent class integration (mocked API)."""

    @pytest.mark.asyncio
    async def test_agent_initialization(self):
        """Test agent can be initialized."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tools = [ReadFileTool(workdir=tmpdir)]

            agent = Agent(
                workdir=tmpdir,
                model="gpt-4",
                api_key="sk-test",
                tools=tools,
                max_iterations=5
            )

            assert agent.workdir == tmpdir
            assert agent.max_iterations == 5

    @pytest.mark.asyncio
    async def test_agent_with_session_storage(self):
        """Test agent with session storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = SessionStorage(workdir=tmpdir)
            tools = [ReadFileTool(workdir=tmpdir)]

            agent = Agent(
                workdir=tmpdir,
                model="gpt-4",
                api_key="sk-test",
                tools=tools,
                session_storage=storage
            )

            assert agent.session_storage is not None
            assert agent.summary_generator is not None
