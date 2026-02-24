"""
Fusion - Agentic Coding CLI

This module contains:
1. Agent loop components (MessageHistory, OpenAIClient, StreamHandler, ToolExecutor, Agent)
2. CLI entry point (main function)

The agent loop implements robust error handling, token counting, JSON validation,
and circular dependency detection for production-grade reliability.
"""

import os
import sys
import uuid
import asyncio
import argparse
import json
import time
import traceback
from pathlib import Path
from typing import Callable, Optional
import random

from rich.console import Console
from rich.panel import Panel
from dotenv import load_dotenv

import tiktoken
from openai import AsyncOpenAI
from jsonschema import validate, ValidationError

from fusion import __version__
from fusion.logging_config import setup_logging, get_logger
from fusion.tools.base import Tool, ToolRegistry
from fusion.tools.read_file import ReadFileTool
from fusion.tools.write_file import WriteFileTool
from fusion.tools.glob import GlobTool
from fusion.tools.shell import ShellTool
from fusion.sandbox.docker import DockerSandbox
from fusion.session import SessionStorage, SummaryGenerator


# ============================================================================
# Custom Exceptions
# ============================================================================

class ContextLengthExceededError(Exception):
    """Raised when message context exceeds model token limit"""
    pass


class APIKeyInvalidError(Exception):
    """Raised when OpenAI API key is invalid"""
    pass


class RateLimitError(Exception):
    """Raised when rate limit is exceeded after retries"""
    pass


class ModelNotFoundError(Exception):
    """Raised when specified model doesn't exist"""
    pass


class NetworkError(Exception):
    """Raised when network errors persist after retries"""
    pass


class StreamTimeoutError(Exception):
    """Raised when stream processing exceeds timeout"""
    pass


# ============================================================================
# Message History Management
# ============================================================================

class MessageHistory:
    """
    Manages conversation message history with rolling window.

    Features:
    - System prompt preserved separately (never evicted)
    - Rolling window based on complete turns
    - Turn = user message + (optional tool results) + final assistant message
    - Partial turns not evicted until finalized
    """

    def __init__(self, max_turns: int = 10):
        """
        Initialize message history.

        Args:
            max_turns: Maximum number of complete turns to retain
        """
        self._system_prompt: Optional[dict] = None
        self._turns: list[list[dict]] = []  # Each turn is a list of messages
        self._current_turn: list[dict] = []  # Accumulates messages for current turn
        self.max_turns = max_turns

    def set_system_prompt(self, content: str):
        """Set system prompt (never evicted by rolling window)"""
        self._system_prompt = {"role": "system", "content": content}

    def add_user_message(self, content: str):
        """
        Add user message and start a new turn.

        Args:
            content: User message content
        """
        if self._current_turn:
            # Finalize previous turn if not already finalized
            self._finalize_current_turn()

        self._current_turn = [{"role": "user", "content": content}]

    def add_assistant_message(self, content: str, tool_calls: Optional[list] = None):
        """
        Add assistant message (may or may not finalize turn).

        Args:
            content: Assistant message content
            tool_calls: Optional list of tool calls (if present, turn not finalized)
        """
        msg = {"role": "assistant", "content": content}

        if tool_calls:
            msg["tool_calls"] = tool_calls

        self._current_turn.append(msg)

        # If no tool calls, finalize turn
        if not tool_calls:
            self._finalize_current_turn()

    def add_tool_results(self, results: list[dict]):
        """
        Add tool results to current turn.

        Args:
            results: List of tool result messages
        """
        self._current_turn.extend(results)

    def _finalize_current_turn(self):
        """Move current turn to history and enforce max_turns rolling window"""
        if self._current_turn:
            self._turns.append(self._current_turn)
            self._current_turn = []

            # Enforce rolling window
            if len(self._turns) > self.max_turns:
                self._turns.pop(0)  # Remove oldest turn

    def get_messages(self) -> list[dict]:
        """
        Get all messages including system prompt and current partial turn.

        Returns:
            List of messages in OpenAI format
        """
        messages = []

        if self._system_prompt:
            messages.append(self._system_prompt)

        # Add finalized turns
        for turn in self._turns:
            messages.extend(turn)

        # Add current partial turn
        messages.extend(self._current_turn)

        return messages

    def clear(self):
        """Clear all history except system prompt"""
        self._turns = []
        self._current_turn = []


# ============================================================================
# OpenAI API Client Wrapper
# ============================================================================

class OpenAIClient:
    """
    OpenAI API client with token counting, validation, and retry logic.

    Features:
    - Pre-flight token validation using tiktoken
    - Exponential backoff for rate limits
    - Retry logic for transient network errors
    - Clear error messages for different failure modes
    """

    # Token limits per model
    MODEL_LIMITS = {
        "gpt-4": 8192,
        "gpt-4-32k": 32768,
        "gpt-4-turbo": 128000,
        "gpt-4-turbo-preview": 128000,
        "gpt-3.5-turbo": 4096,
        "gpt-3.5-turbo-16k": 16384,
        "gpt-4o": 128000,
        "gpt-4o-mini": 128000,
    }

    def __init__(self, api_key: str, model: str = "gpt-4"):
        """
        Initialize OpenAI client.

        Args:
            api_key: OpenAI API key
            model: Model name (default: gpt-4)
        """
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

        # Get tokenizer for this model
        try:
            self.tokenizer = tiktoken.encoding_for_model(model)
        except KeyError:
            # Fallback to gpt-4 encoding for unknown models
            self.tokenizer = tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, messages: list, tools: Optional[list] = None) -> int:
        """
        Count tokens in messages and tools using tiktoken.

        Args:
            messages: List of messages
            tools: Optional list of tool definitions

        Returns:
            Total token count
        """
        total = 0

        # Count message tokens
        for msg in messages:
            total += 4  # Message formatting overhead
            total += len(self.tokenizer.encode(msg.get("content", "")))

            if "tool_calls" in msg:
                total += len(self.tokenizer.encode(str(msg["tool_calls"])))

        # Count tool tokens (function definitions)
        if tools:
            total += len(self.tokenizer.encode(str(tools)))

        return total

    async def create_completion(
        self,
        messages: list,
        tools: Optional[list] = None,
        stream: bool = False,
        max_tokens: int = 1000,
        max_retries: int = 3
    ):
        """
        Create chat completion with pre-flight token validation and retry logic.

        Args:
            messages: List of messages
            tools: Optional list of tool definitions
            stream: Whether to stream the response
            max_tokens: Maximum tokens to generate
            max_retries: Maximum number of retries for transient errors

        Returns:
            OpenAI completion response

        Raises:
            ContextLengthExceededError: If context exceeds model limit
            APIKeyInvalidError: If API key is invalid
            RateLimitError: If rate limited after all retries
            ModelNotFoundError: If model doesn't exist
            NetworkError: If network errors persist after retries
        """
        # PRE-FLIGHT: Check context size
        logger = get_logger("fusion.openai")
        start_time = time.time()

        token_count = self.count_tokens(messages, tools)
        model_limit = self.MODEL_LIMITS.get(self.model, 8192)

        logger.debug(f"API call: model={self.model}, tokens={token_count}/{model_limit}, stream={stream}")

        # Reserve tokens for response
        available_tokens = model_limit - max_tokens

        if token_count > available_tokens:
            raise ContextLengthExceededError(
                f"Context size ({token_count} tokens) exceeds model limit "
                f"({model_limit} tokens). Please reduce message history."
            )

        # Retry logic with exponential backoff
        retry_count = 0
        base_delay = 1.0

        while retry_count <= max_retries:
            try:
                params = {
                    "model": self.model,
                    "messages": messages,
                    "stream": stream,
                    "max_tokens": max_tokens,
                }

                if tools:
                    params["tools"] = tools
                    params["tool_choice"] = "auto"

                response = await self.client.chat.completions.create(**params)
                elapsed = time.time() - start_time
                logger.debug(f"API response received in {elapsed:.2f}s")
                return response

            except Exception as e:
                error_type = type(e).__name__
                error_msg = str(e)
                # Check both type name and error message for error classification
                error_info = f"{error_type}: {error_msg}"

                # Handle different error types
                if "AuthenticationError" in error_type or "AuthenticationError" in error_msg:
                    raise APIKeyInvalidError(f"Invalid API key: {error_msg}")

                elif "RateLimitError" in error_type or "RateLimitError" in error_msg:
                    # Exponential backoff for rate limits
                    if retry_count < max_retries:
                        delay = base_delay * (2 ** retry_count)
                        # Add jitter (random 0-1 seconds)
                        delay += random.random()

                        print(f"Rate limited. Retrying in {delay:.1f}s...")
                        await asyncio.sleep(delay)
                        retry_count += 1
                        continue
                    else:
                        raise RateLimitError(f"Rate limit exceeded after {max_retries} retries")

                elif "NotFoundError" in error_type or "NotFoundError" in error_msg:
                    raise ModelNotFoundError(f"Model '{self.model}' not found")

                elif any(term in error_info for term in ["Timeout", "NetworkError", "ConnectionError", "Connection refused"]):
                    # Retry transient network errors
                    if retry_count < max_retries:
                        delay = base_delay * (2 ** retry_count)
                        print(f"Network error. Retrying in {delay:.1f}s...")
                        await asyncio.sleep(delay)
                        retry_count += 1
                        continue
                    else:
                        raise NetworkError(f"Network error after {max_retries} retries: {error_msg}")

                else:
                    # Unknown error, don't retry
                    raise


# ============================================================================
# Streaming Response Handler
# ============================================================================

class StreamHandler:
    """
    Process streaming responses with robust partial JSON accumulation.

    Features:
    - Handles partial JSON chunks split across stream boundaries
    - Validates complete JSON before returning tool calls
    - Timeout protection for hanging streams
    - Skips invalid tool calls with warnings
    """

    async def process_stream(
        self,
        response_stream,
        output_callback: Optional[Callable[[str], None]] = None,
        timeout: int = 300
    ) -> tuple[str, list[dict], str]:
        """
        Process streaming response with robust partial JSON handling.

        Args:
            response_stream: OpenAI streaming response
            output_callback: Optional callback for streaming text (receives text chunks)
            timeout: Stream processing timeout in seconds

        Returns:
            Tuple of (complete_text, tool_calls_list, finish_reason)

        Raises:
            StreamTimeoutError: If stream processing exceeds timeout
        """
        accumulated_text = ""
        tool_calls = {}  # Dict by index for accumulation
        finish_reason = None

        try:
            async with asyncio.timeout(timeout):
                async for chunk in response_stream:
                    if not chunk.choices:
                        continue

                    delta = chunk.choices[0].delta

                    # Accumulate text content
                    if delta.content:
                        accumulated_text += delta.content
                        if output_callback:
                            output_callback(delta.content)

                    # Accumulate tool calls
                    if delta.tool_calls:
                        for tool_call_chunk in delta.tool_calls:
                            index = tool_call_chunk.index

                            # Initialize tool call entry with correct OpenAI format
                            if index not in tool_calls:
                                tool_calls[index] = {
                                    "type": "function",
                                    "id": "",
                                    "function": {
                                        "name": "",
                                        "arguments": "",
                                    }
                                }

                            # Accumulate fields
                            if tool_call_chunk.id:
                                tool_calls[index]["id"] = tool_call_chunk.id

                            if tool_call_chunk.function:
                                if tool_call_chunk.function.name:
                                    tool_calls[index]["function"]["name"] = tool_call_chunk.function.name

                                if tool_call_chunk.function.arguments:
                                    tool_calls[index]["function"]["arguments"] += tool_call_chunk.function.arguments

                    # Check finish reason
                    if chunk.choices[0].finish_reason:
                        finish_reason = chunk.choices[0].finish_reason

        except asyncio.TimeoutError:
            raise StreamTimeoutError(f"Stream processing exceeded {timeout}s timeout")

        # Validate and parse tool calls
        validated_tool_calls = []
        for index, tool_call in sorted(tool_calls.items()):
            # Validate completeness
            if not tool_call["id"]:
                print(f"Warning: Tool call {index} missing ID, skipping")
                continue
            if not tool_call["function"]["name"]:
                print(f"Warning: Tool call {index} missing name, skipping")
                continue

            # Validate JSON arguments
            try:
                # Test parse to validate JSON
                json.loads(tool_call["function"]["arguments"])
                validated_tool_calls.append(tool_call)
            except json.JSONDecodeError as e:
                print(f"Warning: Tool call {index} has invalid JSON arguments: {e}")
                print(f"  Arguments: {tool_call['function']['arguments'][:100]}...")
                # Skip invalid tool call
                continue

        return accumulated_text, validated_tool_calls, finish_reason


# ============================================================================
# Tool Execution Coordinator
# ============================================================================

class ToolExecutor:
    """
    Execute tool calls with validation, timeout, and error handling.

    Features:
    - JSON schema validation against tool parameter definitions
    - Per-tool timeout enforcement
    - Parallel execution when possible
    - Output truncation for large results
    - Binary output encoding fallback
    - Comprehensive error messages
    """

    def __init__(self, tool_registry: ToolRegistry):
        """
        Initialize tool executor.

        Args:
            tool_registry: ToolRegistry instance with available tools
        """
        self.registry = tool_registry

    async def execute_tool_calls(
        self,
        tool_calls: list[dict],
        timeout_per_tool: int = 60
    ) -> list[dict]:
        """
        Execute tool calls with validation and timeout.

        Args:
            tool_calls: List of tool calls from LLM
            timeout_per_tool: Maximum execution time per tool in seconds

        Returns:
            List of tool results in OpenAI format:
            [{"role": "tool", "tool_call_id": "...", "content": "..."}]
        """
        # Execute in parallel when possible
        tasks = []
        for tool_call in tool_calls:
            task = self._execute_single_tool(tool_call, timeout_per_tool)
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Convert any exceptions to error results
        formatted_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                formatted_results.append({
                    "role": "tool",
                    "tool_call_id": tool_calls[i]["id"],
                    "content": f"Error: Tool execution raised exception: {str(result)}"
                })
            else:
                formatted_results.append(result)

        return formatted_results

    async def _execute_single_tool(
        self,
        tool_call: dict,
        timeout: int
    ) -> dict:
        """
        Execute single tool with validation and error handling.

        Args:
            tool_call: Tool call dict with type, id, and function (name, arguments)
            timeout: Execution timeout in seconds

        Returns:
            Tool result in OpenAI format
        """
        tool_id = tool_call["id"]
        tool_name = tool_call["function"]["name"]
        tool_arguments_str = tool_call["function"]["arguments"]

        start_time = time.time()

        try:
            # 1. Look up tool in registry
            try:
                tool = self.registry.get(tool_name)
            except KeyError:
                return {
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": f"Error: Tool '{tool_name}' not found in registry. "
                               f"Available tools: {', '.join(self.registry.list_tools())}"
                }

            # 2. Parse JSON arguments
            try:
                arguments = json.loads(tool_arguments_str)
            except json.JSONDecodeError as e:
                return {
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": f"Error: Invalid JSON in tool arguments: {str(e)}\n"
                               f"Arguments received: {tool_arguments_str[:200]}..."
                }

            # 3. Validate arguments against tool schema
            try:
                validate(instance=arguments, schema=tool.parameters)
            except ValidationError as e:
                return {
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": f"Error: Invalid arguments for tool '{tool_name}': {e.message}\n"
                               f"Required schema: {json.dumps(tool.parameters, indent=2)}"
                }

            # 4. Execute tool with timeout
            try:
                output = await asyncio.wait_for(
                    tool.execute(**arguments),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                return {
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "content": f"Error: Tool '{tool_name}' execution exceeded {timeout}s timeout"
                }

            # 5. Handle output encoding
            if isinstance(output, bytes):
                # Try UTF-8 decode with fallback
                try:
                    output = output.decode('utf-8')
                except UnicodeDecodeError:
                    # Fallback to base64 for binary data
                    import base64
                    output = f"[Binary output, base64 encoded]\n{base64.b64encode(output).decode('ascii')}"

            # 6. Truncate large outputs
            if len(output) > 5000:
                output = (
                    output[:2000] +
                    f"\n\n... [truncated {len(output) - 4000} characters] ...\n\n" +
                    output[-2000:]
                )

            # 7. Log execution
            elapsed = time.time() - start_time
            logger = get_logger("fusion.tools")
            logger.debug(f"Tool '{tool_name}' executed in {elapsed:.2f}s, output: {len(output)} chars")

            return {
                "role": "tool",
                "tool_call_id": tool_id,
                "content": output
            }

        except Exception as e:
            # Catch unexpected exceptions
            return {
                "role": "tool",
                "tool_call_id": tool_id,
                "content": f"Error: Unexpected exception during tool execution: {str(e)}\n"
                           f"Traceback: {traceback.format_exc()}"
            }


# ============================================================================
# Core Agent Loop
# ============================================================================

class Agent:
    """
    Main agent orchestrator with circular dependency detection and error recovery.

    Features:
    - OpenAI integration with streaming
    - Tool execution coordination
    - Message history management
    - Circular dependency detection
    - Context overflow recovery
    - Comprehensive error handling
    """

    def __init__(
        self,
        workdir: str,
        model: str,
        api_key: str,
        tools: list[Tool],
        max_iterations: int = 10,
        session_storage: Optional[SessionStorage] = None
    ):
        """
        Initialize agent.

        Args:
            workdir: Working directory for file operations
            model: OpenAI model name
            api_key: OpenAI API key
            tools: List of available tools
            max_iterations: Maximum iterations per turn (prevents infinite loops)
            session_storage: Optional SessionStorage for persistence (backward compatible)
        """
        self.workdir = workdir
        self.client = OpenAIClient(api_key=api_key, model=model)
        self.history = MessageHistory(max_turns=10)
        self.executor = ToolExecutor(ToolRegistry.from_tools(tools))
        self.max_iterations = max_iterations

        # Session persistence (optional)
        self.session_storage = session_storage
        self.summary_generator = SummaryGenerator(self.client) if session_storage else None
        self._turn_counter = 0

        # For circular dependency detection
        self._tool_call_history: list[str] = []

    async def run_turn(
        self,
        user_input: str,
        output_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        Execute one conversation turn with circular dependency detection.

        Args:
            user_input: User's message
            output_callback: Optional callback for streaming output

        Returns:
            Final assistant response
        """
        # Increment turn counter
        self._turn_counter += 1

        # Add user message
        self.history.add_user_message(user_input)

        # Reset tool call history for this turn
        self._tool_call_history = []

        # Track tool calls for persistence
        all_tool_calls = []

        logger = get_logger("fusion.agent")
        iteration = 0
        while iteration < self.max_iterations:
            iteration += 1
            logger.debug(f"Turn iteration {iteration}/{self.max_iterations}")

            try:
                # Get current messages
                messages = self.history.get_messages()

                # Get tool schemas
                tool_schemas = self.executor.registry.get_tool_schemas()

                # Call OpenAI
                stream = await self.client.create_completion(
                    messages=messages,
                    tools=tool_schemas,
                    stream=True
                )

                # Process stream
                handler = StreamHandler()
                text, tool_calls, finish_reason = await handler.process_stream(
                    stream,
                    output_callback
                )

                # Add assistant message
                self.history.add_assistant_message(text, tool_calls if tool_calls else None)

                # Track tool calls for persistence
                if tool_calls:
                    all_tool_calls.extend(tool_calls)

                # If no tool calls, turn is complete
                if not tool_calls:
                    # Persist this turn
                    await self._persist_turn(user_input, text, all_tool_calls)
                    return text

                # Check for circular dependencies
                tool_call_signature = self._get_tool_call_signature(tool_calls)
                if self._is_circular_pattern(tool_call_signature):
                    error_msg = (
                        f"Warning: Circular tool call pattern detected. "
                        f"Breaking loop after {iteration} iterations.\n"
                        f"Pattern: {' -> '.join(self._tool_call_history[-6:])}"
                    )
                    logger.warning(error_msg)
                    final_text = text + "\n\n" + error_msg
                    # Persist this turn
                    await self._persist_turn(user_input, final_text, all_tool_calls)
                    return final_text

                self._tool_call_history.append(tool_call_signature)

                # Execute tools
                tool_results = await self.executor.execute_tool_calls(tool_calls)

                # Store results in tool_calls for persistence
                for i, tc in enumerate(tool_calls):
                    if i < len(tool_results):
                        tc['result'] = tool_results[i].get('content', 'No result')

                # Add tool results to history
                self.history.add_tool_results(tool_results)

                # Loop back to get next LLM response

            except ContextLengthExceededError as e:
                # Context overflow: aggressive history truncation
                error_msg = f"Error: Context limit exceeded. {str(e)}"
                print(error_msg)

                # Persist error
                await self._persist_turn(user_input, error_msg, all_tool_calls)

                # Try to recover by keeping only recent messages
                self.history.clear()
                self.history.add_user_message(user_input)
                return error_msg

            except Exception as e:
                # Log error and return to user
                error_msg = f"Error during agent execution: {str(e)}"
                print(f"Agent error: {e}")
                traceback.print_exc()

                # Persist error
                await self._persist_turn(user_input, error_msg, all_tool_calls)
                return error_msg

        # Max iterations reached
        warning = f"Warning: Reached maximum iterations ({self.max_iterations}). Stopping."
        print(warning)

        # Get last assistant message if available
        messages = self.history.get_messages()
        last_content = ""
        for msg in reversed(messages):
            if msg["role"] == "assistant":
                last_content = msg.get("content", "")
                break

        final_response = last_content + "\n\n" + warning

        # Persist this turn
        await self._persist_turn(user_input, final_response, all_tool_calls)

        return final_response

    def _get_tool_call_signature(self, tool_calls: list[dict]) -> str:
        """
        Get signature for tool calls (for pattern detection).

        Args:
            tool_calls: List of tool calls

        Returns:
            Signature string
        """
        return "+".join(sorted(tc["function"]["name"] for tc in tool_calls))

    def _is_circular_pattern(self, signature: str) -> bool:
        """
        Detect if tool call pattern is circular.

        Args:
            signature: Tool call signature

        Returns:
            True if circular pattern detected
        """
        # Check if same signature repeated 3+ times in last 6 calls
        if len(self._tool_call_history) < 6:
            return False

        recent = self._tool_call_history[-6:]
        return recent.count(signature) >= 3

    async def _persist_turn(
        self,
        user_input: str,
        assistant_response: str,
        tool_calls: list[dict]
    ) -> None:
        """
        Persist turn to disk (chat.md and summary.md).

        Args:
            user_input: User's message
            assistant_response: Assistant's response
            tool_calls: List of tool calls made during this turn
        """
        if not self.session_storage or not self.summary_generator:
            return

        try:
            # 1. Append to chat.md
            self.session_storage.append_turn(
                turn_number=self._turn_counter,
                user_input=user_input,
                assistant_response=assistant_response,
                tool_calls=tool_calls if tool_calls else None
            )

            # 2. Generate and save updated summary
            existing_summary = self.session_storage.read_summary()
            new_summary = await self.summary_generator.generate_summary(
                existing_summary=existing_summary,
                user_input=user_input,
                assistant_response=assistant_response,
                tool_calls=tool_calls if tool_calls else None
            )
            self.session_storage.write_summary(new_summary)

        except Exception as e:
            # Log but don't block the agent
            print(f"Warning: Failed to persist turn: {e}")

    async def resume_session(self, session_storage: SessionStorage) -> None:
        """
        Resume an existing session by loading context from disk.

        Args:
            session_storage: SessionStorage instance pointing to existing session

        Raises:
            ValueError: If session doesn't exist
        """
        if not session_storage.exists():
            raise ValueError(f"Session {session_storage.session_id} does not exist")

        # Set session storage
        self.session_storage = session_storage
        self.summary_generator = SummaryGenerator(self.client)

        # Load summary
        summary = session_storage.read_summary()

        # Load recent turns
        recent_messages = session_storage.get_recent_turns(n=5)

        # Clear current history
        self.history.clear()

        # Add summary as context (if exists)
        if summary:
            # Add summary as a system-like message in the first user message
            context_msg = f"[Session Context]\n{summary}\n\n[Continuing conversation...]"
            self.history.add_user_message(context_msg)
            self.history.add_assistant_message("I understand the context. How can I help you continue?")

        # Add recent messages
        for msg in recent_messages:
            if msg["role"] == "user":
                self.history.add_user_message(msg["content"])
            elif msg["role"] == "assistant":
                self.history.add_assistant_message(msg["content"])

        print(f"✓ Resumed session {session_storage.session_id}")
        print(f"  Loaded summary and {len(recent_messages)} recent messages")

    def get_context_for_turn(self) -> list[dict]:
        """
        Get context for the current turn (summary + recent history).

        Returns:
            List of message dictionaries for LLM
        """
        if not self.session_storage:
            # No session storage, return normal history
            return self.history.get_messages()

        # Load summary
        summary = self.session_storage.read_summary()

        # Get messages from history
        messages = self.history.get_messages()

        # If we have a summary, prepend it as context
        if summary and messages:
            # Add summary as enhanced system prompt or first user message
            enhanced_messages = [{
                "role": "system",
                "content": f"Session Context:\n{summary}"
            }]
            enhanced_messages.extend(messages)
            return enhanced_messages

        return messages


# ============================================================================
# CLI Argument Parsing (Sprint 6)
# ============================================================================


def parse_arguments():
    """
    Parse command-line arguments for Fusion CLI.

    Returns:
        argparse.Namespace: Parsed arguments with:
            - workdir: Working directory path
            - session: Session ID to resume (or None)
            - model: OpenAI model name (or None for env/default)
            - timeout: Command timeout in seconds
    """
    parser = argparse.ArgumentParser(
        prog="fusion",
        description="Fusion - Agentic Coding CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  fusion                          Start new session in current directory
  fusion --workdir /path/to/dir   Start in specific directory
  fusion --session abc123         Resume existing session
  fusion --model gpt-4            Use specific model
  fusion --timeout 60             Set command timeout to 60 seconds
  fusion --debug                  Enable verbose logging

Environment Variables:
  OPENAI_API_KEY     Required. Your OpenAI API key
  FUSION_MODEL       Default model (default: gpt-4o-mini)
"""
    )

    parser.add_argument(
        '--version', '-V',
        action='version',
        version=f'fusion {__version__}'
    )

    parser.add_argument(
        '--workdir', '-w',
        type=str,
        default=os.getcwd(),
        help='Working directory (default: current directory)'
    )

    parser.add_argument(
        '--session', '-s',
        type=str,
        default=None,
        help='Resume existing session by UUID'
    )

    parser.add_argument(
        '--model', '-m',
        type=str,
        default=None,
        help='OpenAI model (default: FUSION_MODEL env or gpt-4o-mini)'
    )

    parser.add_argument(
        '--timeout', '-t',
        type=int,
        default=30,
        help='Command timeout in seconds (default: 30)'
    )

    parser.add_argument(
        '--debug', '-d',
        action='store_true',
        help='Enable verbose debug logging'
    )

    parser.add_argument(
        '--log-file',
        type=str,
        default=None,
        help='Path to log file (optional)'
    )

    args = parser.parse_args()

    # Validate workdir exists
    if not os.path.isdir(args.workdir):
        parser.error(f"Working directory does not exist: {args.workdir}")

    # Validate timeout is positive
    if args.timeout <= 0:
        parser.error(f"Timeout must be positive, got: {args.timeout}")

    return args


# ============================================================================
# Environment Validation (Sprint 6)
# ============================================================================


def validate_environment(workdir: str, console: Console) -> tuple[bool, bool]:
    """
    Validate runtime environment before starting.

    Checks:
    1. OPENAI_API_KEY is set
    2. Working directory exists and is writable
    3. Docker is available (warning only, not blocking)

    Args:
        workdir: Working directory path
        console: Rich Console instance for output

    Returns:
        Tuple of (is_valid, docker_available):
            - is_valid: True if all required checks pass (errors list is empty)
            - docker_available: True if Docker is available
    """
    errors = []
    warnings = []

    # 1. Check API key
    if not os.getenv("OPENAI_API_KEY"):
        errors.append("OPENAI_API_KEY not set. Set it in .env or environment.")

    # 2. Check workdir exists and is accessible
    if not os.path.isdir(workdir):
        errors.append(f"Working directory does not exist: {workdir}")
    elif not os.access(workdir, os.W_OK):
        errors.append(f"Working directory not writable: {workdir}")

    # 3. Check Docker availability
    from fusion.sandbox.docker import check_docker_available
    docker_available, docker_msg = check_docker_available()
    if not docker_available:
        warnings.append(f"Docker not available. Shell commands will not work. ({docker_msg})")

    # Display errors
    for err in errors:
        console.print(f"[red]✗ Error:[/red] {err}")

    # Display warnings
    for warn in warnings:
        console.print(f"[yellow]⚠ Warning:[/yellow] {warn}")

    return len(errors) == 0, docker_available


# ============================================================================
# CLI Entry Point (from earlier sprint)
# ============================================================================


def generate_session_id():
    """
    Generate a unique 8-character session ID.

    Returns:
        str: 8-character hexadecimal session ID
    """
    return uuid.uuid4().hex[:8]


def display_banner(
    console: Console,
    workdir: str,
    session_id: str,
    model: str,
    api_connected: bool,
    docker_available: bool,
    is_resumed: bool = False
):
    """
    Display the Fusion CLI banner with session information.

    Args:
        console: Rich Console instance
        workdir: Current working directory
        session_id: Session identifier
        model: Model name
        api_connected: Whether API key is configured
        docker_available: Whether Docker is available
        is_resumed: Whether this is a resumed session
    """
    # Status indicators
    api_status = "[green]connected[/green]" if api_connected else "[red]not connected[/red]"
    docker_status = "[green]✓ available[/green]" if docker_available else "[red]✗ unavailable[/red]"
    session_type = "[cyan](resumed)[/cyan]" if is_resumed else "[green](new)[/green]"

    banner_content = f"""[bold cyan]🤖 Fusion - Agentic Coding CLI[/bold cyan]
────────────────────────────────────────
[yellow]📁 Workdir:[/yellow]  {workdir}
[yellow]🆔 Session:[/yellow]  {session_id} {session_type}
[yellow]🤖 Model:[/yellow]    {model} ({api_status})
[yellow]🐳 Docker:[/yellow]   {docker_status}
────────────────────────────────────────
Type your message or 'exit' to quit.
Use /help for available commands."""

    panel = Panel(
        banner_content,
        border_style="cyan",
        padding=(1, 2)
    )
    console.print(panel)


# ============================================================================
# REPL Enhancement (Sprint 6)
# ============================================================================


def get_user_input(console: Console, session_id: str) -> str:
    """
    Get user input with multi-line support.

    Multi-line input: End a line with \\ to continue on the next line.
    The backslash is removed and lines are joined with newlines.

    Args:
        console: Rich Console instance
        session_id: Current session ID (used in prompt)

    Returns:
        Complete user input string (may be multi-line)

    Raises:
        EOFError: If user presses Ctrl+D
    """
    lines = []
    # Show short session ID in prompt
    short_id = session_id[:8] if len(session_id) > 8 else session_id
    prompt = f"[{short_id}]> "

    while True:
        try:
            if not lines:
                # First line - show main prompt
                line = input(prompt)
            else:
                # Continuation line
                line = input("... ")

            # Check for line continuation (ends with backslash)
            if line.endswith('\\'):
                # Remove backslash and continue
                lines.append(line[:-1])
                continue
            else:
                lines.append(line)
                break

        except EOFError:
            raise

    return '\n'.join(lines).strip()


def handle_special_command(
    cmd: str,
    console: Console,
    agent: 'Agent',
    storage: 'SessionStorage'
) -> bool:
    """
    Handle special /commands.

    Supported commands:
    - /help     - Show help message
    - /clear    - Clear conversation history
    - /session  - Show session info
    - /exit     - Exit Fusion (same as 'exit')
    - /quit     - Exit Fusion (same as 'quit')

    Args:
        cmd: The command string (including the /)
        console: Rich Console instance
        agent: Agent instance
        storage: SessionStorage instance

    Returns:
        True if command was handled, False if not a special command
    """
    cmd_lower = cmd.lower().strip()

    if cmd_lower == '/help':
        console.print("""
[bold cyan]Available Commands:[/bold cyan]
  [yellow]/help[/yellow]     - Show this help message
  [yellow]/clear[/yellow]    - Clear conversation history
  [yellow]/session[/yellow]  - Show session information
  [yellow]/exit[/yellow]     - Exit Fusion
  [yellow]/quit[/yellow]     - Exit Fusion

[bold cyan]Input Tips:[/bold cyan]
  - End a line with [yellow]backslash (\\\\)[/yellow] to continue on next line
  - Press [yellow]Ctrl+C[/yellow] or [yellow]Ctrl+D[/yellow] to exit

[bold cyan]CLI Arguments:[/bold cyan]
  [yellow]--workdir PATH[/yellow]     Working directory (default: current)
  [yellow]--session UUID[/yellow]     Resume existing session
  [yellow]--model NAME[/yellow]       OpenAI model (default: gpt-4o-mini)
  [yellow]--timeout SECONDS[/yellow]  Command timeout (default: 30)
  [yellow]--help[/yellow]             Show CLI help
""")
        return True

    elif cmd_lower == '/clear':
        agent.history.clear()
        console.print("[yellow]✓ Conversation history cleared.[/yellow]")
        return True

    elif cmd_lower == '/session':
        console.print(f"[cyan]Session ID:[/cyan]  {storage.session_id}")
        console.print(f"[cyan]Session Dir:[/cyan] {storage.session_dir}")
        console.print(f"[cyan]Workdir:[/cyan]     {storage.workdir}")

        # Show if chat.md exists
        if storage.chat_file.exists():
            size = storage.chat_file.stat().st_size
            console.print(f"[cyan]Chat File:[/cyan]   {storage.chat_file} ({size} bytes)")
        else:
            console.print(f"[cyan]Chat File:[/cyan]   (not yet created)")

        # Show if summary.md exists
        if storage.summary_file.exists():
            console.print(f"[cyan]Summary:[/cyan]     {storage.summary_file}")
        else:
            console.print(f"[cyan]Summary:[/cyan]     (not yet created)")

        return True

    elif cmd_lower in ['/exit', '/quit']:
        # Trigger graceful exit
        raise KeyboardInterrupt

    # Not a recognized command
    return False


# ============================================================================
# Streaming Output Enhancement (Sprint 6)
# ============================================================================


class ToolProgressTracker:
    """
    Track and display tool execution progress.

    Shows visual indicators when tools are running:
    - 🔧 Running: tool_name...
    - ✓ (on success)
    - ✗ (on failure)
    """

    def __init__(self, console: Console):
        """
        Initialize tool progress tracker.

        Args:
            console: Rich Console instance for output
        """
        self.console = console
        self.current_tool: Optional[str] = None

    def on_tool_start(self, tool_name: str):
        """
        Called when a tool starts executing.

        Args:
            tool_name: Name of the tool being executed
        """
        self.current_tool = tool_name
        self.console.print(f"\n[dim]🔧 Running: {tool_name}...[/dim]", end="")

    def on_tool_end(self, tool_name: str, success: bool = True):
        """
        Called when a tool finishes executing.

        Args:
            tool_name: Name of the tool that finished
            success: Whether the tool executed successfully
        """
        status = "[green]✓[/green]" if success else "[red]✗[/red]"
        self.console.print(f" {status}")
        self.current_tool = None


async def async_main():
    """
    Async main entry point for the Fusion CLI with real agent integration.

    Initializes the agent, loads tools, and runs the interactive loop.
    Supports session management, argument parsing, and environment validation.
    """
    # Load environment variables
    load_dotenv()

    # Parse command-line arguments
    args = parse_arguments()

    # Initialize logging
    logger = setup_logging(
        debug=args.debug,
        log_file=args.log_file
    )
    logger.debug(f"Fusion starting with args: workdir={args.workdir}, model={args.model}, debug={args.debug}")

    # Initialize Rich console
    console = Console()
    console.print()  # Empty line for spacing

    # Validate environment
    valid, docker_available = validate_environment(args.workdir, console)
    if not valid:
        return 1

    # Get configuration
    workdir = args.workdir
    api_key = os.getenv("OPENAI_API_KEY")
    model = args.model or os.getenv("FUSION_MODEL", "gpt-4o-mini")
    timeout = args.timeout

    # Initialize session management
    is_resumed = False

    if args.session:
        # Resume existing session
        storage = SessionStorage(workdir=workdir, session_id=args.session)
        if not storage.exists():
            console.print(f"[red]✗ Error:[/red] Session not found: {args.session}")
            # List available sessions as hint
            available = SessionStorage.list_sessions(workdir)
            if available:
                console.print(f"[dim]Available sessions: {', '.join(available[:5])}{'...' if len(available) > 5 else ''}[/dim]")
            return 1
        is_resumed = True
        session_id = args.session
    else:
        # Create new session
        storage = SessionStorage(workdir=workdir)
        session_id = storage.session_id

    # Ensure session directories exist
    storage.ensure_directories()

    # Display welcome banner
    display_banner(
        console=console,
        workdir=workdir,
        session_id=session_id,
        model=model,
        api_connected=api_key is not None,
        docker_available=docker_available,
        is_resumed=is_resumed
    )

    # Initialize tools
    # Create Docker sandbox for ShellTool
    sandbox = DockerSandbox(workdir=workdir)

    tools = [
        ReadFileTool(workdir=workdir),
        WriteFileTool(workdir=workdir),
        GlobTool(workdir=workdir),
        ShellTool(workdir=workdir, sandbox=sandbox),
    ]

    # Initialize agent
    try:
        agent = Agent(
            workdir=workdir,
            model=model,
            api_key=api_key,
            tools=tools,
            max_iterations=10,
            session_storage=storage
        )

        # Set system prompt
        agent.history.set_system_prompt(
            "You are Fusion, an expert coding assistant. You help users with programming tasks "
            "by reading files, writing code, running commands, and answering questions. "
            "Be concise but thorough. Use tools when needed to accomplish tasks."
        )

        # If resuming, load session context
        if is_resumed:
            try:
                await agent.resume_session(storage)
                console.print(f"[green]✓ Session resumed: {session_id}[/green]\n")
            except ValueError as e:
                console.print(f"[yellow]⚠ Could not fully restore session: {e}[/yellow]\n")
        else:
            console.print("[green]✓ Agent initialized. Ready to assist.[/green]\n")

    except Exception as e:
        console.print(f"[red]✗ Error initializing agent:[/red] {e}")
        return 1

    # Main interaction loop
    try:
        while True:
            try:
                # Get user input with multi-line support
                user_input = get_user_input(console, session_id)

                # Handle special commands
                if user_input.startswith('/'):
                    if handle_special_command(user_input, console, agent, storage):
                        continue

                # Handle exit commands
                if user_input.lower() in ["exit", "quit"]:
                    console.print("\n[yellow]Goodbye![/yellow]")
                    break

                # Skip empty input
                if not user_input:
                    continue

                # Create tool progress tracker
                tracker = ToolProgressTracker(console)

                # Create output callback for streaming with tool progress
                def stream_callback(chunk: str):
                    # Check for tool markers
                    if chunk.startswith("[TOOL_START:"):
                        tool_name = chunk.split(":")[1].rstrip("]")
                        tracker.on_tool_start(tool_name)
                    elif chunk.startswith("[TOOL_END:"):
                        parts = chunk.split(":")
                        tool_name = parts[1] if len(parts) > 1 else "unknown"
                        success = "success" in chunk.lower() or "true" in chunk.lower()
                        tracker.on_tool_end(tool_name.rstrip("]"), success)
                    else:
                        console.print(chunk, end="")

                # Call agent with streaming
                console.print("\n[cyan]Assistant:[/cyan] ", end="")
                response = await agent.run_turn(user_input, output_callback=stream_callback)

                # If response wasn't streamed (tool calls only), print it now
                if response and not response.strip():
                    console.print(response)

                console.print()  # Newline after response

            except EOFError:
                # Handle Ctrl+D (EOF)
                console.print("\n[yellow]Goodbye![/yellow]")
                break

    except KeyboardInterrupt:
        # Handle Ctrl+C with cleanup
        console.print("\n[yellow]Shutting down gracefully...[/yellow]")
        logger.info("Received keyboard interrupt, cleaning up...")

        # Cleanup any running Docker containers
        try:
            await cleanup_docker_containers(console)
        except Exception as e:
            logger.debug(f"Cleanup warning: {e}")

        console.print("[yellow]Goodbye![/yellow]")

    # Clean exit
    return 0


async def cleanup_docker_containers(console: Console) -> None:
    """
    Cleanup any orphaned Fusion Docker containers.

    This function finds and removes any containers with the fusion-sandbox prefix
    that may have been left running due to errors or interrupts.
    """
    try:
        import docker
        client = docker.from_env(timeout=5)

        # Find containers matching our naming pattern
        containers = client.containers.list(
            filters={"name": "fusion-sandbox-"},
            all=True
        )

        if containers:
            console.print(f"[dim]Cleaning up {len(containers)} container(s)...[/dim]")
            for container in containers:
                try:
                    container.remove(force=True)
                except Exception:
                    pass  # Ignore individual container errors

    except Exception:
        pass  # Docker may not be available, that's fine


def main():
    """
    Synchronous wrapper for async main.
    """
    return asyncio.run(async_main())


if __name__ == "__main__":
    exit(main())
