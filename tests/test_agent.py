"""
Comprehensive integration tests for Fusion agent loop.

Tests cover:
- Basic functionality (conversation, tool execution)
- Error handling (malformed JSON, missing arguments, timeouts)
- Robustness (token limits, rate limits, network errors)
- Edge cases (concurrent writes, circular dependencies, streaming)
"""

import pytest
import os
import json
import asyncio
from pathlib import Path
from unittest.mock import Mock, AsyncMock, patch, MagicMock

from fusion.agent import (
    MessageHistory,
    OpenAIClient,
    StreamHandler,
    ToolExecutor,
    Agent,
    ContextLengthExceededError,
    APIKeyInvalidError,
    RateLimitError,
    ModelNotFoundError,
    NetworkError,
    StreamTimeoutError,
)
from fusion.tools.base import Tool, ToolRegistry
from fusion.tools.read_file import ReadFileTool
from fusion.tools.write_file import WriteFileTool
from fusion.tools.glob import GlobTool


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def temp_workdir(tmp_path):
    """Create temporary working directory for tests"""
    workdir = tmp_path / "workspace"
    workdir.mkdir()
    return workdir


@pytest.fixture
def sample_tools(temp_workdir):
    """Create sample tools for testing"""
    return [
        ReadFileTool(workdir=str(temp_workdir)),
        WriteFileTool(workdir=str(temp_workdir)),
        GlobTool(workdir=str(temp_workdir)),
    ]


@pytest.fixture
def api_key():
    """Get API key from environment"""
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        pytest.skip("OPENAI_API_KEY not set")
    return key


# ============================================================================
# MessageHistory Tests
# ============================================================================

class TestMessageHistory:
    """Test message history management with rolling window"""

    def test_add_user_message(self):
        """Test adding user messages"""
        history = MessageHistory(max_turns=10)
        history.add_user_message("Hello")

        messages = history.get_messages()
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "Hello"

    def test_add_assistant_message(self):
        """Test adding assistant messages"""
        history = MessageHistory(max_turns=10)
        history.add_user_message("Hello")
        history.add_assistant_message("Hi there!")

        messages = history.get_messages()
        assert len(messages) == 2
        assert messages[1]["role"] == "assistant"
        assert messages[1]["content"] == "Hi there!"

    def test_system_prompt_preserved(self):
        """Test that system prompt survives rolling window"""
        history = MessageHistory(max_turns=2)
        history.set_system_prompt("You are Fusion")

        # Add 3 turns (exceeds max_turns=2)
        for i in range(3):
            history.add_user_message(f"Turn {i}")
            history.add_assistant_message(f"Response {i}")

        messages = history.get_messages()
        assert messages[0]["role"] == "system"
        assert messages[0]["content"] == "You are Fusion"

        # First turn should be evicted
        content_str = str(messages)
        assert "Turn 0" not in content_str
        assert "Turn 1" in content_str
        assert "Turn 2" in content_str

    def test_partial_turn_not_evicted(self):
        """Test that partial turns don't trigger eviction"""
        history = MessageHistory(max_turns=1)
        history.add_user_message("Turn 1")
        history.add_assistant_message("Response 1", tool_calls=[{
            "type": "function",
            "id": "call_1",
            "function": {"name": "test_tool", "arguments": "{}"}
        }])
        # Turn 1 not finalized (has tool calls)

        history.add_user_message("Turn 2")
        # Turn 1 finalized now, Turn 2 starts

        messages = history.get_messages()
        # Both turns present (Turn 2 is partial, doesn't trigger eviction yet)
        assert "Turn 1" in str(messages)
        assert "Turn 2" in str(messages)

    def test_rolling_window_enforcement(self):
        """Test rolling window removes oldest turns"""
        history = MessageHistory(max_turns=3)

        for i in range(5):
            history.add_user_message(f"Message {i}")
            history.add_assistant_message(f"Response {i}")

        messages = history.get_messages()

        # Only last 3 turns should remain
        content = str(messages)
        assert "Message 0" not in content
        assert "Message 1" not in content
        assert "Message 2" in content
        assert "Message 3" in content
        assert "Message 4" in content

    def test_clear_preserves_system_prompt(self):
        """Test that clear() keeps system prompt"""
        history = MessageHistory()
        history.set_system_prompt("You are helpful")
        history.add_user_message("Test")
        history.add_assistant_message("Response")

        history.clear()

        messages = history.get_messages()
        assert len(messages) == 1
        assert messages[0]["role"] == "system"


# ============================================================================
# OpenAIClient Tests
# ============================================================================

class TestOpenAIClient:
    """Test OpenAI API client with token counting and error handling"""

    def test_token_counting(self, api_key):
        """Test token counting functionality"""
        client = OpenAIClient(api_key=api_key, model="gpt-4")
        messages = [
            {"role": "user", "content": "Hello, how are you?"}
        ]

        token_count = client.count_tokens(messages)
        assert token_count > 0
        assert token_count < 50  # Should be ~10-15 tokens

    def test_token_counting_with_tools(self, api_key):
        """Test token counting includes tool definitions"""
        client = OpenAIClient(api_key=api_key, model="gpt-4")
        messages = [{"role": "user", "content": "Test"}]
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "test_tool",
                    "description": "A test tool",
                    "parameters": {"type": "object", "properties": {}}
                }
            }
        ]

        count_without_tools = client.count_tokens(messages)
        count_with_tools = client.count_tokens(messages, tools)

        assert count_with_tools > count_without_tools

    async def test_context_length_exceeded(self, api_key):
        """Test pre-flight context length validation"""
        client = OpenAIClient(api_key=api_key, model="gpt-4")

        # Create oversized context (exceed 8192 token limit for gpt-4)
        huge_message = "x" * 100000  # ~25k tokens
        messages = [{"role": "user", "content": huge_message}]

        with pytest.raises(ContextLengthExceededError) as exc:
            await client.create_completion(messages)

        assert "exceeds model limit" in str(exc.value)

    async def test_invalid_api_key(self):
        """Test handling of invalid API key"""
        client = OpenAIClient(api_key="sk-invalid", model="gpt-4")
        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(APIKeyInvalidError):
            await client.create_completion(messages)

    async def test_model_not_found(self, api_key):
        """Test handling of non-existent model"""
        client = OpenAIClient(api_key=api_key, model="gpt-nonexistent-model")
        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(ModelNotFoundError):
            await client.create_completion(messages)


# ============================================================================
# StreamHandler Tests
# ============================================================================

class TestStreamHandler:
    """Test streaming response processing"""

    async def test_process_stream_text_only(self):
        """Test processing stream with text content only"""
        # Create mock stream
        mock_chunk1 = Mock()
        mock_chunk1.choices = [Mock()]
        mock_chunk1.choices[0].delta = Mock(content="Hello ", tool_calls=None)
        mock_chunk1.choices[0].finish_reason = None

        mock_chunk2 = Mock()
        mock_chunk2.choices = [Mock()]
        mock_chunk2.choices[0].delta = Mock(content="world!", tool_calls=None)
        mock_chunk2.choices[0].finish_reason = "stop"

        async def mock_stream():
            yield mock_chunk1
            yield mock_chunk2

        handler = StreamHandler()
        text, tool_calls, finish_reason = await handler.process_stream(mock_stream())

        assert text == "Hello world!"
        assert tool_calls == []
        assert finish_reason == "stop"

    async def test_process_stream_with_callback(self):
        """Test streaming with output callback"""
        mock_chunk = Mock()
        mock_chunk.choices = [Mock()]
        mock_chunk.choices[0].delta = Mock(content="Test", tool_calls=None)
        mock_chunk.choices[0].finish_reason = "stop"

        async def mock_stream():
            yield mock_chunk

        callback = Mock()
        handler = StreamHandler()
        await handler.process_stream(mock_stream(), output_callback=callback)

        callback.assert_called_once_with("Test")

    async def test_stream_timeout(self):
        """Test stream processing timeout"""
        async def slow_stream():
            await asyncio.sleep(10)  # Longer than timeout
            yield Mock()

        handler = StreamHandler()
        with pytest.raises(StreamTimeoutError):
            await handler.process_stream(slow_stream(), timeout=1)


# ============================================================================
# ToolExecutor Tests
# ============================================================================

class TestToolExecutor:
    """Test tool execution with validation and error handling"""

    async def test_execute_valid_tool_call(self, sample_tools, temp_workdir):
        """Test executing valid tool call"""
        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        # Create test file first
        test_file = temp_workdir / "test.txt"
        test_file.write_text("Hello")

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "read_file",
                "arguments": json.dumps({"path": "test.txt"})
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)

        assert len(results) == 1
        assert results[0]["role"] == "tool"
        assert results[0]["tool_call_id"] == "call_1"
        assert "Hello" in results[0]["content"]

    async def test_malformed_json_arguments(self, sample_tools):
        """Test tool call with invalid JSON"""
        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "glob",
                "arguments": "{pattern: *.txt}"  # Missing quotes
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)
        assert "Invalid JSON" in results[0]["content"]

    async def test_missing_required_argument(self, sample_tools):
        """Test tool call missing required parameter"""
        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "glob",
                "arguments": "{}"  # Missing 'pattern'
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)
        assert "Invalid arguments" in results[0]["content"]
        assert "pattern" in results[0]["content"]  # Mentions missing field

    async def test_tool_not_found(self, sample_tools):
        """Test calling non-existent tool"""
        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "nonexistent_tool",
                "arguments": "{}"
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)
        assert "not found" in results[0]["content"]
        assert "Available tools" in results[0]["content"]

    async def test_tool_timeout(self, temp_workdir):
        """Test tool execution timeout"""
        # Create slow tool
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
                await asyncio.sleep(10)
                return "Done"

        registry = ToolRegistry.from_tools([SlowTool()])
        executor = ToolExecutor(registry)

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "slow_tool",
                "arguments": "{}"
            }
        }]

        results = await executor.execute_tool_calls(tool_calls, timeout_per_tool=1)
        assert "timeout" in results[0]["content"].lower()

    async def test_large_output_truncation(self, sample_tools, temp_workdir):
        """Test truncation of large tool output"""
        # Create large file
        large_content = "x" * 10000
        test_file = temp_workdir / "large.txt"
        test_file.write_text(large_content)

        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {
                "name": "read_file",
                "arguments": json.dumps({"path": "large.txt"})
            }
        }]

        results = await executor.execute_tool_calls(tool_calls)
        output = results[0]["content"]

        # Output should be truncated
        assert "truncated" in output
        assert len(output) < len(large_content)

    async def test_concurrent_tool_execution(self, sample_tools, temp_workdir):
        """Test parallel execution of multiple tool calls"""
        # Create test files
        (temp_workdir / "file1.txt").write_text("File 1")
        (temp_workdir / "file2.txt").write_text("File 2")

        registry = ToolRegistry.from_tools(sample_tools)
        executor = ToolExecutor(registry)

        tool_calls = [
            {
                "type": "function",
                "id": "call_1",
                "function": {
                    "name": "read_file",
                    "arguments": json.dumps({"path": "file1.txt"})
                }
            },
            {
                "type": "function",
                "id": "call_2",
                "function": {
                    "name": "read_file",
                    "arguments": json.dumps({"path": "file2.txt"})
                }
            },
        ]

        results = await executor.execute_tool_calls(tool_calls)

        assert len(results) == 2
        assert any("File 1" in r["content"] for r in results)
        assert any("File 2" in r["content"] for r in results)


# ============================================================================
# Agent Integration Tests
# ============================================================================

@pytest.mark.skipif(not os.getenv("OPENAI_API_KEY"), reason="OPENAI_API_KEY not set")
class TestAgentIntegration:
    """Integration tests for complete agent loop (requires API key)"""

    async def test_simple_conversation(self, api_key, sample_tools, temp_workdir):
        """Test agent responds without tool calls"""
        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4o-mini",  # Use cheaper model for tests
            api_key=api_key,
            tools=sample_tools
        )

        # Set system prompt
        agent.history.set_system_prompt("You are a helpful assistant. Keep responses very brief.")

        response = await agent.run_turn("Say hello in one word")

        assert response
        assert isinstance(response, str)
        assert len(response) > 0

    async def test_single_tool_call(self, api_key, sample_tools, temp_workdir):
        """Test agent executes one tool"""
        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4o-mini",
            api_key=api_key,
            tools=sample_tools
        )

        # Create test file
        (temp_workdir / "test.txt").write_text("Test content")

        agent.history.set_system_prompt("You are a file assistant. Use tools to read files.")

        response = await agent.run_turn("Read the contents of test.txt")

        assert response
        # Should have used read_file tool
        assert "Test content" in response or "test.txt" in response.lower()

    async def test_multi_tool_workflow(self, api_key, sample_tools, temp_workdir):
        """Test agent uses multiple tools in sequence"""
        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4o-mini",
            api_key=api_key,
            tools=sample_tools
        )

        agent.history.set_system_prompt("You are a file assistant. Use tools as needed.")

        response = await agent.run_turn("Create a file called hello.txt with the content 'Hello World', then read it back")

        assert response
        # Should have created and read the file
        messages = agent.history.get_messages()
        tool_results = [m for m in messages if m.get("role") == "tool"]
        assert len(tool_results) >= 2  # At least write and read

    async def test_max_iterations_behavior(self, api_key, temp_workdir):
        """Test agent stops at max iterations with clear message"""
        # Create a tool that always requests more tool calls (simulates infinite loop)
        class LoopTool(Tool):
            @property
            def name(self):
                return "loop_tool"

            @property
            def description(self):
                return "A tool that loops"

            @property
            def parameters(self):
                return {"type": "object", "properties": {}}

            async def execute(self):
                return "Keep going"

        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4o-mini",
            api_key=api_key,
            tools=[LoopTool()],
            max_iterations=3
        )

        agent.history.set_system_prompt("Always call loop_tool repeatedly.")

        response = await agent.run_turn("Start looping")

        assert "maximum iterations" in response.lower() or "iterations" in response.lower()


# ============================================================================
# Standalone Component Tests (No API Key Required)
# ============================================================================

class TestFileClocking:
    """Test file locking for concurrent writes"""

    async def test_concurrent_file_writes(self, sample_tools, temp_workdir):
        """Test file locking prevents corruption from concurrent writes"""
        write_tool = WriteFileTool(workdir=str(temp_workdir))

        # Write to same file concurrently
        async def write_content(content):
            return await write_tool.execute(path="test.txt", content=content)

        results = await asyncio.gather(
            write_content("Content A" * 1000),
            write_content("Content B" * 1000),
        )

        # Both writes should succeed
        assert all("Successfully written" in r for r in results)

        # File should contain one complete write (not corrupted)
        file_content = (temp_workdir / "test.txt").read_text()
        # File should be either all A's or all B's, not mixed
        assert ("Content A" * 1000 == file_content) or ("Content B" * 1000 == file_content)


class TestCircularDependencyDetection:
    """Test circular dependency detection (mocked, no API calls)"""

    async def test_circular_pattern_detection(self, temp_workdir):
        """Test agent detects circular tool patterns"""
        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4",
            api_key="fake-key",  # Won't be used
            tools=[],
            max_iterations=10
        )

        # Test pattern detection directly
        tool_calls = [{
            "type": "function",
            "id": "call_1",
            "function": {"name": "tool_a", "arguments": "{}"}
        }]
        signature = agent._get_tool_call_signature(tool_calls)

        # Simulate repeated calls
        for _ in range(6):
            agent._tool_call_history.append(signature)

        # Should detect circular pattern
        assert agent._is_circular_pattern(signature)

    async def test_no_false_positive_circular_detection(self, temp_workdir):
        """Test circular detection doesn't trigger on varied patterns"""
        agent = Agent(
            workdir=str(temp_workdir),
            model="gpt-4",
            api_key="fake-key",
            tools=[],
            max_iterations=10
        )

        # Add varied tool calls
        agent._tool_call_history = ["tool_a", "tool_b", "tool_c", "tool_a", "tool_d", "tool_e"]

        # Should not detect circular pattern (not enough repetitions)
        assert not agent._is_circular_pattern("tool_a")


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
