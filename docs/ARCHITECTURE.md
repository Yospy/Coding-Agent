# Fusion Architecture

This document describes the architecture of Fusion for contributors and developers who want to understand or extend the codebase.

## Table of Contents

1. [Overview](#overview)
2. [Component Diagram](#component-diagram)
3. [Core Components](#core-components)
4. [Tool System](#tool-system)
5. [Docker Sandbox](#docker-sandbox)
6. [Session Management](#session-management)
7. [Data Flow](#data-flow)
8. [Extension Points](#extension-points)

---

## Overview

Fusion is an agentic coding CLI assistant that uses:
- **OpenAI GPT models** for natural language understanding and code generation
- **Tool-based architecture** for extensible functionality
- **Docker sandboxing** for secure command execution
- **Session persistence** for maintaining context across conversations

### Design Principles

1. **Safety First**: All shell commands run in isolated Docker containers
2. **Extensibility**: Tool system allows adding new capabilities easily
3. **Robustness**: Comprehensive error handling and retry logic
4. **Persistence**: Sessions survive restarts and can be resumed

---

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLI Interface                            │
│  (fusion/agent.py: parse_arguments, async_main, REPL loop)      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                           Agent                                  │
│  (MessageHistory, OpenAIClient, StreamHandler, ToolExecutor)    │
└─────────────────────────────────────────────────────────────────┘
                    │                       │
                    ▼                       ▼
┌───────────────────────────┐   ┌──────────────────────────────────┐
│      OpenAI API           │   │         Tool Registry             │
│  (streaming, retries)     │   │  (read_file, write_file, glob,   │
└───────────────────────────┘   │   shell)                          │
                                └──────────────────────────────────┘
                                            │
                    ┌───────────────────────┼───────────────────────┐
                    ▼                       ▼                       ▼
            ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
            │  File Tools │         │  Shell Tool │         │ Session     │
            │ (read/write)│         │             │         │ Storage     │
            └─────────────┘         └─────────────┘         └─────────────┘
                    │                       │                       │
                    ▼                       ▼                       ▼
            ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
            │  Workspace  │         │   Docker    │         │  .fusion/   │
            │  (files)    │         │  Sandbox    │         │  sessions/  │
            └─────────────┘         └─────────────┘         └─────────────┘
```

---

## Core Components

### Agent (`fusion/agent.py`)

The main orchestrator that coordinates:

```python
class Agent:
    def __init__(self, workdir, model, api_key, tools, ...):
        self.client = OpenAIClient(api_key, model)
        self.history = MessageHistory(max_turns=10)
        self.executor = ToolExecutor(ToolRegistry.from_tools(tools))
```

**Key Methods:**
- `run_turn(user_input)`: Executes one conversation turn
- `resume_session(storage)`: Restores context from disk
- `_persist_turn(...)`: Saves conversation to disk

### MessageHistory

Manages conversation context with rolling window:

```python
class MessageHistory:
    def __init__(self, max_turns=10):
        self._system_prompt = None
        self._turns = []  # List of complete turns
        self._current_turn = []  # Messages in progress
```

**Features:**
- System prompt preserved separately (never evicted)
- Rolling window based on complete turns
- Handles partial turns (tool calls in progress)

### OpenAIClient

Wrapper for OpenAI API with:

```python
class OpenAIClient:
    MODEL_LIMITS = {"gpt-4": 8192, "gpt-4-turbo": 128000, ...}

    async def create_completion(self, messages, tools, ...):
        # Pre-flight token validation
        # Retry logic with exponential backoff
        # Error type classification
```

**Features:**
- Pre-flight token counting with tiktoken
- Exponential backoff for rate limits
- Clear error messages for different failure modes

### StreamHandler

Processes streaming responses:

```python
class StreamHandler:
    async def process_stream(self, response_stream, output_callback, timeout):
        # Accumulate text chunks
        # Collect tool calls across stream boundaries
        # Validate JSON completeness
        return (text, tool_calls, finish_reason)
```

### ToolExecutor

Executes tool calls with validation:

```python
class ToolExecutor:
    async def execute_tool_calls(self, tool_calls, timeout_per_tool):
        # Parallel execution
        # JSON schema validation
        # Timeout enforcement
        # Output truncation
```

---

## Tool System

### Tool Base Class (`fusion/tools/base.py`)

All tools inherit from the abstract `Tool` class:

```python
class Tool(ABC):
    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @property
    @abstractmethod
    def parameters(self) -> dict: ...  # JSON Schema

    @abstractmethod
    async def execute(self, **kwargs) -> str: ...
```

**Critical Pattern:** Tools return error strings, NOT exceptions:

```python
# Correct
return "Error: File not found"

# Wrong - don't do this
raise FileNotFoundError()
```

### ToolRegistry

Singleton registry for tool management:

```python
class ToolRegistry:
    def register(self, tool: Tool): ...
    def get(self, name: str) -> Tool: ...
    def list_tools(self) -> list[str]: ...
    def get_tool_schemas(self) -> list[dict]: ...  # For API

    @classmethod
    def from_tools(cls, tools: list[Tool]): ...  # Factory method
```

### Built-in Tools

| Tool | Purpose | File |
|------|---------|------|
| `read_file` | Read file contents | `fusion/tools/read_file.py` |
| `write_file` | Write/create files | `fusion/tools/write_file.py` |
| `glob` | File pattern matching | `fusion/tools/glob.py` |
| `shell` | Execute commands (Docker) | `fusion/tools/shell.py` |

---

## Docker Sandbox

### DockerSandbox (`fusion/sandbox/docker.py`)

Executes commands in isolated containers:

```python
class DockerSandbox:
    def __init__(self, workdir: str, image: str = "python:3.11-slim"):
        self._workdir = Path(workdir).resolve()
        self._image = image

    async def run(self, command: str, timeout: int = 30) -> tuple[str, str, int]:
        # Returns (stdout, stderr, exit_code)
```

**Execution Flow:**
```
run()
  → asyncio.wait_for() [timeout]
    → _run_container()
      → asyncio.to_thread() [async wrapping]
        → _run_container_sync() [Docker SDK calls]
          → finally: container.remove(force=True) [cleanup]
```

**Design Decisions:**
1. **Ephemeral containers**: New container per command
2. **Workspace mounting**: Host directory at `/workspace` (read-write)
3. **Guaranteed cleanup**: Always in `finally` block
4. **Timeout via asyncio**: `asyncio.wait_for()` for clean enforcement

---

## Session Management

### SessionStorage (`fusion/session.py`)

Manages session persistence:

```python
class SessionStorage:
    def __init__(self, workdir: str, session_id: Optional[str] = None):
        self.session_dir = workdir / ".fusion" / "sessions" / session_id
        self.chat_file = self.session_dir / "chat.md"
        self.summary_file = self.session_dir / "summary.md"
```

**Directory Structure:**
```
.fusion/
└── sessions/
    └── abc12345/
        ├── chat.md      # Full conversation history
        └── summary.md   # LLM-generated summary
```

### SummaryGenerator

Generates rolling summaries using the LLM:

```python
class SummaryGenerator:
    async def generate_summary(self, existing_summary, user_input,
                               assistant_response, tool_calls) -> str:
        # Prompts LLM to update summary (max 300 words)
```

---

## Data Flow

### Turn Execution Flow

```
1. User Input
   ↓
2. MessageHistory.add_user_message()
   ↓
3. OpenAIClient.create_completion(stream=True)
   ↓
4. StreamHandler.process_stream()
   ↓
5a. If text only:
    → MessageHistory.add_assistant_message()
    → _persist_turn()
    → Return response

5b. If tool_calls:
    → ToolExecutor.execute_tool_calls()
    → MessageHistory.add_tool_results()
    → Loop back to step 3
```

### Error Recovery Flow

```
1. Exception occurs
   ↓
2. Classify error type
   ↓
3a. Retryable (rate limit, network):
    → Exponential backoff
    → Retry (max 3 times)

3b. Non-retryable (auth, not found):
    → Raise custom exception

3c. Context overflow:
    → Clear history
    → Inform user
```

---

## Extension Points

### Adding a New Tool

1. Create file in `fusion/tools/your_tool.py`:

```python
from .base import Tool

class YourTool(Tool):
    def __init__(self, workdir: str):
        self._workdir = Path(workdir)

    @property
    def name(self) -> str:
        return "your_tool"

    @property
    def description(self) -> str:
        return "What this tool does"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "param1": {"type": "string", "description": "..."}
            },
            "required": ["param1"]
        }

    async def execute(self, param1: str) -> str:
        try:
            # Your logic here
            return "Success: result"
        except Exception as e:
            return f"Error: {str(e)}"
```

2. Register in agent initialization:

```python
tools = [
    ...,
    YourTool(workdir=workdir),
]
```

3. Create tests in `tests/test_tools/test_your_tool.py`

### Adding New Commands

In `handle_special_command()` in `fusion/agent.py`:

```python
elif cmd_lower == '/yourcommand':
    # Your logic here
    return True
```

### Custom Error Handling

Add new exception types in `fusion/agent.py`:

```python
class YourCustomError(Exception):
    """Raised when something specific happens"""
    pass
```

Then handle in `OpenAIClient.create_completion()`.

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | Required | OpenAI API key |
| `FUSION_MODEL` | `gpt-4o-mini` | Model to use |
| `FUSION_TIMEOUT` | `30` | Command timeout (seconds) |
| `FUSION_WORKDIR` | `.` | Working directory |

### CLI Arguments

| Argument | Short | Description |
|----------|-------|-------------|
| `--workdir` | `-w` | Working directory |
| `--session` | `-s` | Resume session ID |
| `--model` | `-m` | OpenAI model |
| `--timeout` | `-t` | Command timeout |
| `--debug` | `-d` | Enable debug logging |
| `--log-file` | | Log file path |
| `--version` | `-V` | Show version |

---

## Testing

### Test Structure

```
tests/
├── test_agent.py        # Agent loop tests
├── test_session.py      # Session management
├── test_e2e.py          # End-to-end integration
├── test_error_handling.py  # Error scenarios
├── test_utils.py        # Utility functions
├── test_tools/          # Tool-specific tests
│   ├── test_read_file.py
│   ├── test_write_file.py
│   ├── test_glob.py
│   └── test_shell.py
└── test_sandbox/        # Docker tests
    └── test_docker.py
```

### Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=fusion --cov-report=term-missing

# Specific module
pytest tests/test_tools/ -v

# Skip Docker tests (if Docker unavailable)
pytest tests/ -v -k "not docker"
```

---

## Security Considerations

1. **Path Validation**: All file operations use `resolve_safe_path()` to prevent directory traversal

2. **Docker Isolation**: Commands run in ephemeral containers with limited access

3. **API Key Protection**: Logging sanitizes API keys (`sk-***` pattern)

4. **Timeout Protection**: All operations have configurable timeouts

5. **No Privilege Escalation**: Docker containers run with default (non-root) user
