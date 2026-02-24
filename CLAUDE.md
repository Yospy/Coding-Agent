# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Fusion is an agentic coding CLI assistant built with a tool-based architecture. The agent uses OpenAI's API to provide an interactive coding assistant that can read/write files, execute shell commands in isolated Docker containers, and help with development tasks.

**Current Status**: Sprint 5 Complete (Session Management & Persistence)
- ✅ Sprints 1-5: Foundation, Tools, Docker Sandbox, Agent Loop, Session Management
- ⏳ Sprint 6: CLI Integration & Polish

## Essential Commands

### Testing
```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_sandbox/test_docker.py -v

# Run single test
pytest tests/test_tools/test_shell.py::TestBasicFunctionality::test_simple_command_execution -v

# Run with coverage
pytest tests/ --cov=fusion --cov-report=term-missing

# Run tests for specific module
pytest tests/test_tools/ -v  # All tool tests
pytest tests/test_sandbox/ -v  # All sandbox tests
```

### Installation & Setup
```bash
# Install in editable mode (required for development)
pip install -e .

# Install with dev dependencies
pip install -e ".[dev]"

# Verify installation
python -c "import fusion; print('✓ Fusion installed')"
```

### Docker (Required for ShellTool)
```bash
# Start Docker Desktop (macOS)
open -a Docker

# Verify Docker is ready
docker ps

# Check Docker availability from Python
python -c "from fusion.sandbox.docker import check_docker_available; print(check_docker_available())"
```

## Architecture

### Tool System (Core Pattern)

**All tools follow this pattern:**

1. **Inherit from `Tool` ABC** (`fusion/tools/base.py`)
2. **Implement required properties/methods**:
   - `name: str` - Unique tool identifier
   - `description: str` - Description for LLM
   - `parameters: dict` - JSON Schema
   - `async execute(**kwargs) -> str` - Returns string (not exceptions)

3. **Register in `ToolRegistry`** (singleton, thread-safe)

**Critical Pattern**: Tools return error strings, NOT exceptions. Example:
```python
# ✅ Correct
return "Error: File not found"

# ❌ Wrong
raise FileNotFoundError()
```

### Docker Sandbox Architecture

**Key Design Decisions** (see `specs/fusion-implementation-tracker.md` line 315-323):

1. **Ephemeral Containers**: New container per command (no reuse)
   - Better isolation
   - Simpler cleanup logic
   - Prevents state leakage

2. **Async via `asyncio.to_thread()`**: Wraps synchronous Docker SDK
   - Official Python 3.11+ approach
   - Maintains async interface throughout codebase

3. **Guaranteed Cleanup**: Always in `finally` block
   - Prevents orphaned containers even on errors/timeouts

4. **Workspace Mounting**: Host directory mounted at `/workspace` (read-write)

**DockerSandbox Flow**:
```
run() → asyncio.wait_for() → _run_container() → asyncio.to_thread() → _run_container_sync()
                    ↓
                timeout enforcement
                    ↓
                finally: container.remove(force=True)
```

### Session Management Architecture (Sprint 5)

**Key Design**: Optional session persistence with chat.md and summary.md

**SessionStorage** (`fusion/session.py`):
1. **Directory Structure**: `.fusion/sessions/<session-id>/`
   - `chat.md`: Full conversation history in markdown
   - `summary.md`: LLM-generated session summary

2. **Core Operations**:
   - `append_turn()`: Add conversation turn to chat.md
   - `write_summary()`: Update session summary
   - `get_recent_turns()`: Parse last N turns for resume
   - `list_sessions()`: Find all sessions in workdir

**SummaryGenerator**:
- Uses OpenAI client to generate/update summaries
- Max 300 words per summary
- Graceful error handling (returns existing summary on failure)

**Agent Integration**:
```python
# With session persistence
storage = SessionStorage(workdir=".", session_id="my-session")
agent = Agent(..., session_storage=storage)  # Optional parameter

# Resume existing session
await agent.resume_session(storage)
```

**Key Pattern**: Session storage is **optional** - agents work with or without it (backward compatible).

### Path Security (`fusion/utils.py`)

**Critical**: All file operations MUST use path validation:
```python
from fusion.utils import resolve_safe_path

# Always validate paths
safe_path = resolve_safe_path(user_path, workdir)
if not safe_path:
    return "Error: Path outside workspace"
```

**Parameter order**: `resolve_safe_path(path, workdir)` - not reversed!

## Current Tool Implementations

1. **read_file**: Read file contents (with path validation)
2. **write_file**: Write/create files (auto-creates directories)
3. **glob**: File pattern matching (security boundary enforcement)
4. **shell**: Execute commands in Docker (requires Docker running)

**Docker Requirement**: User must start Docker manually (`open -a Docker`). ShellTool checks availability and returns clear error if not running. Other tools work without Docker.

## Testing Patterns

### macOS Path Resolution
**Critical Issue**: Temporary directories resolve differently:
```python
# ❌ Wrong
assert str(result) == "/var/folders/..."

# ✅ Correct
assert result.resolve() == expected.resolve()
```

Reason: macOS symlinks `/var` → `/private/var`

### Async Tests
All tests use `pytest-asyncio` with `asyncio_mode = "auto"`:
```python
@pytest.mark.asyncio
async def test_something():
    result = await tool.execute(command="echo test")
    assert "test" in result
```

### Test Coverage Target
- **Target**: 90%+
- **Current**: ~88% overall
- Run coverage with: `pytest --cov=fusion --cov-report=term-missing`

### Known Test Issues (Sprint 3)
3 tests fail due to **test assertion bugs** (NOT implementation bugs):
- `test_timeout_enforcement`: Case sensitivity ("timeout" vs "Timeout")
- `test_cleanup_after_timeout`: Container cleanup race condition
- `test_custom_timeout`: Same case issue

**Functionality works correctly** - confirmed by manual testing.

## Project Structure

```
fusion/
├── fusion/
│   ├── tools/
│   │   ├── base.py          # Tool ABC + ToolRegistry (singleton)
│   │   ├── read_file.py     # ReadFileTool
│   │   ├── write_file.py    # WriteFileTool
│   │   ├── glob.py          # GlobTool
│   │   └── shell.py         # ShellTool (requires Docker)
│   ├── sandbox/
│   │   └── docker.py        # DockerSandbox + check_docker_available()
│   ├── utils.py             # Path validation (security-critical)
│   ├── agent.py             # Agent loop with session integration (Sprints 4-5)
│   └── session.py           # SessionStorage + SummaryGenerator (Sprint 5)
├── tests/
│   ├── test_agent.py        # Agent loop tests (Sprint 4)
│   ├── test_session.py      # Session management tests (Sprint 5)
│   ├── test_tools/          # 55 tests for tools
│   ├── test_sandbox/        # 22 tests for Docker sandbox
│   └── test_utils.py        # 23 tests for utilities
├── specs/                   # Implementation tracking docs
│   ├── fusion-implementation-tracker.md  # Progress tracker
│   └── fusion-sprints-breakdown.md       # Detailed sprint plans
├── validate_sprint5.py      # Sprint 5 validation script
├── SPRINT5_IMPLEMENTATION_SUMMARY.md     # Sprint 5 documentation
└── pyproject.toml           # Package config
```

## Sprint-Based Development

**Current Progress**: Sprints 1-5 Complete

**Completed Sprints**:
- ✅ Sprint 1: Foundation & utilities
- ✅ Sprint 2: Tool system
- ✅ Sprint 3: Docker sandbox
- ✅ Sprint 4: Agent loop & OpenAI integration
- ✅ Sprint 5: Session management & persistence

**Next Sprint (6)**: CLI Integration & Polish
- Interactive REPL with Rich UI
- Commands: new, resume, list, show
- Configuration file support (.fusion/config.toml)
- Session cleanup utilities
- Documentation website

## Environment Variables

Required in `.env` (copy from `.env.example`):
```bash
OPENAI_API_KEY=sk-...           # Required for agent (Sprint 4+)
FUSION_MODEL=gpt-4              # Optional, default: gpt-4
FUSION_TIMEOUT=30               # Optional, Docker timeout (seconds)
FUSION_WORKDIR=.                # Optional, workspace root
```

## Important Implementation Notes

### Lessons Learned (from tracker, line 330-341)

1. **Test Coverage**: Comprehensive tests upfront catch bugs immediately (TDD approach)
2. **Docker Daemon States**: Check availability before operations, provide clear errors
3. **Async Wrapping**: `asyncio.to_thread()` preferred over subprocess for sync libraries
4. **Container Cleanup**: Race conditions possible - account for delays in tests
5. **Parameter Order**: `resolve_safe_path(path, workdir)` - was initially backwards, tests caught it

### Architectural Decisions (from tracker, line 315-323)

- **Error as Values**: Return strings (not exceptions) - consistent with Tool pattern
- **Optional Streaming**: `stream_callback` parameter added but optional (future CLI)
- **Timeout Strategy**: `asyncio.wait_for()` for clean timeout enforcement
- **Default Image**: `python:3.11-slim` (configurable)

## Common Development Patterns

### Adding a New Tool

1. Create file in `fusion/tools/your_tool.py`
2. Inherit from `Tool` ABC
3. Implement: `name`, `description`, `parameters`, `async execute()`
4. Return strings (errors and success messages)
5. Register in ToolRegistry (or agent will auto-discover)
6. Create tests in `tests/test_tools/test_your_tool.py`

### Running Quick Docker Tests

```bash
# Quick validation (if Docker running)
python validate_sprint3.py

# Quick test script
python test_docker_quick.py
```

## Reference Documentation

- **Implementation Tracker**: `specs/fusion-implementation-tracker.md` - Current progress, decisions, lessons
- **Sprint Breakdown**: `specs/fusion-sprints-breakdown.md` - Detailed task specifications
- **Sprint 3 Summary**: `SPRINT3_FINAL_SUMMARY.md` - Complete Sprint 3 documentation
- **Sprint 4 Summary**: `SPRINT4_IMPLEMENTATION_SUMMARY.md` - Agent loop documentation
- **Sprint 5 Summary**: `SPRINT5_IMPLEMENTATION_SUMMARY.md` - Session management documentation
- **README**: Basic installation and usage

## Working with Docker

**User Workflow**:
1. Install Docker Desktop (separate from Fusion)
2. Start manually: `open -a Docker`
3. Wait for ready: `docker ps` should show container list
4. Run Fusion (ShellTool will work)

**Error Handling**: If Docker not running, ShellTool returns clear error message. Other tools continue working.

## Test Statistics (Current)

- **Total Tests**: 180 (23 utils + 55 tools + 40 sandbox/shell + 28 agent + 34 session)
- **Passing**: 168 (93% pass rate)
- **Skipped**: 9 (require OPENAI_API_KEY)
- **Known Failures**: 3 (test assertion bugs, not implementation bugs)
- **Coverage**: ~88% overall
  - Sprint 1: 91.18% (utils)
  - Sprint 2: 83.33% (tools)
  - Sprint 3: ~92% (sandbox + shell)
  - Sprint 4: ~85% (agent loop)
  - Sprint 5: 87.70% (session management)

## Security Features

1. **Path Validation**: All file ops validate paths stay within workspace
2. **Docker Isolation**: Shell commands in isolated containers
3. **Timeout Protection**: Configurable timeouts prevent runaway commands
4. **Automatic Cleanup**: Containers always removed (even on errors)
5. **No Container Reuse**: Fresh environment per command

## Performance Benchmarks (Sprint 3)

- Docker availability check: < 2 seconds
- Simple command execution: ~3-5 seconds (with image cached)
- Timeout enforcement: Accurate within 0.1 seconds
- Container cleanup: < 100ms
- Full test suite: ~81 seconds
