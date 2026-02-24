# Fusion Agent - Sprint & Task Breakdown

## Project Overview
Build a CLI-based agentic coding assistant using Python, OpenAI API, and Docker sandboxing. The agent provides an interactive terminal experience with tool-based file operations and command execution.

## ⚠️ CRITICAL: Incremental Testing Approach

**Before moving to the next sprint, you MUST complete the Sprint Validation section for the current sprint.**

This ensures:
- The deliverable works from **any folder** (no hardcoded paths)
- All components function correctly in isolation
- Security measures are properly implemented
- No regressions from previous sprints

**Workflow:**
1. Complete all tasks in Sprint N
2. Run Sprint N Validation tests
3. Fix any issues found
4. Only then proceed to Sprint N+1

Each sprint includes a **Sprint Validation** section with executable tests. Run these tests from a **different directory** than your development directory to catch location-specific issues.

---

## Sprint 1: Foundation & Project Setup

**Goal:** Establish the project structure, dependencies, and basic utilities. End state: A Python package that can be imported with all dependencies installed and basic project infrastructure in place.

**⚠️ IMPORTANT**: After completing this sprint, perform Sprint Validation (see end of sprint) to ensure the package works from any folder before proceeding to Sprint 2.

### Tasks

#### Task 1.1: Initialize Python Project Structure
**Description:** Create the complete directory structure for the Fusion project with all necessary `__init__.py` files.

**Acceptance Criteria:**
- Directory structure matches specification:
  ```
  fusion/
  ├── agent.py
  ├── fusion/
  │   ├── __init__.py
  │   ├── agent.py
  │   ├── tools/
  │   │   ├── __init__.py
  │   │   ├── base.py
  │   │   ├── shell.py
  │   │   ├── read_file.py
  │   │   ├── write_file.py
  │   │   └── glob.py
  │   └── sandbox/
  │       ├── __init__.py
  │       └── docker.py
  ├── tests/
  │   ├── __init__.py
  │   ├── test_tools/
  │   │   └── __init__.py
  │   └── test_sandbox/
  │       └── __init__.py
  ├── pyproject.toml
  ├── README.md
  └── .env.example
  ```
- All `__init__.py` files exist (can be empty initially)

**Validation:**
```bash
python -c "import fusion; import fusion.tools; import fusion.sandbox"
```

**Dependencies:** None

---

#### Task 1.2: Create pyproject.toml with Dependencies
**Description:** Define project metadata and all required dependencies using modern Python packaging standards.

**Acceptance Criteria:**
- `pyproject.toml` includes:
  - Project name: "fusion"
  - Python version requirement: >=3.11
  - Dependencies: openai, docker, rich, python-dotenv
  - Dev dependencies: pytest, pytest-asyncio, pytest-cov
  - Optional entry point configuration for CLI

**Validation:**
```bash
pip install -e .
pip list | grep -E "openai|docker|rich|python-dotenv"
```

**Dependencies:** Task 1.1

---

#### Task 1.3: Create Environment Configuration Template
**Description:** Create `.env.example` with all required and optional environment variables documented.

**Acceptance Criteria:**
- `.env.example` contains:
  - `OPENAI_API_KEY=your_key_here` (with comment: Required)
  - `FUSION_MODEL=gpt-4` (with comment: Optional, default gpt-4)
  - `FUSION_TIMEOUT=30` (with comment: Optional, command timeout in seconds)
  - `FUSION_WORKDIR=.` (with comment: Optional, default current directory)
- Each variable has a descriptive comment explaining its purpose

**Validation:**
- File exists and is readable
- Contains all 4 documented variables

**Dependencies:** None

---

#### Task 1.4: Create README with Quick Start
**Description:** Write comprehensive README with project overview, installation, and usage instructions.

**Acceptance Criteria:**
- README.md includes sections:
  - Overview (what Fusion is)
  - Prerequisites (Python 3.11+, Docker)
  - Installation steps
  - Quick start example
  - Environment variables documentation
  - Architecture overview (brief)
- All commands in README are copy-pasteable

**Validation:**
- Follow README installation steps in a fresh directory
- Verify all steps work without errors

**Dependencies:** Task 1.1, 1.2, 1.3

---

#### Task 1.5: Implement Path Validation Utilities
**Description:** Create security utility functions for workspace path validation to prevent directory traversal attacks.

**Acceptance Criteria:**
- Create `fusion/utils.py` with functions:
  - `is_safe_path(target_path: str, workdir: str) -> bool`: Validates path is within workdir
  - `resolve_safe_path(target_path: str, workdir: str) -> Path`: Returns resolved absolute path or raises ValueError
- Functions handle:
  - Absolute paths outside workdir (reject)
  - `..` traversal attempts (reject)
  - Symlink escapes (reject)
  - Relative paths within workdir (accept)
- Comprehensive docstrings with examples

**Validation:**
```python
from fusion.utils import is_safe_path, resolve_safe_path
from pathlib import Path

workdir = "/workspace"

# Should pass
assert is_safe_path("file.txt", workdir)
assert is_safe_path("./subdir/file.txt", workdir)
assert is_safe_path("subdir/../file.txt", workdir)

# Should fail
assert not is_safe_path("/etc/passwd", workdir)
assert not is_safe_path("../../../etc/passwd", workdir)
```

**Dependencies:** Task 1.1

---

#### Task 1.6: Set Up Pytest Configuration
**Description:** Configure pytest for async testing with coverage reporting.

**Acceptance Criteria:**
- Create `pytest.ini` or `pyproject.toml` section with:
  - Test discovery patterns
  - Asyncio mode = auto
  - Coverage configuration (minimum 80% for new code)
  - Verbose output enabled
- Create sample test in `tests/test_utils.py` testing path validation utilities

**Validation:**
```bash
pytest tests/ -v
pytest tests/ --cov=fusion --cov-report=term-missing
```

**Dependencies:** Task 1.1, 1.2, 1.5

---

### Sprint 1 Validation

**Objective:** Verify the Sprint 1 deliverable works from any folder before proceeding to Sprint 2.

**Test Steps:**

1. **Clean Environment Test:**
   ```bash
   # Test in a completely different directory
   cd /tmp
   mkdir fusion-test
   cd fusion-test

   # Clone or copy the fusion project
   cp -r /path/to/fusion .
   cd fusion

   # Fresh install
   python -m venv .venv
   source .venv/bin/activate
   pip install -e .
   ```

2. **Import Test:**
   ```bash
   python -c "import fusion; import fusion.tools; import fusion.sandbox; print('✓ All imports successful')"
   ```

3. **Utility Test:**
   ```bash
   python -c "
   from fusion.utils import is_safe_path, resolve_safe_path
   from pathlib import Path

   # Test path validation
   assert is_safe_path('file.txt', '/workspace')
   assert not is_safe_path('/etc/passwd', '/workspace')
   print('✓ Path validation works')
   "
   ```

4. **Pytest Test:**
   ```bash
   pytest tests/ -v
   # Should run tests (even if minimal at this stage)
   # All tests should pass
   ```

5. **Dependency Verification:**
   ```bash
   pip list | grep -E "openai|docker|rich|python-dotenv|pytest"
   # All dependencies should be listed
   ```

**Success Criteria:**
- ✅ Package installs successfully from any directory
- ✅ All imports work without errors
- ✅ Path validation utilities function correctly
- ✅ Pytest discovers and runs tests
- ✅ All dependencies are installed
- ✅ No hardcoded paths or location-specific issues

**If validation fails:** Debug and fix issues before proceeding to Sprint 2. Common issues:
- Missing `__init__.py` files
- Incorrect imports (absolute vs relative)
- Missing dependencies in `pyproject.toml`
- Hardcoded paths in code

---

## Sprint 2: Core Tool System

**Goal:** Implement the tool base class, registry system, and file-based tools (read_file, write_file, glob). End state: Three working file tools that can be unit tested independently.

### Tasks

#### Task 2.1: Implement Tool Base Class
**Description:** Create the abstract base class for all tools with OpenAI function calling schema generation.

**Acceptance Criteria:**
- `fusion/tools/base.py` contains:
  - `Tool` abstract base class with:
    - `name: str` property
    - `description: str` property
    - `parameters: dict` property (JSON Schema format)
    - `async execute(**kwargs) -> str` abstract method
  - `to_openai_schema() -> dict` method returning OpenAI function calling format:
    ```python
    {
        "type": "function",
        "function": {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters
        }
    }
    ```
- Comprehensive docstrings with usage examples

**Validation:**
```python
from fusion.tools.base import Tool

class DummyTool(Tool):
    @property
    def name(self): return "dummy"
    @property
    def description(self): return "A test tool"
    @property
    def parameters(self): return {"type": "object", "properties": {}}
    async def execute(self, **kwargs): return "test"

tool = DummyTool()
schema = tool.to_openai_schema()
assert schema["type"] == "function"
assert schema["function"]["name"] == "dummy"
```

**Dependencies:** Task 1.1

---

#### Task 2.2: Implement Tool Registry
**Description:** Create a registry system for managing and looking up tools by name.

**Acceptance Criteria:**
- Add to `fusion/tools/base.py`:
  - `ToolRegistry` class with:
    - `register(tool: Tool) -> None`: Add tool to registry
    - `get(name: str) -> Tool`: Retrieve tool by name (raises KeyError if not found)
    - `get_all() -> list[Tool]`: Get all registered tools
    - `to_openai_schemas() -> list[dict]`: Get all tools as OpenAI schemas
  - Registry is a singleton or module-level instance
- Thread-safe registration

**Validation:**
```python
from fusion.tools.base import ToolRegistry, Tool

registry = ToolRegistry()
dummy_tool = DummyTool()
registry.register(dummy_tool)

assert registry.get("dummy") == dummy_tool
assert len(registry.get_all()) == 1
assert len(registry.to_openai_schemas()) == 1
```

**Dependencies:** Task 2.1

---

#### Task 2.3: Implement ReadFileTool
**Description:** Create tool for reading file contents from the workspace with path validation.

**Acceptance Criteria:**
- `fusion/tools/read_file.py` contains `ReadFileTool(Tool)`:
  - Name: "read_file"
  - Description: "Read the contents of a file from the workspace."
  - Parameters: `{"path": {"type": "string", "description": "..."}}`
  - `execute(path: str)` returns file contents as string
  - Uses `resolve_safe_path()` for validation
  - Handles errors gracefully (file not found, permission denied, etc.)
  - Returns error messages as strings, not exceptions
- Encoding: UTF-8 with error handling for binary files

**Validation:**
```python
import asyncio
from fusion.tools.read_file import ReadFileTool
from pathlib import Path
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("Hello, Fusion!")

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.txt")
        assert "Hello, Fusion!" in result

        # Test security
        result = await tool.execute(path="../../../etc/passwd")
        assert "error" in result.lower() or "denied" in result.lower()

asyncio.run(test())
```

**Dependencies:** Task 1.5, 2.1

---

#### Task 2.4: Implement WriteFileTool
**Description:** Create tool for writing content to files in the workspace with path validation.

**Acceptance Criteria:**
- `fusion/tools/write_file.py` contains `WriteFileTool(Tool)`:
  - Name: "write_file"
  - Description: "Write content to a file in the workspace. Creates the file if it doesn't exist, overwrites if it does."
  - Parameters: `{"path": {"type": "string"}, "content": {"type": "string"}}`
  - `execute(path: str, content: str)` writes content and returns success message
  - Uses `resolve_safe_path()` for validation
  - Creates parent directories if needed
  - Handles errors gracefully (permission denied, disk full, etc.)
  - Returns success/error messages as strings

**Validation:**
```python
import asyncio
from fusion.tools.write_file import WriteFileTool
from pathlib import Path
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)

        # Test basic write
        result = await tool.execute(path="test.txt", content="Hello!")
        assert "success" in result.lower() or "written" in result.lower()
        assert Path(tmpdir, "test.txt").read_text() == "Hello!"

        # Test directory creation
        result = await tool.execute(path="subdir/nested.txt", content="Nested")
        assert Path(tmpdir, "subdir/nested.txt").exists()

        # Test security
        result = await tool.execute(path="../../../tmp/escape.txt", content="Bad")
        assert "error" in result.lower() or "denied" in result.lower()

asyncio.run(test())
```

**Dependencies:** Task 1.5, 2.1

---

#### Task 2.5: Implement GlobTool
**Description:** Create tool for finding files matching glob patterns in the workspace.

**Acceptance Criteria:**
- `fusion/tools/glob.py` contains `GlobTool(Tool)`:
  - Name: "glob"
  - Description: "Find files matching a glob pattern in the workspace."
  - Parameters: `{"pattern": {"type": "string", "description": "Glob pattern (e.g., '**/*.py', 'src/*.js')"}}`
  - `execute(pattern: str)` returns list of matching paths (relative to workdir)
  - Uses pathlib.glob on workdir
  - Returns paths as newline-separated string
  - Handles errors (invalid pattern, etc.)
  - Security: only returns paths within workdir

**Validation:**
```python
import asyncio
from fusion.tools.glob import GlobTool
from pathlib import Path
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test files
        Path(tmpdir, "file1.py").touch()
        Path(tmpdir, "file2.txt").touch()
        Path(tmpdir, "subdir").mkdir()
        Path(tmpdir, "subdir/file3.py").touch()

        tool = GlobTool(workdir=tmpdir)

        # Test pattern matching
        result = await tool.execute(pattern="*.py")
        assert "file1.py" in result
        assert "file2.txt" not in result

        result = await tool.execute(pattern="**/*.py")
        assert "file1.py" in result
        assert "subdir/file3.py" in result

asyncio.run(test())
```

**Dependencies:** Task 2.1

---

#### Task 2.6: Create Unit Tests for File Tools
**Description:** Comprehensive unit tests for all three file tools covering happy paths, edge cases, and security.

**Acceptance Criteria:**
- `tests/test_tools/test_read_file.py` with:
  - Test reading existing file
  - Test reading non-existent file (error message)
  - Test reading with path traversal (rejected)
  - Test reading binary file (graceful handling)
- `tests/test_tools/test_write_file.py` with:
  - Test writing new file
  - Test overwriting existing file
  - Test creating nested directories
  - Test path traversal (rejected)
  - Test unicode content
- `tests/test_tools/test_glob.py` with:
  - Test simple pattern (*.py)
  - Test recursive pattern (**/*.py)
  - Test no matches (empty result)
  - Test invalid pattern (error handling)
- All tests use temporary directories
- Tests are independent and can run in any order
- Minimum 90% code coverage for tool implementations

**Validation:**
```bash
pytest tests/test_tools/ -v --cov=fusion.tools --cov-report=term-missing
# Expect: all tests pass, coverage >= 90%
```

**Dependencies:** Task 2.3, 2.4, 2.5

---

### Sprint 2 Validation

**Objective:** Verify all file tools work correctly from any working directory.

**Test Steps:**

1. **Tool Functionality Test (from different directory):**
   ```bash
   cd /tmp
   mkdir test-workdir
   cd test-workdir

   python << 'EOF'
   import asyncio
   import sys
   sys.path.insert(0, '/path/to/fusion')  # Adjust to your fusion location

   from fusion.tools.read_file import ReadFileTool
   from fusion.tools.write_file import WriteFileTool
   from fusion.tools.glob import GlobTool
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())

       # Test write
       write_tool = WriteFileTool(workdir=workdir)
       result = await write_tool.execute(path="test.txt", content="Hello, Fusion!")
       print(f"Write: {result}")

       # Test read
       read_tool = ReadFileTool(workdir=workdir)
       result = await read_tool.execute(path="test.txt")
       assert "Hello, Fusion!" in result
       print(f"Read: {result[:50]}")

       # Test glob
       glob_tool = GlobTool(workdir=workdir)
       result = await glob_tool.execute(pattern="*.txt")
       assert "test.txt" in result
       print(f"Glob: {result}")

       print("\n✓ All tools work from different directory!")

   asyncio.run(test())
   EOF
   ```

2. **Security Test (path traversal attempts):**
   ```bash
   python << 'EOF'
   import asyncio
   from fusion.tools.read_file import ReadFileTool
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())
       read_tool = ReadFileTool(workdir=workdir)

       # Should reject path traversal
       result = await read_tool.execute(path="../../../etc/passwd")
       assert "error" in result.lower() or "denied" in result.lower()
       print("✓ Path traversal blocked")

   asyncio.run(test())
   EOF
   ```

3. **Unit Test Execution:**
   ```bash
   cd /path/to/fusion
   pytest tests/test_tools/ -v --cov=fusion.tools --cov-report=term-missing
   # Expect: all tests pass, coverage >= 90%
   ```

4. **Tool Registry Test:**
   ```bash
   python -c "
   from fusion.tools.base import ToolRegistry
   from fusion.tools.read_file import ReadFileTool

   registry = ToolRegistry()
   tool = ReadFileTool(workdir='/tmp')
   registry.register(tool)

   schemas = registry.to_openai_schemas()
   assert len(schemas) == 1
   assert schemas[0]['function']['name'] == 'read_file'
   print('✓ Tool registry works')
   "
   ```

**Success Criteria:**
- ✅ All three file tools (read, write, glob) function correctly
- ✅ Tools work from any working directory
- ✅ Path validation prevents directory traversal
- ✅ Tool registry manages tools correctly
- ✅ OpenAI schema generation works
- ✅ All unit tests pass with >= 90% coverage
- ✅ No absolute path dependencies

**If validation fails:** Debug before Sprint 3. Common issues:
- Tools have hardcoded paths
- Path validation not strict enough
- Relative path handling incorrect
- Missing async/await

---

## Sprint 3: Docker Sandbox & Shell Tool

**Goal:** Implement Docker-based command sandboxing and the shell tool. End state: A working shell tool that executes commands in ephemeral Docker containers with workspace mounting.

### Tasks

#### Task 3.1: Implement Docker Availability Check
**Description:** Create utility to verify Docker daemon is running and accessible before attempting operations.

**Acceptance Criteria:**
- `fusion/sandbox/docker.py` contains:
  - `check_docker_available() -> tuple[bool, str]`: Returns (is_available, error_message)
  - Attempts to connect to Docker daemon via docker SDK
  - Returns clear error message if unavailable (e.g., "Docker daemon not running. Please start Docker Desktop.")
  - Handles common errors: daemon not running, permission denied, Docker not installed
- Function is fast (< 1 second timeout)

**Validation:**
```python
from fusion.sandbox.docker import check_docker_available

available, msg = check_docker_available()
print(f"Docker available: {available}, Message: {msg}")

# With Docker running: available=True, msg=""
# With Docker stopped: available=False, msg="Docker daemon not running..."
```

**Dependencies:** Task 1.1, 1.2

---

#### Task 3.2: Implement DockerSandbox Class (Basic)
**Description:** Create the core Docker sandbox class for running commands in ephemeral containers.

**Acceptance Criteria:**
- `fusion/sandbox/docker.py` contains `DockerSandbox` class:
  - `__init__(workdir: str, image: str = "python:3.11-slim")`
  - `async run(command: str, timeout: int = 30) -> tuple[str, str, int]`
    - Returns (stdout, stderr, exit_code)
    - Creates ephemeral container
    - Mounts workdir to /workspace (read-write)
    - Executes command via `sh -c`
    - Captures stdout and stderr separately
    - Enforces timeout
    - Auto-removes container after execution
  - Uses docker SDK (`docker.from_env()`)
  - Async implementation using asyncio

**Validation:**
```python
import asyncio
from fusion.sandbox.docker import DockerSandbox
from pathlib import Path
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = DockerSandbox(workdir=tmpdir)

        # Test basic command
        stdout, stderr, code = await sandbox.run("echo 'Hello'")
        assert "Hello" in stdout
        assert code == 0

        # Test error command
        stdout, stderr, code = await sandbox.run("exit 1")
        assert code == 1

        print("DockerSandbox basic tests passed!")

asyncio.run(test())
```

**Dependencies:** Task 3.1

---

#### Task 3.3: Add Timeout Handling to DockerSandbox
**Description:** Implement robust timeout handling for long-running commands.

**Acceptance Criteria:**
- `DockerSandbox.run()` enforces timeout parameter:
  - If command exceeds timeout, container is forcefully stopped
  - Returns partial output captured before timeout
  - exit_code = -1 (indicating timeout/signal)
  - stderr includes timeout message
- Container is always cleaned up, even on timeout
- Uses asyncio.wait_for or similar mechanism

**Validation:**
```python
import asyncio
from fusion.sandbox.docker import DockerSandbox
import tempfile
import time

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = DockerSandbox(workdir=tmpdir)

        # Test timeout
        start = time.time()
        stdout, stderr, code = await sandbox.run("sleep 10", timeout=2)
        duration = time.time() - start

        assert duration < 4  # Should timeout around 2 seconds
        assert code != 0  # Non-zero exit due to timeout
        assert "timeout" in stderr.lower() or code == -1

        print("Timeout test passed!")

asyncio.run(test())
```

**Dependencies:** Task 3.2

---

#### Task 3.4: Add Workspace Mounting Verification
**Description:** Verify workspace is correctly mounted and accessible from within container.

**Acceptance Criteria:**
- Enhance `DockerSandbox` to verify mount:
  - Workdir is mounted at /workspace in container
  - Files written in container appear in host workdir
  - Files in host workdir are accessible in container
  - Mount is read-write (not read-only)
- Add integration test verifying bidirectional access

**Validation:**
```python
import asyncio
from fusion.sandbox.docker import DockerSandbox
from pathlib import Path
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = DockerSandbox(workdir=tmpdir)

        # Create file in host
        Path(tmpdir, "host_file.txt").write_text("From host")

        # Read from container
        stdout, stderr, code = await sandbox.run("cat /workspace/host_file.txt")
        assert "From host" in stdout
        assert code == 0

        # Write from container
        stdout, stderr, code = await sandbox.run(
            "echo 'From container' > /workspace/container_file.txt"
        )
        assert code == 0

        # Verify on host
        content = Path(tmpdir, "container_file.txt").read_text()
        assert "From container" in content

        print("Workspace mounting verified!")

asyncio.run(test())
```

**Dependencies:** Task 3.2

---

#### Task 3.5: Implement Output Streaming for DockerSandbox
**Description:** Add real-time output streaming support to show command progress.

**Acceptance Criteria:**
- `DockerSandbox.run()` accepts optional `stream_callback`:
  - `stream_callback: Optional[Callable[[str], None]] = None`
  - Callback is called with each chunk of output as it's received
  - Both stdout and stderr are streamed
  - Final return value still includes complete output
- Implementation uses Docker SDK's streaming capabilities
- Callback is optional; if None, output is just buffered

**Validation:**
```python
import asyncio
from fusion.sandbox.docker import DockerSandbox
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = DockerSandbox(workdir=tmpdir)

        chunks = []
        def callback(chunk: str):
            chunks.append(chunk)

        stdout, stderr, code = await sandbox.run(
            "echo 'Line 1'; echo 'Line 2'; echo 'Line 3'",
            stream_callback=callback
        )

        assert len(chunks) > 0  # Got streaming chunks
        assert "Line 1" in stdout
        assert "Line 3" in stdout

        print(f"Streaming test passed! Received {len(chunks)} chunks")

asyncio.run(test())
```

**Dependencies:** Task 3.2

---

#### Task 3.6: Implement ShellTool
**Description:** Create the shell tool that uses DockerSandbox to execute commands.

**Acceptance Criteria:**
- `fusion/tools/shell.py` contains `ShellTool(Tool)`:
  - Name: "shell"
  - Description: "Execute a bash command in a sandboxed Docker container. Use for running code, installing packages, git, and complex file operations."
  - Parameters: `{"command": {"type": "string"}}`
  - `__init__(workdir: str, sandbox: DockerSandbox)`
  - `execute(command: str)` returns formatted output:
    ```
    [Exit code: 0]
    Stdout:
    <stdout content>

    Stderr:
    <stderr content>
    ```
  - On Docker unavailable: returns helpful error message
  - Truncates very long output (keep first/last 2000 chars)
  - Includes exit code in output

**Validation:**
```python
import asyncio
from fusion.tools.shell import ShellTool
from fusion.sandbox.docker import DockerSandbox
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        sandbox = DockerSandbox(workdir=tmpdir)
        tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

        # Test basic command
        result = await tool.execute(command="echo 'Hello from Docker'")
        assert "Hello from Docker" in result
        assert "Exit code: 0" in result or "exit code: 0" in result.lower()

        # Test error command
        result = await tool.execute(command="nonexistent_command")
        assert "exit code: 1" in result.lower() or "exit" in result.lower()

        print("ShellTool tests passed!")

asyncio.run(test())
```

**Dependencies:** Task 3.2, 3.3, 2.1

---

#### Task 3.7: Create Unit Tests for Docker Sandbox
**Description:** Comprehensive unit tests for DockerSandbox covering various scenarios.

**Acceptance Criteria:**
- `tests/test_sandbox/test_docker.py` with tests for:
  - Basic command execution (success)
  - Command with error (non-zero exit)
  - Timeout handling
  - Workspace file access (read/write)
  - Container cleanup (verify no orphaned containers)
  - Output streaming (if callback provided)
  - Long output handling
  - Special characters in commands
  - Multi-line commands
- Tests use temporary directories
- Tests clean up containers even on failure
- Minimum 85% code coverage

**Validation:**
```bash
pytest tests/test_sandbox/ -v --cov=fusion.sandbox --cov-report=term-missing
# Expect: all tests pass, coverage >= 85%

# Verify no orphaned containers
docker ps -a | grep python:3.11-slim
# Should show no test containers
```

**Dependencies:** Task 3.2, 3.3, 3.4, 3.5

---

#### Task 3.8: Create Unit Tests for ShellTool
**Description:** Unit tests for ShellTool covering integration with DockerSandbox.

**Acceptance Criteria:**
- `tests/test_tools/test_shell.py` with tests for:
  - Basic command execution
  - Command with arguments
  - Multi-line command
  - Error handling (command fails)
  - Output formatting (exit code, stdout, stderr)
  - Docker unavailable scenario (mocked)
  - Long output truncation
- Uses mock DockerSandbox for some tests to avoid Docker dependency
- Some tests use real DockerSandbox for integration testing
- Minimum 90% code coverage

**Validation:**
```bash
pytest tests/test_tools/test_shell.py -v --cov=fusion.tools.shell --cov-report=term-missing
# Expect: all tests pass, coverage >= 90%
```

**Dependencies:** Task 3.6

---

### Sprint 3 Validation

**Objective:** Verify Docker sandbox and shell tool work correctly from any directory and with proper isolation.

**Pre-requisite:** Docker daemon must be running for these tests.

**Test Steps:**

1. **Docker Availability Check:**
   ```bash
   python -c "
   from fusion.sandbox.docker import check_docker_available

   available, msg = check_docker_available()
   print(f'Docker available: {available}')
   print(f'Message: {msg}')
   assert available, 'Docker must be running for Sprint 3 validation'
   print('✓ Docker daemon is available')
   "
   ```

2. **DockerSandbox Basic Test (from any directory):**
   ```bash
   cd /tmp
   mkdir sandbox-test
   cd sandbox-test

   python << 'EOF'
   import asyncio
   import sys
   from pathlib import Path
   sys.path.insert(0, '/path/to/fusion')

   from fusion.sandbox.docker import DockerSandbox

   async def test():
       workdir = str(Path.cwd())
       sandbox = DockerSandbox(workdir=workdir)

       # Test basic command
       stdout, stderr, code = await sandbox.run("echo 'Hello from Docker'")
       assert "Hello from Docker" in stdout
       assert code == 0
       print("✓ Basic command execution works")

       # Test workspace access
       Path("test_file.txt").write_text("test content")
       stdout, stderr, code = await sandbox.run("cat /workspace/test_file.txt")
       assert "test content" in stdout
       print("✓ Workspace mounting works")

       # Test timeout
       import time
       start = time.time()
       stdout, stderr, code = await sandbox.run("sleep 10", timeout=2)
       duration = time.time() - start
       assert duration < 4
       print("✓ Timeout handling works")

       print("\n✓ All Docker sandbox tests passed!")

   asyncio.run(test())
   EOF
   ```

3. **ShellTool Integration Test:**
   ```bash
   python << 'EOF'
   import asyncio
   from fusion.tools.shell import ShellTool
   from fusion.sandbox.docker import DockerSandbox
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())
       sandbox = DockerSandbox(workdir=workdir)
       shell = ShellTool(workdir=workdir, sandbox=sandbox)

       # Test shell tool
       result = await shell.execute(command="echo 'ShellTool test' && ls /workspace")
       assert "ShellTool test" in result
       assert "exit code: 0" in result.lower() or "Exit code: 0" in result
       print("✓ ShellTool works")

       print("\n✓ All shell tool tests passed!")

   asyncio.run(test())
   EOF
   ```

4. **Container Cleanup Test:**
   ```bash
   # Before test
   BEFORE=$(docker ps -a | grep python:3.11-slim | wc -l)

   # Run some commands
   python << 'EOF'
   import asyncio
   from fusion.sandbox.docker import DockerSandbox
   from pathlib import Path

   async def test():
       sandbox = DockerSandbox(workdir=str(Path.cwd()))
       for i in range(5):
           await sandbox.run(f"echo test{i}")
       print("Commands executed")

   asyncio.run(test())
   EOF

   # After test - wait a bit for cleanup
   sleep 2
   AFTER=$(docker ps -a | grep python:3.11-slim | wc -l)

   if [ "$AFTER" -le "$BEFORE" ]; then
       echo "✓ Containers cleaned up properly"
   else
       echo "✗ Container cleanup may have failed ($BEFORE before, $AFTER after)"
   fi
   ```

5. **Unit Tests:**
   ```bash
   cd /path/to/fusion
   pytest tests/test_sandbox/ tests/test_tools/test_shell.py -v --cov=fusion.sandbox --cov=fusion.tools.shell --cov-report=term-missing
   # Expect: all tests pass, coverage >= 85%
   ```

**Success Criteria:**
- ✅ Docker availability check works correctly
- ✅ DockerSandbox executes commands successfully
- ✅ Workspace mounting works bidirectionally (host ↔ container)
- ✅ Timeout handling works (commands don't hang)
- ✅ ShellTool integrates with DockerSandbox correctly
- ✅ Containers are cleaned up after execution (no orphans)
- ✅ Works from any directory
- ✅ All unit tests pass with >= 85% coverage

**If validation fails:** Debug before Sprint 4. Common issues:
- Docker daemon not running or not accessible
- Permission issues with Docker socket
- Mount paths incorrect for non-Linux OS
- Container images not pulled (run `docker pull python:3.11-slim`)
- Timeout not enforced properly
- Containers not being removed

---

## Sprint 4: Agent Loop & OpenAI Integration

**Goal:** Implement the core agent loop with OpenAI API integration, streaming, and tool calling. End state: A working agent that can process user input, call tools, and generate responses.

### Tasks

#### Task 4.1: Implement Message History Management
**Description:** Create a class to manage conversation message history with rolling window support.

**Acceptance Criteria:**
- `fusion/agent.py` contains `MessageHistory` class:
  - `__init__(max_turns: int = 10)`
  - `add_user_message(content: str)`
  - `add_assistant_message(content: str, tool_calls: list = None)`
  - `add_tool_results(results: list[dict])`
  - `get_messages() -> list[dict]`: Returns OpenAI-formatted messages
  - `clear()`: Reset history
  - `get_recent_turns(n: int) -> list[dict]`: Get last N turns
  - Implements rolling window (keeps only last max_turns)
- Messages follow OpenAI format:
  ```python
  {"role": "user" | "assistant" | "tool", "content": str, ...}
  ```

**Validation:**
```python
from fusion.agent import MessageHistory

history = MessageHistory(max_turns=3)
history.add_user_message("Hello")
history.add_assistant_message("Hi there!")
history.add_user_message("How are you?")

messages = history.get_messages()
assert len(messages) == 2  # 2 turns (4 messages total)
assert messages[0]["role"] == "user"
assert messages[0]["content"] == "Hello"

# Test rolling window
history.add_user_message("Turn 2")
history.add_assistant_message("Response 2")
history.add_user_message("Turn 3")
history.add_assistant_message("Response 3")
history.add_user_message("Turn 4")  # Should evict first turn

messages = history.get_messages()
assert "Hello" not in str(messages)  # First turn evicted
assert len([m for m in messages if m["role"] == "user"]) <= 3
```

**Dependencies:** Task 1.1

---

#### Task 4.2: Implement OpenAI API Client Wrapper
**Description:** Create a wrapper for OpenAI API calls with error handling and retry logic.

**Acceptance Criteria:**
- `fusion/agent.py` contains `OpenAIClient` class:
  - `__init__(api_key: str, model: str = "gpt-4")`
  - `async create_completion(messages: list, tools: list = None, stream: bool = False)`:
    - Calls OpenAI chat completion API
    - Handles streaming and non-streaming responses
    - Includes tools in function calling format if provided
    - Returns response object or stream iterator
  - Error handling:
    - API key invalid (clear error message)
    - Rate limit exceeded (retry with exponential backoff)
    - Model not found (clear error)
    - Network errors (retry up to 3 times)
  - Validates API key on initialization

**Validation:**
```python
import asyncio
from fusion.agent import OpenAIClient
import os

async def test():
    client = OpenAIClient(
        api_key=os.getenv("OPENAI_API_KEY"),
        model="gpt-4"
    )

    messages = [{"role": "user", "content": "Say 'test' and nothing else"}]
    response = await client.create_completion(messages, stream=False)

    assert response.choices[0].message.content is not None
    print(f"Response: {response.choices[0].message.content}")

asyncio.run(test())
```

**Dependencies:** Task 1.1, 1.2

---

#### Task 4.3: Implement Streaming Response Handler
**Description:** Create a handler to process streaming responses from OpenAI API, accumulating both text and tool calls.

**Acceptance Criteria:**
- `fusion/agent.py` contains `StreamHandler` class:
  - `async process_stream(response_stream, output_callback=None)`:
    - Iterates through streaming chunks
    - Accumulates text content
    - Accumulates tool calls (handles partial JSON arguments)
    - Calls output_callback with text chunks as they arrive (for real-time display)
    - Returns tuple: (complete_text, tool_calls_list, finish_reason)
  - Tool calls format:
    ```python
    {
        "id": "call_abc123",
        "name": "tool_name",
        "arguments": "{...}"  # Complete JSON string
    }
    ```
  - Handles edge cases:
    - Multiple tool calls in one response
    - Text content and tool calls in same response
    - Partial chunks splitting JSON arguments

**Validation:**
```python
import asyncio
from fusion.agent import OpenAIClient, StreamHandler
import os

async def test():
    client = OpenAIClient(api_key=os.getenv("OPENAI_API_KEY"))

    messages = [{"role": "user", "content": "Count to 5"}]
    stream = await client.create_completion(messages, stream=True)

    chunks_received = []
    def callback(chunk):
        chunks_received.append(chunk)
        print(chunk, end="", flush=True)

    handler = StreamHandler()
    text, tool_calls, finish = await handler.process_stream(stream, callback)

    assert len(text) > 0
    assert len(chunks_received) > 0  # Got streaming chunks
    print(f"\n\nFinal: {len(chunks_received)} chunks, {len(text)} chars")

asyncio.run(test())
```

**Dependencies:** Task 4.2

---

#### Task 4.4: Implement Tool Execution Coordinator
**Description:** Create a coordinator to execute tool calls and format results for OpenAI.

**Acceptance Criteria:**
- `fusion/agent.py` contains `ToolExecutor` class:
  - `__init__(tool_registry: ToolRegistry)`
  - `async execute_tool_calls(tool_calls: list) -> list[dict]`:
    - Iterates through tool calls
    - Looks up tool in registry
    - Parses JSON arguments
    - Executes tool asynchronously
    - Handles errors gracefully (returns error as tool result)
    - Truncates long outputs (> 5000 chars: keep first/last 2000)
    - Returns results in OpenAI format:
      ```python
      {
          "role": "tool",
          "tool_call_id": "call_abc123",
          "content": "tool output or error message"
      }
      ```
  - Executes multiple tool calls in parallel when possible
  - Logs tool execution (tool name, execution time, success/failure)

**Validation:**
```python
import asyncio
from fusion.agent import ToolExecutor
from fusion.tools.base import ToolRegistry
from fusion.tools.glob import GlobTool
import tempfile
import json

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = ToolRegistry()
        registry.register(GlobTool(workdir=tmpdir))

        executor = ToolExecutor(registry)

        tool_calls = [
            {
                "id": "call_1",
                "name": "glob",
                "arguments": json.dumps({"pattern": "*.txt"})
            }
        ]

        results = await executor.execute_tool_calls(tool_calls)

        assert len(results) == 1
        assert results[0]["role"] == "tool"
        assert results[0]["tool_call_id"] == "call_1"
        print(f"Tool result: {results[0]['content']}")

asyncio.run(test())
```

**Dependencies:** Task 2.2, 4.1

---

#### Task 4.5: Implement Core Agent Loop
**Description:** Create the main agent loop that orchestrates user input, LLM calls, tool execution, and response generation.

**Acceptance Criteria:**
- `fusion/agent.py` contains `Agent` class:
  - `__init__(workdir: str, model: str, api_key: str, tools: list[Tool])`
  - `async run_turn(user_input: str, output_callback=None) -> str`:
    - Adds user message to history
    - Calls OpenAI with messages + tools
    - Processes streaming response
    - If tool calls: executes tools, adds results to history, loops back to LLM
    - If no tool calls: returns final response
    - Maximum 10 tool call iterations per turn (prevents infinite loops)
    - Calls output_callback with streamed text for real-time display
    - Returns final assistant response
  - Handles errors at each stage:
    - OpenAI API errors
    - Tool execution errors
    - JSON parsing errors
  - Logs each iteration (for debugging)

**Validation:**
```python
import asyncio
from fusion.agent import Agent
from fusion.tools.read_file import ReadFileTool
from fusion.tools.write_file import WriteFileTool
from fusion.tools.glob import GlobTool
from pathlib import Path
import tempfile
import os

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Setup
        tools = [
            ReadFileTool(workdir=tmpdir),
            WriteFileTool(workdir=tmpdir),
            GlobTool(workdir=tmpdir)
        ]

        agent = Agent(
            workdir=tmpdir,
            model="gpt-4",
            api_key=os.getenv("OPENAI_API_KEY"),
            tools=tools
        )

        # Test: Ask agent to create a file
        response = await agent.run_turn(
            "Create a file called hello.txt with the content 'Hello, World!'"
        )

        print(f"Agent response: {response}")

        # Verify file was created
        assert Path(tmpdir, "hello.txt").exists()
        assert "Hello, World!" in Path(tmpdir, "hello.txt").read_text()

        print("Agent loop test passed!")

asyncio.run(test())
```

**Dependencies:** Task 4.1, 4.2, 4.3, 4.4

---

#### Task 4.6: Add System Prompt to Agent
**Description:** Implement system prompt loading and injection into every conversation.

**Acceptance Criteria:**
- Agent includes system prompt from specification:
  ```
  You are Fusion, an agentic coding assistant running in a terminal.

  You have access to the following tools:
  - shell: Execute bash commands in a sandboxed Docker container...
  - read_file: Read file contents from the workspace
  - write_file: Write/overwrite files in the workspace
  - glob: Find files matching a pattern

  Guidelines:
  1. Always use tools to interact with the filesystem...
  ...
  ```
- System prompt is always first message in context
- System prompt includes current workdir path
- System prompt dynamically lists available tools
- Can be customized via config or parameter

**Validation:**
```python
from fusion.agent import Agent

agent = Agent(workdir="/test", model="gpt-4", api_key="test", tools=[])
messages = agent.get_current_messages()

assert messages[0]["role"] == "system"
assert "Fusion" in messages[0]["content"]
assert "workspace" in messages[0]["content"].lower()
assert "/test" in messages[0]["content"] or "workspace" in messages[0]["content"]
```

**Dependencies:** Task 4.5

---

#### Task 4.7: Implement Agent Error Recovery
**Description:** Add robust error handling and recovery mechanisms to the agent loop.

**Acceptance Criteria:**
- Agent handles and recovers from:
  - OpenAI API errors (rate limit, timeout, invalid response)
  - Tool execution failures
  - JSON parsing errors in tool arguments
  - Infinite tool call loops (max iteration limit)
  - Network interruptions
- Error messages are user-friendly and actionable
- Errors don't crash the agent; it returns error message to user
- Agent state remains consistent after errors
- Logs detailed errors for debugging

**Validation:**
```python
import asyncio
from fusion.agent import Agent
import tempfile

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        agent = Agent(
            workdir=tmpdir,
            model="gpt-4",
            api_key="invalid_key_12345",
            tools=[]
        )

        # Should handle invalid API key gracefully
        response = await agent.run_turn("Hello")

        assert "error" in response.lower() or "invalid" in response.lower()
        assert "API key" in response or "authentication" in response.lower()

        print("Error handling test passed!")

asyncio.run(test())
```

**Dependencies:** Task 4.5

---

#### Task 4.8: Create Integration Tests for Agent Loop
**Description:** End-to-end tests for the complete agent loop with real OpenAI API calls.

**Acceptance Criteria:**
- `tests/test_agent.py` with tests for:
  - Simple conversation (no tools)
  - Tool usage (single tool call)
  - Multi-tool workflow (agent uses multiple tools in sequence)
  - Error handling (tool failure, recovery)
  - Streaming output (verify callback is called)
  - Message history management (rolling window)
  - System prompt injection
- Tests require OPENAI_API_KEY in environment
- Tests skip if API key not available (use pytest.skipif)
- Minimum 80% code coverage

**Validation:**
```bash
export OPENAI_API_KEY="sk-..."
pytest tests/test_agent.py -v --cov=fusion.agent --cov-report=term-missing
# Expect: tests pass (or skip if no API key), coverage >= 80%
```

**Dependencies:** Task 4.5, 4.6, 4.7

---

### Sprint 4 Validation

**Objective:** Verify the agent loop works with real OpenAI API and can execute tools correctly.

**Pre-requisite:**
- Set `OPENAI_API_KEY` environment variable
- Docker daemon running

**Key Tests:**
1. **Agent with real API (simple conversation):**
   ```bash
   export OPENAI_API_KEY="sk-..."
   cd /tmp/agent-test
   python << 'EOF'
   import asyncio, os, sys
   sys.path.insert(0, '/path/to/fusion')
   from fusion.agent import Agent
   from pathlib import Path

   async def test():
       agent = Agent(workdir=str(Path.cwd()), model="gpt-4", api_key=os.getenv("OPENAI_API_KEY"), tools=[])
       response = await agent.run_turn("Say hello in exactly 5 words")
       assert len(response) > 0
       print(f"Agent response: {response}")
       print("✓ Agent loop works")

   asyncio.run(test())
   EOF
   ```

2. **Agent with tool execution:**
   ```bash
   # Test agent can call file tools
   python << 'EOF'
   import asyncio, os, sys
   sys.path.insert(0, '/path/to/fusion')
   from fusion.agent import Agent
   from fusion.tools.write_file import WriteFileTool
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())
       agent = Agent(
           workdir=workdir,
           model="gpt-4",
           api_key=os.getenv("OPENAI_API_KEY"),
           tools=[WriteFileTool(workdir=workdir)]
       )
       response = await agent.run_turn("Create a file called test.txt with content 'Agent test'")
       assert Path("test.txt").exists()
       print("✓ Agent can execute tools")

   asyncio.run(test())
   EOF
   ```

3. **Run integration tests:**
   ```bash
   cd /path/to/fusion
   pytest tests/test_agent.py -v
   ```

**Success Criteria:**
- ✅ Agent responds to user input via OpenAI API
- ✅ Agent can execute tools and continue conversation
- ✅ Streaming works (if tested)
- ✅ Message history is maintained correctly
- ✅ System prompt is included
- ✅ Error handling works (invalid API key, tool failures)
- ✅ Works from any directory

---

## Sprint 5: Session Management & Persistence

**Goal:** Implement session persistence with chat.md, summary.md, and context management. End state: Sessions are saved to disk and can be resumed with full context.

### Tasks

#### Task 5.1: Implement Session Storage Structure
**Description:** Create session storage manager that handles .fusion directory structure.

**Acceptance Criteria:**
- `fusion/session.py` contains `SessionStorage` class:
  - `__init__(workdir: str, session_id: str = None)`
  - Auto-generates UUID if session_id is None
  - Creates directory structure:
    ```
    <workdir>/.fusion/sessions/<session_id>/
    ├── chat.md
    ├── summary.md
    ├── scratch.md (optional)
    └── logs/ (optional)
    ```
  - Properties:
    - `session_id: str`
    - `session_dir: Path`
    - `chat_file: Path`
    - `summary_file: Path`
  - Methods:
    - `ensure_directories()`: Creates .fusion structure if not exists
    - `exists() -> bool`: Checks if session already exists
    - `list_sessions() -> list[str]`: Lists all session IDs in workdir

**Validation:**
```python
from fusion.session import SessionStorage
from pathlib import Path
import tempfile

with tempfile.TemporaryDirectory() as tmpdir:
    storage = SessionStorage(workdir=tmpdir)
    storage.ensure_directories()

    # Check structure
    assert storage.session_dir.exists()
    assert storage.session_dir.parent.parent.name == ".fusion"
    assert len(storage.session_id) > 0  # UUID generated

    # List sessions
    sessions = storage.list_sessions()
    assert storage.session_id in sessions

    print(f"Session created: {storage.session_id}")
```

**Dependencies:** Task 1.1

---

#### Task 5.2: Implement Chat History Writer
**Description:** Create functionality to append turns to chat.md in the specified markdown format.

**Acceptance Criteria:**
- Add to `SessionStorage`:
  - `append_turn(turn_number: int, user_input: str, assistant_response: str, tool_calls: list = None)`:
    - Appends turn to chat.md
    - Format matches specification:
      ```markdown
      ## Turn {N} — {timestamp}

      **User:**
      {user message}

      **Assistant:**
      {assistant response}

      **Tools:**
      - `tool_name`: `input` → exit 0 (N lines)
      ...
      ```
    - Timestamps in ISO 8601 format
    - Creates chat.md with header on first turn
    - Appends to existing file for subsequent turns
    - Handles empty tool calls list
  - Tool calls are summarized (name, truncated input, exit code, line count)

**Validation:**
```python
from fusion.session import SessionStorage
import tempfile

with tempfile.TemporaryDirectory() as tmpdir:
    storage = SessionStorage(workdir=tmpdir)
    storage.ensure_directories()

    # Append first turn
    storage.append_turn(
        turn_number=1,
        user_input="Hello!",
        assistant_response="Hi there!",
        tool_calls=[]
    )

    # Read and verify
    content = storage.chat_file.read_text()
    assert "Turn 1" in content
    assert "Hello!" in content
    assert "Hi there!" in content

    # Append second turn with tools
    storage.append_turn(
        turn_number=2,
        user_input="List files",
        assistant_response="Here are the files",
        tool_calls=[{"name": "glob", "input": "*.txt", "output": "file1.txt\nfile2.txt", "exit_code": 0}]
    )

    content = storage.chat_file.read_text()
    assert "Turn 2" in content
    assert "glob" in content

    print("Chat history writing verified!")
```

**Dependencies:** Task 5.1

---

#### Task 5.3: Implement Summary Generation
**Description:** Create functionality to generate and update session summaries using LLM.

**Acceptance Criteria:**
- Add to `fusion/session.py` `SummaryGenerator` class:
  - `__init__(openai_client: OpenAIClient)`
  - `async generate_summary(existing_summary: str, user_input: str, assistant_response: str, tool_calls: list) -> str`:
    - Uses LLM to generate/update summary
    - Follows prompt template from specification
    - Returns summary text (max 300 words)
    - Handles errors (returns existing summary on failure)
  - Summary prompt template:
    ```
    Based on the conversation so far, update this session summary. Keep it concise (max 300 words).

    Current summary:
    {existing_summary or "No summary yet."}

    Latest turn:
    User: {user_input}
    Assistant: {assistant_response}
    Tools used: {tool_names_and_outcomes}

    Write an updated summary covering:
    1. Main goal/task
    2. Key decisions made
    3. Important files created/modified
    4. Current progress
    5. Immediate next steps (if any)

    Output only the summary, no preamble.
    ```

**Validation:**
```python
import asyncio
from fusion.session import SummaryGenerator
from fusion.agent import OpenAIClient
import os

async def test():
    client = OpenAIClient(api_key=os.getenv("OPENAI_API_KEY"))
    generator = SummaryGenerator(client)

    summary = await generator.generate_summary(
        existing_summary="",
        user_input="Create a Python script that prints hello world",
        assistant_response="I'll create that script for you.",
        tool_calls=[{"name": "write_file", "success": True}]
    )

    assert len(summary) > 0
    assert len(summary.split()) <= 350  # Roughly 300 words + buffer
    print(f"Generated summary ({len(summary.split())} words):\n{summary}")

asyncio.run(test())
```

**Dependencies:** Task 4.2, 5.1

---

#### Task 5.4: Implement Summary File Management
**Description:** Add methods to read and write summary.md file.

**Acceptance Criteria:**
- Add to `SessionStorage`:
  - `read_summary() -> str`: Reads summary.md, returns empty string if doesn't exist
  - `write_summary(content: str)`: Writes summary.md, overwrites existing
  - Handles file not found gracefully
  - Ensures proper formatting (optional: add timestamp header)

**Validation:**
```python
from fusion.session import SessionStorage
import tempfile

with tempfile.TemporaryDirectory() as tmpdir:
    storage = SessionStorage(workdir=tmpdir)
    storage.ensure_directories()

    # Write and read summary
    test_summary = "This is a test summary with goals and progress."
    storage.write_summary(test_summary)

    read_back = storage.read_summary()
    assert read_back == test_summary

    # Read non-existent (new session)
    storage2 = SessionStorage(workdir=tmpdir)  # New session
    storage2.ensure_directories()
    empty_summary = storage2.read_summary()
    assert empty_summary == ""

    print("Summary file management verified!")
```

**Dependencies:** Task 5.1

---

#### Task 5.5: Integrate Session Persistence into Agent
**Description:** Modify Agent class to persist turns and summaries automatically.

**Acceptance Criteria:**
- Enhance `Agent` class:
  - `__init__` accepts `session_storage: SessionStorage`
  - After each turn:
    - Appends turn to chat.md via `session_storage.append_turn()`
    - Generates and saves updated summary via `SummaryGenerator`
  - `get_context_for_turn() -> list[dict]`:
    - Loads summary from disk
    - Adds summary as initial context message
    - Adds recent turns from in-memory history
    - Returns complete message list for LLM
  - Turn counter tracks turn numbers
  - Errors in persistence are logged but don't block agent

**Validation:**
```python
import asyncio
from fusion.agent import Agent
from fusion.session import SessionStorage, SummaryGenerator
from fusion.agent import OpenAIClient
from pathlib import Path
import tempfile
import os

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        storage = SessionStorage(workdir=tmpdir)
        storage.ensure_directories()

        client = OpenAIClient(api_key=os.getenv("OPENAI_API_KEY"))

        agent = Agent(
            workdir=tmpdir,
            model="gpt-4",
            api_key=os.getenv("OPENAI_API_KEY"),
            tools=[],
            session_storage=storage
        )

        # Run a turn
        response = await agent.run_turn("What is 2+2?")

        # Verify persistence
        assert storage.chat_file.exists()
        chat_content = storage.chat_file.read_text()
        assert "2+2" in chat_content

        assert storage.summary_file.exists()
        summary_content = storage.summary_file.read_text()
        assert len(summary_content) > 0

        print("Session persistence integration verified!")

asyncio.run(test())
```

**Dependencies:** Task 4.5, 5.1, 5.2, 5.3, 5.4

---

#### Task 5.6: Implement Session Resume Functionality
**Description:** Add ability to resume existing sessions with context loading.

**Acceptance Criteria:**
- Add to `Agent`:
  - `async resume_session(session_storage: SessionStorage)`:
    - Loads summary.md
    - Optionally hydrates message history with last N turns from chat.md
    - Sets up agent to continue conversation
  - Session resume loads:
    - Full summary (always)
    - Last 5-10 turns from chat.md (optional, configurable)
  - Parse chat.md to extract turns for hydration
- Add to `SessionStorage`:
  - `get_recent_turns(n: int) -> list[dict]`: Parses chat.md and returns last N turns

**Validation:**
```python
import asyncio
from fusion.agent import Agent
from fusion.session import SessionStorage
import tempfile
import os

async def test():
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create initial session
        storage1 = SessionStorage(workdir=tmpdir, session_id="test-session")
        storage1.ensure_directories()

        agent1 = Agent(
            workdir=tmpdir,
            model="gpt-4",
            api_key=os.getenv("OPENAI_API_KEY"),
            tools=[],
            session_storage=storage1
        )

        await agent1.run_turn("Remember: my favorite color is blue")

        # Resume session
        storage2 = SessionStorage(workdir=tmpdir, session_id="test-session")
        agent2 = Agent(
            workdir=tmpdir,
            model="gpt-4",
            api_key=os.getenv("OPENAI_API_KEY"),
            tools=[],
            session_storage=storage2
        )

        await agent2.resume_session(storage2)
        response = await agent2.run_turn("What is my favorite color?")

        assert "blue" in response.lower()
        print("Session resume verified!")

asyncio.run(test())
```

**Dependencies:** Task 5.5

---

#### Task 5.7: Create Unit Tests for Session Management
**Description:** Comprehensive tests for all session management functionality.

**Acceptance Criteria:**
- `tests/test_session.py` with tests for:
  - Session directory creation
  - Session listing
  - Chat history writing (single turn, multiple turns)
  - Summary generation (requires API key, skip if unavailable)
  - Summary file read/write
  - Turn parsing from chat.md
  - Session resume with context loading
  - Concurrent session access (same workdir, different sessions)
- Tests use temporary directories
- Minimum 85% code coverage

**Validation:**
```bash
export OPENAI_API_KEY="sk-..."
pytest tests/test_session.py -v --cov=fusion.session --cov-report=term-missing
# Expect: tests pass (some skip if no API key), coverage >= 85%
```

**Dependencies:** Task 5.1, 5.2, 5.3, 5.4, 5.5, 5.6

---

### Sprint 5 Validation

**Objective:** Verify session persistence works from any directory and sessions can be resumed with context.

**Pre-requisite:** OPENAI_API_KEY set

**Key Tests:**
1. **Session creation and persistence:**
   ```bash
   cd /tmp/session-test
   export OPENAI_API_KEY="sk-..."

   python << 'EOF'
   import asyncio, os, sys
   sys.path.insert(0, '/path/to/fusion')
   from fusion.agent import Agent
   from fusion.session import SessionStorage
   from fusion.tools.write_file import WriteFileTool
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())
       storage = SessionStorage(workdir=workdir)
       storage.ensure_directories()

       agent = Agent(
           workdir=workdir,
           model="gpt-4",
           api_key=os.getenv("OPENAI_API_KEY"),
           tools=[WriteFileTool(workdir=workdir)],
           session_storage=storage
       )

       await agent.run_turn("Remember: my favorite language is Python")

       # Verify files created
       assert storage.chat_file.exists()
       assert storage.summary_file.exists()
       chat_content = storage.chat_file.read_text()
       assert "Python" in chat_content
       print(f"✓ Session persisted (ID: {storage.session_id})")

   asyncio.run(test())
   EOF
   ```

2. **Session resume:**
   ```bash
   # Get session ID from previous test
   SESSION_ID=$(ls .fusion/sessions/)

   python << 'EOF'
   import asyncio, os, sys
   sys.path.insert(0, '/path/to/fusion')
   from fusion.agent import Agent
   from fusion.session import SessionStorage
   from pathlib import Path

   async def test():
       workdir = str(Path.cwd())
       session_id = os.listdir(Path(workdir) / ".fusion/sessions")[0]

       storage = SessionStorage(workdir=workdir, session_id=session_id)
       agent = Agent(
           workdir=workdir,
           model="gpt-4",
           api_key=os.getenv("OPENAI_API_KEY"),
           tools=[],
           session_storage=storage
       )

       await agent.resume_session(storage)
       response = await agent.run_turn("What is my favorite language?")

       assert "python" in response.lower()
       print("✓ Session resumed with context")

   asyncio.run(test())
   EOF
   ```

3. **Unit tests:**
   ```bash
   cd /path/to/fusion
   pytest tests/test_session.py -v
   ```

**Success Criteria:**
- ✅ Sessions are created in .fusion/sessions/
- ✅ chat.md is written with proper format
- ✅ summary.md is generated and updated
- ✅ Sessions can be resumed with context preserved
- ✅ Works from any directory
- ✅ Multiple sessions can coexist
- ✅ All unit tests pass

---

## Sprint 6: CLI Interface, Integration & Polish

**Goal:** Build the complete CLI interface with interactive chat, streaming output, and proper error handling. End state: A fully functional CLI tool ready for use.

### Tasks

#### Task 6.1: Implement CLI Argument Parsing
**Description:** Create command-line interface with argument parsing for all configuration options.

**Acceptance Criteria:**
- `agent.py` (CLI entry point) includes:
  - Argument parser with options:
    - `--workdir PATH`: Working directory (default: current directory)
    - `--session UUID`: Resume existing session (default: create new)
    - `--model NAME`: OpenAI model (default: from env or gpt-4)
    - `--timeout SECONDS`: Command timeout (default: 30)
    - `--version`: Show version and exit
    - `--help`: Show help and exit
  - Validates arguments:
    - workdir exists and is accessible
    - session UUID format (if provided)
    - timeout is positive integer
  - Loads environment variables:
    - OPENAI_API_KEY (required)
    - FUSION_MODEL (optional)
    - FUSION_TIMEOUT (optional)
  - Clear error messages for invalid arguments

**Validation:**
```bash
python agent.py --help
# Should show help message with all options

python agent.py --version
# Should show version

python agent.py --workdir /nonexistent
# Should show error: "Directory /nonexistent does not exist"

python agent.py --workdir ./test --timeout -1
# Should show error: "Timeout must be positive"
```

**Dependencies:** Task 1.1

---

#### Task 6.2: Implement Interactive Input Loop
**Description:** Create interactive terminal input loop with proper signal handling.

**Acceptance Criteria:**
- `agent.py` contains interactive loop:
  - Shows prompt: `> ` (or customizable prompt)
  - Reads user input from stdin using `input()` or async equivalent
  - Handles multi-line input (if user ends with `\`)
  - Handles empty input (ignore, re-prompt)
  - Handles Ctrl+C (SIGINT): graceful shutdown with goodbye message
  - Handles Ctrl+D (EOF): graceful shutdown
  - Clears input buffer on errors
- Loop continues until:
  - User sends EOF (Ctrl+D)
  - User sends SIGINT (Ctrl+C)
  - Fatal error occurs (after showing error message)

**Validation:**
```bash
# Manual test
python agent.py --workdir ./test
# Should show prompt >
# Type "hello" -> should process input
# Press Ctrl+C -> should exit gracefully
```

**Dependencies:** Task 6.1

---

#### Task 6.3: Implement Streaming Output Display
**Description:** Add real-time streaming output display to terminal as agent generates responses.

**Acceptance Criteria:**
- Agent responses are streamed to terminal character-by-character (or chunk-by-chunk)
- No buffering delays (output appears immediately as tokens arrive)
- Uses agent's output_callback mechanism
- Optional: Use Rich library for:
  - Markdown rendering (bold, italic, code blocks)
  - Syntax highlighting for code
  - Progress indicators during tool execution
- Fallback to plain text if Rich not available/desired
- Tool execution shows:
  - `[Running: tool_name]` before execution
  - `[Done: tool_name]` after execution (with exit code)

**Validation:**
```bash
# Manual test
python agent.py --workdir ./test
> Count to 10 slowly

# Should see numbers appear one by one as they're generated
# Should see tool execution indicators if tools are called
```

**Dependencies:** Task 6.2, 4.5

---

#### Task 6.4: Implement Startup Banner and Session Info
**Description:** Show informative banner when CLI starts with session and configuration info.

**Acceptance Criteria:**
- On startup, print banner:
  ```
  Fusion v0.1.0
  ────────────────────────────────────────
  Workdir:    /path/to/project
  Model:      gpt-4
  Session:    abc123-def456-...
  Docker:     ✓ available
  ────────────────────────────────────────
  Type your message or Ctrl+C to exit.

  >
  ```
- Banner includes:
  - Fusion version
  - Working directory (abbreviated if long)
  - Model name
  - Session ID (abbreviated)
  - Docker status (✓ available or ✗ unavailable)
  - Quick usage hint
- Use simple formatting (box drawing characters or plain lines)

**Validation:**
```bash
python agent.py --workdir ./test
# Should show banner with all information before first prompt
```

**Dependencies:** Task 6.1, 6.2

---

#### Task 6.5: Implement Environment Validation on Startup
**Description:** Validate environment (API key, Docker) before starting interactive session.

**Acceptance Criteria:**
- Before entering interactive loop, check:
  - OPENAI_API_KEY is set (required)
  - Docker daemon is available (required for shell tool)
  - Workdir is accessible (required)
  - Session can be created/resumed (required)
- If any check fails:
  - Show clear error message
  - Show how to fix (e.g., "Set OPENAI_API_KEY environment variable")
  - Exit with non-zero code
- If Docker unavailable but not critical (no shell tool registered):
  - Show warning but continue
- Preflight checks are fast (< 2 seconds total)

**Validation:**
```bash
# Test without API key
unset OPENAI_API_KEY
python agent.py --workdir ./test
# Should show error: "OPENAI_API_KEY environment variable not set"
# Should exit with code 1

# Test with Docker stopped
# (stop Docker daemon)
export OPENAI_API_KEY="sk-test"
python agent.py --workdir ./test
# Should show error: "Docker daemon not running. Please start Docker."
# Should exit with code 1
```

**Dependencies:** Task 6.1, 3.1

---

#### Task 6.6: Implement CLI Main Function
**Description:** Create the main CLI entry point that orchestrates all components.

**Acceptance Criteria:**
- `agent.py` contains `async def main()`:
  - Parse arguments
  - Validate environment (API key, Docker)
  - Initialize session storage (create or resume)
  - Initialize tools (shell, read_file, write_file, glob)
  - Initialize agent with all components
  - Show startup banner
  - Enter interactive loop
  - Handle each user input:
    - Run agent turn
    - Stream output to terminal
    - Persist turn to session
    - Show errors if any
  - On exit: show goodbye message, cleanup resources
- `if __name__ == "__main__":` block calls `asyncio.run(main())`
- All resources are properly cleaned up (Docker containers, temp files)

**Validation:**
```bash
python agent.py --workdir ./test
# Full end-to-end manual test:
# 1. Shows banner
# 2. Shows prompt
# 3. Can interact with agent
# 4. Agent uses tools
# 5. Session is persisted
# 6. Ctrl+C exits gracefully
```

**Dependencies:** Task 6.1, 6.2, 6.3, 6.4, 6.5

---

#### Task 6.7: Add Comprehensive Error Handling to CLI
**Description:** Ensure CLI handles all error cases gracefully without crashing.

**Acceptance Criteria:**
- CLI handles and recovers from:
  - Network errors (show message, allow retry)
  - OpenAI API errors (rate limit, auth, etc.)
  - Tool execution errors (show error, continue)
  - Disk full / permission errors (show error, continue if possible)
  - Invalid user input (show error, re-prompt)
  - Keyboard interrupts (graceful exit)
  - Unexpected exceptions (log, show generic error, continue or exit)
- Error messages are user-friendly and actionable
- Errors don't expose sensitive information (API keys, paths outside workdir)
- Critical errors (can't continue) exit gracefully with non-zero code
- Non-critical errors (tool failure, etc.) show message and continue

**Validation:**
```bash
# Test various error scenarios manually:
# 1. Invalid API key -> clear error, exit
# 2. Network disconnection during request -> error message, allow retry
# 3. Tool failure -> error shown, agent continues
# 4. Invalid input -> re-prompt
# All should handle gracefully without crash
```

**Dependencies:** Task 6.6

---

#### Task 6.8: Create End-to-End Integration Tests
**Description:** Comprehensive end-to-end tests simulating real CLI usage.

**Acceptance Criteria:**
- `tests/test_cli.py` with tests for:
  - CLI startup (argument parsing, validation)
  - Single turn interaction (simulated input/output)
  - Multi-turn conversation
  - Tool usage (agent creates/reads files)
  - Session persistence (verify files created)
  - Session resume (verify context loaded)
  - Error handling (invalid API key, Docker unavailable)
  - Graceful shutdown
- Tests use subprocess or direct main() calls with mocked stdin/stdout
- Tests use temporary directories
- Tests require OPENAI_API_KEY (skip if unavailable)
- Minimum 70% code coverage for CLI code

**Validation:**
```bash
export OPENAI_API_KEY="sk-..."
pytest tests/test_cli.py -v --cov=agent --cov-report=term-missing
# Expect: tests pass (some skip if no API key), coverage >= 70%
```

**Dependencies:** Task 6.6, 6.7

---

#### Task 6.9: Write User Documentation
**Description:** Create comprehensive user documentation with examples and troubleshooting.

**Acceptance Criteria:**
- `README.md` includes:
  - Project overview and goals
  - Features list
  - Prerequisites (Python 3.11+, Docker)
  - Installation instructions (step-by-step)
  - Quick start guide with example session
  - Configuration (environment variables, CLI arguments)
  - Architecture overview with diagram
  - Session management explanation
  - Troubleshooting section (common errors and fixes)
  - Contributing guide (if applicable)
  - License
- `docs/EXAMPLES.md` with:
  - Common usage patterns
  - Example conversations showing tool usage
  - Tips and best practices
- All examples are tested and working
- Screenshots or terminal recordings (optional but recommended)

**Validation:**
- Follow installation steps in README on fresh system
- Run all examples from EXAMPLES.md
- Verify all steps work without errors

**Dependencies:** Task 6.6

---

#### Task 6.10: Implement Logging and Debug Mode
**Description:** Add structured logging for debugging and troubleshooting.

**Acceptance Criteria:**
- Add logging throughout application:
  - Agent decisions (tool calls, iterations)
  - Tool execution (command, duration, exit code)
  - OpenAI API calls (model, tokens, latency)
  - Session operations (save, load)
  - Errors and warnings
- Logging levels: DEBUG, INFO, WARNING, ERROR
- Add CLI argument: `--debug` enables DEBUG level logging
- Log to file: `<workdir>/.fusion/sessions/<session_id>/debug.log`
- Log format includes timestamp, level, module, message
- Sensitive data (API keys, file contents) is redacted in logs

**Validation:**
```bash
python agent.py --workdir ./test --debug
# Should create debug.log file
# Log should contain detailed information about each operation

cat ./test/.fusion/sessions/*/debug.log
# Should show structured logs with timestamps
```

**Dependencies:** Task 6.6

---

#### Task 6.11: Create Installation Package
**Description:** Make Fusion installable as a Python package with CLI entry point.

**Acceptance Criteria:**
- Update `pyproject.toml`:
  - Add `[project.scripts]` section:
    ```toml
    [project.scripts]
    fusion = "fusion.cli:main"
    ```
  - Includes all dependencies
  - Includes project metadata (version, description, author, license, etc.)
- Create `fusion/cli.py`: Entry point that imports and runs agent.py main()
- Can be installed with `pip install -e .` (editable mode)
- After install, `fusion` command is available globally
- Package can be built with `python -m build`

**Validation:**
```bash
# Install
pip install -e .

# Test command
fusion --version
# Should show version

fusion --help
# Should show help

# Run
fusion --workdir ./test
# Should work same as python agent.py
```

**Dependencies:** Task 6.6

---

#### Task 6.12: Add Version Command and Metadata
**Description:** Implement version tracking and display.

**Acceptance Criteria:**
- Create `fusion/__version__.py`:
  ```python
  __version__ = "0.1.0"
  ```
- Import version in `fusion/__init__.py` and expose
- CLI `--version` shows:
  ```
  Fusion v0.1.0
  Python: 3.11.6
  OpenAI: 1.x.x
  Docker: 24.x.x
  ```
- Version follows semantic versioning (semver)
- Version is single source of truth (used in pyproject.toml, CLI, docs)

**Validation:**
```bash
fusion --version
# Should show version and dependencies

python -c "import fusion; print(fusion.__version__)"
# Should print version
```

**Dependencies:** Task 6.11

---

### Sprint 6 Validation

**Objective:** Verify the complete CLI works end-to-end from any directory.

**Pre-requisite:** OPENAI_API_KEY set, Docker daemon running

**Key Tests:**

1. **CLI Installation:**
   ```bash
   cd /path/to/fusion
   pip install -e .
   fusion --version  # Should show version
   fusion --help     # Should show all options
   ```

2. **End-to-End Interactive Test (from different directory):**
   ```bash
   cd /tmp/test-project && mkdir -p myapp && cd myapp
   export OPENAI_API_KEY="sk-..."

   # Start and test:
   # fusion
   # - Shows banner with workdir, model, session ID, Docker status
   # - Prompts with >
   # - Create a file: "Create hello.py that prints hello world"
   # - Verify file created
   # - Exit with Ctrl+C (graceful)
   # - Check .fusion/sessions/*/chat.md and summary.md exist
   ```

3. **Session Resume:**
   ```bash
   SESSION_ID=$(ls .fusion/sessions/)
   fusion --session $SESSION_ID
   # Ask: "What did we create?" - should remember
   ```

4. **Error Handling:**
   ```bash
   unset OPENAI_API_KEY && fusion  # Error about API key
   export OPENAI_API_KEY="sk-..." && fusion --workdir /nonexistent  # Error about directory
   ```

5. **E2E Tests:**
   ```bash
   pytest tests/test_cli.py -v
   ```

**Success Criteria:**
- ✅ fusion command works from any directory
- ✅ Interactive chat functions correctly
- ✅ Tools are called by agent successfully
- ✅ Sessions persist and can be resumed
- ✅ Errors handled gracefully (API key, Docker, etc.)
- ✅ Ctrl+C exits cleanly
- ✅ All tests pass

**🎉 If all Sprint 6 validations pass, you have a working MVP of Fusion!**

---

## Sprint 7: Testing, Documentation & Release Readiness (Optional/Polish)

**Goal:** Final polish, comprehensive testing, performance optimization, and release preparation. End state: Production-ready tool with complete test coverage and documentation.

### Tasks

#### Task 7.1: Achieve 90%+ Test Coverage
**Description:** Add tests to reach comprehensive coverage across all modules.

**Acceptance Criteria:**
- Overall test coverage >= 90%
- No module < 80% coverage
- Critical paths (agent loop, tool execution) >= 95%
- Add tests for edge cases and error paths
- Add tests for concurrent operations
- All tests are documented and maintainable

**Validation:**
```bash
pytest tests/ -v --cov=fusion --cov-report=html --cov-report=term-missing
# Check coverage report, should be >= 90%
```

**Dependencies:** All previous test tasks

---

#### Task 7.2: Performance Benchmarking and Optimization
**Description:** Benchmark and optimize critical performance paths.

**Acceptance Criteria:**
- Create `tests/benchmarks/` with:
  - Tool execution latency benchmark
  - Agent turn end-to-end latency
  - Session save/load performance
  - Docker container startup overhead
- Identify and document performance bottlenecks
- Optimize critical paths:
  - Docker container reuse (if beneficial)
  - Session file I/O batching
  - Output streaming efficiency
- Document performance characteristics in README

**Validation:**
```bash
pytest tests/benchmarks/ -v
# Should run benchmarks and output timing statistics
```

**Dependencies:** Task 6.6

---

#### Task 7.3: Security Audit and Hardening
**Description:** Conduct security review and implement additional safeguards.

**Acceptance Criteria:**
- Security review covers:
  - Path traversal vulnerabilities (comprehensive testing)
  - Command injection in shell tool (Docker isolation)
  - API key exposure (logs, error messages)
  - Symlink attacks
  - Resource exhaustion (DoS via tools)
- Add security limits:
  - Maximum output size per tool
  - Maximum file size for read/write
  - Maximum concurrent tool calls
  - Rate limiting for API calls
- Document security model in docs/SECURITY.md
- Add security test suite in `tests/test_security/`

**Validation:**
```bash
pytest tests/test_security/ -v
# All security tests pass
```

**Dependencies:** All tool tasks, Task 6.6

---

#### Task 7.4: Create Demo Video and Examples
**Description:** Create comprehensive examples and demo materials.

**Acceptance Criteria:**
- Record terminal session demo showing:
  - Installation
  - First run
  - Example tasks (create project, debug code, etc.)
  - Tool usage
  - Session resume
- Create example projects in `examples/`:
  - `simple-script/`: Basic Python script creation
  - `debug-session/`: Debugging existing code
  - `project-setup/`: Setting up new project with dependencies
- Each example includes:
  - README with goals and steps
  - Expected input/output
  - Demonstration of key features

**Validation:**
- Run through each example manually
- Verify all examples work as documented

**Dependencies:** Task 6.6, 6.9

---

#### Task 7.5: Create Release Checklist and CI/CD
**Description:** Set up automated testing and release process.

**Acceptance Criteria:**
- Create `.github/workflows/test.yml` (if using GitHub):
  - Run tests on push/PR
  - Multiple Python versions (3.11, 3.12)
  - Coverage reporting
  - Lint checks (flake8, black, mypy)
- Create `RELEASE.md` checklist:
  - Update version
  - Update CHANGELOG
  - Run all tests
  - Build package
  - Tag release
  - Publish to PyPI (if applicable)
- Add linting configuration (black, flake8, mypy)
- Add pre-commit hooks (optional)

**Validation:**
```bash
# Run CI locally
pytest tests/ -v --cov=fusion
black --check fusion/
flake8 fusion/
mypy fusion/
# All should pass
```

**Dependencies:** All previous tasks

---

## Critical Review & Refinements

### Potential Missing Tasks Identified

1. **Configuration File Support**: Add support for `.fusionrc` or `fusion.toml` for persistent configuration (lower priority, can be post-MVP)

2. **Tool Call Timeout Handling**: Ensure individual tool calls have timeouts (covered in Task 3.3 for shell, should extend to all tools if they have network/long operations)

3. **Graceful Docker Image Pull**: If `python:3.11-slim` not present, should pull it on first use with progress indicator (add to Task 3.1 or 3.2)

4. **Multi-line Input Support in CLI**: Allow users to input multi-line messages (mentioned in Task 6.2, ensure it's implemented)

5. **Tool Output Size Limits**: Prevent memory exhaustion from large tool outputs (mentioned in Task 4.4, ensure limits are enforced)

6. **Session Corruption Recovery**: Handle corrupted chat.md/summary.md files gracefully (add to error handling)

7. **Environment Variable Validation**: Validate all environment variables on startup, not just API key (covered in Task 6.5)

### Sequencing Validation

- ✓ Sprint 1 is foundational and independent
- ✓ Sprint 2 builds on Sprint 1 (tools need base class)
- ✓ Sprint 3 builds on Sprint 2 (shell tool needs tool base)
- ✓ Sprint 4 builds on Sprint 2 & 3 (agent needs tools)
- ✓ Sprint 5 builds on Sprint 4 (session needs agent)
- ✓ Sprint 6 builds on all previous (CLI integrates everything)
- ✓ Sprint 7 is polish and can run in parallel with Sprint 6 tasks

### Testing Coverage

Each sprint includes comprehensive unit tests. Integration tests are in Sprint 4 & 6. End-to-end tests in Sprint 6. Security tests in Sprint 7.

### Validation Criteria

Every task includes concrete, executable validation criteria. Most use code examples that can be run to verify completion.

---

## Summary

This breakdown provides **82 atomic tasks** organized into **6 main sprints** (+ 1 optional polish sprint), each building incrementally toward a working product. Each task is independently committable and includes clear validation criteria. The project follows a logical progression from foundation to tools to agent logic to persistence to CLI integration.

**Estimated Total Implementation**: ~500-700 lines of core code + ~1000-1500 lines of tests and configuration = **~1500-2200 total lines**.

Each sprint results in a demoable milestone:
- Sprint 1: Installable package structure
- Sprint 2: Working file tools (read, write, glob)
- Sprint 3: Working shell tool with Docker sandboxing
- Sprint 4: Working agent that can use tools
- Sprint 5: Agent with session persistence
- Sprint 6: Complete interactive CLI tool
- Sprint 7: Production-ready with comprehensive tests

No tasks are throwaway work; everything builds toward the final product incrementally.
