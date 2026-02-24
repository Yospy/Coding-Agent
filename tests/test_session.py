"""
Unit tests for session management (Sprint 5)

Test coverage:
1. Session directory creation
2. Session listing
3. Chat history writing
4. Summary generation (requires API key - skip if unavailable)
5. Summary file read/write
6. Turn parsing from chat.md
7. Session resume with context loading
8. Concurrent session access
9. Edge cases
"""

import os
import pytest
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fusion.session import SessionStorage, SummaryGenerator
from fusion.agent import OpenAIClient


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def temp_workdir():
    """Create temporary working directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def session_storage(temp_workdir):
    """Create SessionStorage instance with temp directory."""
    return SessionStorage(workdir=temp_workdir, session_id="test-session-123")


@pytest.fixture
def mock_openai_client():
    """Create mock OpenAI client for testing."""
    client = MagicMock(spec=OpenAIClient)

    # Mock the create_completion method
    async def mock_completion(*args, **kwargs):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Test summary: User is testing the system."
        return mock_response

    client.create_completion = AsyncMock(side_effect=mock_completion)
    return client


# ============================================================================
# Test SessionStorage - Basic Operations
# ============================================================================

class TestSessionStorageBasics:
    """Test basic SessionStorage functionality."""

    def test_init_creates_paths(self, temp_workdir):
        """Test that initialization sets up correct paths."""
        storage = SessionStorage(workdir=temp_workdir, session_id="abc123")

        assert storage.workdir == Path(temp_workdir).resolve()
        assert storage.session_id == "abc123"
        assert storage.session_dir == Path(temp_workdir).resolve() / ".fusion" / "sessions" / "abc123"
        assert storage.chat_file == storage.session_dir / "chat.md"
        assert storage.summary_file == storage.session_dir / "summary.md"

    def test_auto_generate_session_id(self, temp_workdir):
        """Test that session ID is auto-generated if not provided."""
        storage = SessionStorage(workdir=temp_workdir)

        assert storage.session_id is not None
        assert len(storage.session_id) > 0
        # Should be a valid UUID format
        assert isinstance(storage.session_id, str)

    def test_ensure_directories_creates_structure(self, session_storage):
        """Test that ensure_directories creates the .fusion structure."""
        # Initially should not exist
        assert not session_storage.session_dir.exists()

        # Create directories
        session_storage.ensure_directories()

        # Should now exist
        assert session_storage.session_dir.exists()
        assert session_storage.session_dir.is_dir()

    def test_exists_returns_false_for_new_session(self, session_storage):
        """Test that exists() returns False for non-existent session."""
        assert not session_storage.exists()

    def test_exists_returns_true_after_creation(self, session_storage):
        """Test that exists() returns True after directory creation."""
        session_storage.ensure_directories()
        assert session_storage.exists()

    def test_list_sessions_empty_directory(self, temp_workdir):
        """Test listing sessions in empty directory."""
        sessions = SessionStorage.list_sessions(temp_workdir)
        assert sessions == []

    def test_list_sessions_with_multiple_sessions(self, temp_workdir):
        """Test listing multiple sessions."""
        # Create multiple sessions
        s1 = SessionStorage(temp_workdir, "session-1")
        s2 = SessionStorage(temp_workdir, "session-2")
        s3 = SessionStorage(temp_workdir, "session-3")

        s1.ensure_directories()
        s2.ensure_directories()
        s3.ensure_directories()

        # List sessions
        sessions = SessionStorage.list_sessions(temp_workdir)

        assert len(sessions) == 3
        assert "session-1" in sessions
        assert "session-2" in sessions
        assert "session-3" in sessions


# ============================================================================
# Test Chat History Writing
# ============================================================================

class TestChatHistory:
    """Test chat history writing functionality."""

    def test_append_turn_creates_file(self, session_storage):
        """Test that append_turn creates chat.md if it doesn't exist."""
        assert not session_storage.chat_file.exists()

        session_storage.append_turn(
            turn_number=1,
            user_input="Hello!",
            assistant_response="Hi there!",
            tool_calls=None
        )

        assert session_storage.chat_file.exists()

    def test_append_turn_includes_header(self, session_storage):
        """Test that first turn includes session header."""
        session_storage.append_turn(
            turn_number=1,
            user_input="Test",
            assistant_response="Response",
            tool_calls=None
        )

        content = session_storage.chat_file.read_text()
        assert "# Chat History" in content
        assert session_storage.session_id in content
        assert "Created:" in content

    def test_append_turn_format(self, session_storage):
        """Test that turn is formatted correctly."""
        session_storage.append_turn(
            turn_number=1,
            user_input="What is 2+2?",
            assistant_response="The answer is 4.",
            tool_calls=None
        )

        content = session_storage.chat_file.read_text()

        # Check format
        assert "## Turn 1 —" in content
        assert "**User:**" in content
        assert "What is 2+2?" in content
        assert "**Assistant:**" in content
        assert "The answer is 4." in content

    def test_append_turn_with_tools(self, session_storage):
        """Test turn with tool calls."""
        tool_calls = [
            {
                "function": {
                    "name": "read_file",
                    "arguments": '{"path": "test.py"}'
                },
                "result": "File contents here"
            }
        ]

        session_storage.append_turn(
            turn_number=1,
            user_input="Read the file",
            assistant_response="Here's the content",
            tool_calls=tool_calls
        )

        content = session_storage.chat_file.read_text()

        assert "**Tools:**" in content
        assert "read_file" in content

    def test_append_multiple_turns(self, session_storage):
        """Test appending multiple turns."""
        session_storage.append_turn(1, "First", "Response 1", None)
        session_storage.append_turn(2, "Second", "Response 2", None)
        session_storage.append_turn(3, "Third", "Response 3", None)

        content = session_storage.chat_file.read_text()

        assert "## Turn 1 —" in content
        assert "## Turn 2 —" in content
        assert "## Turn 3 —" in content
        assert "First" in content
        assert "Second" in content
        assert "Third" in content


# ============================================================================
# Test Summary Management
# ============================================================================

class TestSummaryManagement:
    """Test summary file read/write functionality."""

    def test_read_summary_nonexistent_file(self, session_storage):
        """Test reading summary when file doesn't exist."""
        summary = session_storage.read_summary()
        assert summary == ""

    def test_write_summary_creates_file(self, session_storage):
        """Test that write_summary creates the file."""
        assert not session_storage.summary_file.exists()

        session_storage.write_summary("Test summary content")

        assert session_storage.summary_file.exists()

    def test_write_summary_includes_header(self, session_storage):
        """Test that summary includes header with timestamp."""
        session_storage.write_summary("Summary content here")

        content = session_storage.summary_file.read_text()

        assert "# Session Summary" in content
        assert "Last updated:" in content
        assert "Summary content here" in content

    def test_read_summary_after_write(self, session_storage):
        """Test reading summary after writing."""
        original = "This is my summary with important info."
        session_storage.write_summary(original)

        read_back = session_storage.read_summary()

        assert original in read_back
        assert "# Session Summary" in read_back

    def test_write_summary_overwrites(self, session_storage):
        """Test that writing summary overwrites previous content."""
        session_storage.write_summary("First summary")
        session_storage.write_summary("Second summary")

        content = session_storage.read_summary()

        assert "Second summary" in content
        assert "First summary" not in content


# ============================================================================
# Test Summary Generation
# ============================================================================

class TestSummaryGeneration:
    """Test SummaryGenerator with mocked OpenAI client."""

    @pytest.mark.asyncio
    async def test_generate_summary_with_mock(self, mock_openai_client):
        """Test summary generation with mocked API."""
        generator = SummaryGenerator(mock_openai_client)

        summary = await generator.generate_summary(
            existing_summary="",
            user_input="Write a hello world program",
            assistant_response="Here's the code...",
            tool_calls=None
        )

        assert summary is not None
        assert len(summary) > 0
        # Should contain our mock response
        assert "Test summary" in summary

    @pytest.mark.asyncio
    async def test_generate_summary_updates_existing(self, mock_openai_client):
        """Test that generator receives existing summary."""
        generator = SummaryGenerator(mock_openai_client)

        existing = "Previous work: Created main.py"

        summary = await generator.generate_summary(
            existing_summary=existing,
            user_input="Fix the bug",
            assistant_response="Fixed!",
            tool_calls=None
        )

        # Mock was called
        assert mock_openai_client.create_completion.called

    @pytest.mark.asyncio
    async def test_generate_summary_with_tools(self, mock_openai_client):
        """Test summary generation with tool calls."""
        generator = SummaryGenerator(mock_openai_client)

        tool_calls = [
            {
                "function": {"name": "write_file"},
                "result": "Success"
            }
        ]

        summary = await generator.generate_summary(
            existing_summary="",
            user_input="Create a file",
            assistant_response="File created",
            tool_calls=tool_calls
        )

        assert summary is not None

    @pytest.mark.asyncio
    async def test_generate_summary_error_handling(self):
        """Test that errors return existing summary."""
        # Create client that raises an error
        bad_client = MagicMock(spec=OpenAIClient)
        bad_client.create_completion = AsyncMock(side_effect=Exception("API Error"))

        generator = SummaryGenerator(bad_client)

        existing = "Existing summary"
        summary = await generator.generate_summary(
            existing_summary=existing,
            user_input="Test",
            assistant_response="Test",
            tool_calls=None
        )

        # Should return existing summary on error
        assert summary == existing


# ============================================================================
# Test Turn Parsing
# ============================================================================

class TestTurnParsing:
    """Test parsing turns from chat.md."""

    def test_get_recent_turns_empty_file(self, session_storage):
        """Test parsing when chat.md doesn't exist."""
        turns = session_storage.get_recent_turns(n=5)
        assert turns == []

    def test_get_recent_turns_single_turn(self, session_storage):
        """Test parsing a single turn."""
        session_storage.append_turn(
            turn_number=1,
            user_input="Hello",
            assistant_response="Hi!",
            tool_calls=None
        )

        turns = session_storage.get_recent_turns(n=5)

        assert len(turns) == 2  # User + Assistant
        assert turns[0]["role"] == "user"
        assert "Hello" in turns[0]["content"]
        assert turns[1]["role"] == "assistant"
        assert "Hi!" in turns[1]["content"]

    def test_get_recent_turns_multiple_turns(self, session_storage):
        """Test parsing multiple turns."""
        for i in range(1, 4):
            session_storage.append_turn(
                turn_number=i,
                user_input=f"Message {i}",
                assistant_response=f"Response {i}",
                tool_calls=None
            )

        turns = session_storage.get_recent_turns(n=10)

        # 3 turns = 6 messages
        assert len(turns) == 6

    def test_get_recent_turns_limit(self, session_storage):
        """Test that get_recent_turns respects limit."""
        # Create 5 turns
        for i in range(1, 6):
            session_storage.append_turn(
                turn_number=i,
                user_input=f"Message {i}",
                assistant_response=f"Response {i}",
                tool_calls=None
            )

        # Get last 2 turns
        turns = session_storage.get_recent_turns(n=2)

        # 2 turns = 4 messages
        assert len(turns) == 4

        # Should be the last 2 turns (4 and 5)
        assert "Message 4" in turns[0]["content"]
        assert "Message 5" in turns[2]["content"]


# ============================================================================
# Test Concurrent Sessions
# ============================================================================

class TestConcurrentSessions:
    """Test multiple sessions in same workdir."""

    def test_multiple_sessions_isolation(self, temp_workdir):
        """Test that different sessions are isolated."""
        s1 = SessionStorage(temp_workdir, "session-A")
        s2 = SessionStorage(temp_workdir, "session-B")

        # Write to both
        s1.append_turn(1, "User A message", "Response A", None)
        s2.append_turn(1, "User B message", "Response B", None)

        # Read back
        content_a = s1.chat_file.read_text()
        content_b = s2.chat_file.read_text()

        # Each should contain only its own data
        assert "User A message" in content_a
        assert "User B message" not in content_a

        assert "User B message" in content_b
        assert "User A message" not in content_b

    def test_session_listing_shows_all(self, temp_workdir):
        """Test that listing shows all sessions."""
        sessions = [
            SessionStorage(temp_workdir, f"session-{i}")
            for i in range(5)
        ]

        for s in sessions:
            s.ensure_directories()

        all_sessions = SessionStorage.list_sessions(temp_workdir)

        assert len(all_sessions) == 5


# ============================================================================
# Test Edge Cases
# ============================================================================

class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_session_with_special_characters_in_id(self, temp_workdir):
        """Test session ID with special characters."""
        # Valid session IDs should work
        storage = SessionStorage(temp_workdir, "session-2024-01-01_test")
        storage.ensure_directories()
        assert storage.exists()

    def test_read_summary_corrupted_file(self, session_storage):
        """Test reading summary when file is corrupted."""
        session_storage.ensure_directories()

        # Create corrupted file (binary data)
        session_storage.summary_file.write_bytes(b'\x00\x01\x02\x03')

        # Should handle gracefully
        summary = session_storage.read_summary()
        # May return empty or error, but shouldn't crash
        assert isinstance(summary, str)

    def test_append_turn_with_very_long_content(self, session_storage):
        """Test appending turn with very long content."""
        long_input = "x" * 10000
        long_response = "y" * 10000

        session_storage.append_turn(
            turn_number=1,
            user_input=long_input,
            assistant_response=long_response,
            tool_calls=None
        )

        # Should succeed
        assert session_storage.chat_file.exists()
        content = session_storage.chat_file.read_text()
        assert long_input in content

    def test_get_recent_turns_malformed_markdown(self, session_storage):
        """Test parsing malformed chat.md."""
        session_storage.ensure_directories()

        # Write malformed content
        session_storage.chat_file.write_text("""
# Chat History

This is not a proper turn format.
Random text here.

**User:** Missing turn header

**Assistant:** Also missing header
""")

        # Should handle gracefully without crashing
        turns = session_storage.get_recent_turns(n=5)

        # May return empty list or partial results, but shouldn't crash
        assert isinstance(turns, list)

    def test_session_storage_with_nonexistent_workdir(self):
        """Test creating session storage with non-existent workdir."""
        # Should not crash on init
        storage = SessionStorage(workdir="/nonexistent/path/to/dir", session_id="test")

        assert storage.workdir == Path("/nonexistent/path/to/dir").resolve()

        # But ensure_directories should create it or fail gracefully
        # (depending on permissions)

    def test_write_summary_with_unicode_content(self, session_storage):
        """Test writing summary with unicode characters."""
        unicode_summary = "测试 🚀 Тест العربية"

        session_storage.write_summary(unicode_summary)

        read_back = session_storage.read_summary()

        assert unicode_summary in read_back


# ============================================================================
# Integration Tests (require environment setup)
# ============================================================================

@pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="Requires OPENAI_API_KEY environment variable"
)
class TestRealAPIIntegration:
    """Integration tests with real OpenAI API (optional)."""

    @pytest.mark.asyncio
    async def test_real_summary_generation(self):
        """Test summary generation with real API."""
        from fusion.agent import OpenAIClient

        api_key = os.getenv("OPENAI_API_KEY")
        client = OpenAIClient(api_key=api_key, model="gpt-4o-mini")
        generator = SummaryGenerator(client)

        summary = await generator.generate_summary(
            existing_summary="",
            user_input="Create a Python function to calculate factorial",
            assistant_response="Here's the function: def factorial(n)...",
            tool_calls=[
                {
                    "function": {"name": "write_file"},
                    "result": "File created successfully"
                }
            ]
        )

        # Real API should return a meaningful summary
        assert summary is not None
        assert len(summary) > 0
        assert len(summary) < 2000  # Should be reasonably sized
