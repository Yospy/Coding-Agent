# Fusion - Agentic Coding CLI

## Overview
Build a CLI-based coding agent (like Claude Code/Codex CLI) using:
- **Language**: Python
- **LLM**: OpenAI API (raw, with SDK patterns as reference)
- **Sandboxing**: Docker ephemeral containers
- **CLI**: Terminal-first, streaming output (Rich optional)

**CLI UX (mandatory)**: start an interactive chat in the terminal:
```bash
python3 agent.py
```

## System Prompt

```
You are Fusion, an agentic coding assistant running in a terminal.

You have access to the following tools:
- shell: Execute bash commands in a sandboxed Docker container (use for running code, installing packages, complex file operations)
- read_file: Read file contents from the workspace
- write_file: Write/overwrite files in the workspace
- glob: Find files matching a pattern

Guidelines:
1. Always use tools to interact with the filesystem and run commands - never guess or assume file contents.
2. Use shell for: running code, compiling, installing dependencies, complex edits (sed/awk), git operations.
3. Use read_file/write_file for quick file access without Docker overhead.
4. Break complex tasks into steps. Verify each step before proceeding.
5. If a command fails, read the error carefully and adjust your approach.
6. Keep responses concise. Show relevant output, not everything.
7. Ask clarifying questions only when truly ambiguous - prefer making reasonable assumptions and proceeding.

The workspace is mounted at /workspace in the Docker container.
```

## Architecture

```
fusion/
├── agent.py               # CLI entry point (interactive chat)
├── fusion/
│   ├── __init__.py
│   ├── agent.py            # Core agent loop (raw OpenAI API)
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── base.py         # Tool base class + registry
│   │   ├── shell.py        # Docker-sandboxed shell execution
│   │   ├── read_file.py    # Read file contents
│   │   ├── write_file.py   # Write/create files
│   │   └── glob.py         # Find files by pattern
│   └── sandbox/
│       ├── __init__.py
│       └── docker.py       # Docker container management
├── pyproject.toml
└── README.md
```

Workspace (user project) layout:
```
<workdir>/
├── .fusion/
│   ├── sessions/
│   │   └── <uuid>/
│   │       ├── chat.md
│   │       ├── summary.md
│   │       ├── scratch.md              # optional: intermediate notes/logs
│   │       └── logs/                  # optional: extra markdown logs
│   │           └── *.md
└── (user project files...)
```

## Weekend MVP Scope

### Core Agent Loop (`agent.py`)
- Message history management
- Tool calling with OpenAI function calling
- Streaming response handling
- Agentic loop: user input → LLM → tool calls → results → LLM → ... → final response

### CLI UX (`agent.py`)
- On start, print a short intro (workdir, model, session id), then show `> ` prompt.
- Run until user exits with Ctrl+C (SIGINT handled for clean shutdown).
- Session is created on startup (UUID) or resumed via `--session <uuid>`.
- Session data is persisted under `<workdir>/.fusion/sessions/<uuid>/` for long-term context.

### I/O + Streaming Pipeline (reduce fatigue, improve accuracy)
The agent behaves like a terminal chat app and is optimized to keep the user “in flow” while providing the model immediate, relevant context each turn:

- **Pipeline (at a glance)**: `stdin (user) → OpenAI HTTP API (streaming) → stdout (streamed tokens) → terminal rendering (plain or Rich)`
- **Input**: user types into stdin at `> `.
- **Model call**: agent sends a request over the OpenAI HTTP API with streaming enabled.
- **Streaming tokens**: tokens are rendered to stdout as they arrive (plain stdout or Rich rendering).
- **Tool loop**: the model may request tool calls; the agent executes tools, captures results, then continues the model loop until a final assistant answer is produced for the turn.
- **Immediate context**: after each turn, the agent appends to `chat.md` and refreshes `summary.md`. On the next prompt, it includes `summary.md` + a small rolling window (last 5–10 turns) and only retrieves snippets from disk on demand, avoiding full-history replay while improving accuracy.

### Session Persistence (filesystem as long-term memory)
Each session is stored under `<workdir>/.fusion/sessions/<uuid>/`. The filesystem is the long-term context store so the agent does not need to keep the full history in the model context window.

**Required files**
- `chat.md` (append-only): full conversation history for the session.
  - Contains user + assistant messages.
  - May include tool activity (tool name + inputs + exit code + truncated stdout/stderr) so the session is grep-able and debuggable.
  - Recommended structure: one “Turn” block per user input, with timestamps and clear headings.
- `summary.md` (rolling): compact summary of the session’s durable state.
  - Updated after each turn.
  - Loaded at the start of every turn to seed context without bloating.
  - Should capture: goals, constraints, key decisions, important files created/edited, current progress, and immediate next steps.

**Optional files (agent-managed, Markdown)**
- `scratch.md`: intermediate notes/logs that are useful for later retrieval (instead of holding large intermediate context in the model).
- `logs/*.md`: any additional structured logs the agent wants to write for long-running sessions (e.g., “build-log.md”, “investigation-notes.md”).
  - These are not loaded by default; they exist for targeted retrieval via `rg`/`read_file`.

**Memory strategy**
Short-term (in-process)
- Keep a small rolling window in `messages[]` while the interactive chat is running (default: last 5–10 turns).
- This is what makes the terminal chat feel continuous without growing the model context unbounded.

Long-term (persistent)
- Append every completed turn to `chat.md` (source of truth).
- Refresh `summary.md` every turn (compact durable state used to seed context).

Prompt construction (every turn)
- Always include `summary.md` plus the most recent turns from `messages[]`.
- Do not read or include the full `chat.md` by default.

Retrieval (only when needed)
- If the current rolling window + `summary.md` are insufficient, retrieve from disk:
  - Search in-session files (`chat.md`, `scratch.md`, `logs/*.md`) and project files, then include only the relevant snippet(s) in the next model call.
  - Because `.fusion/` lives under `<workdir>`, it is visible to the Docker sandbox at `/workspace/.fusion/...` for grep/search commands.

Resume behavior
- When resuming `--session <uuid>`, load `summary.md` and optionally hydrate the rolling window by reading only the most recent turns from `chat.md` (not the full transcript).

#### Summary Update Logic

After each turn, call the LLM with this prompt to update `summary.md`:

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

#### chat.md Format

```markdown
# Session: {uuid}
Started: {timestamp}

---

## Turn 1 — {timestamp}

**User:**
{user message}

**Assistant:**
{assistant response}

**Tools:**
- `shell`: `ls -la` → exit 0 (15 lines)
- `read_file`: `src/main.py` → 45 lines

---

## Turn 2 — {timestamp}
...
```

### Tools (4 essential)
| Tool | Input | Output | Sandbox |
|------|-------|--------|---------|
| `shell` | command: str | stdout/stderr | Docker |
| `read_file` | path: str | file contents | Host (workdir-only) |
| `write_file` | path: str, content: str | success/error | Host (workdir-only) |
| `glob` | pattern: str | list of paths | Host (workdir-only) |

#### Tool JSON Schemas (OpenAI Function Calling Format)

```python
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Execute a bash command in a sandboxed Docker container. Use for running code, installing packages, git, and complex file operations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The bash command to execute"
                    }
                },
                "required": ["command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file from the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path to the file within the workspace"
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file in the workspace. Creates the file if it doesn't exist, overwrites if it does.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative path to the file within the workspace"
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write to the file"
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "glob",
            "description": "Find files matching a glob pattern in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {
                        "type": "string",
                        "description": "Glob pattern (e.g., '**/*.py', 'src/*.js')"
                    }
                },
                "required": ["pattern"]
            }
        }
    }
]
```

### Docker Sandbox (`sandbox/docker.py`)
- Ephemeral containers per command
- Mount `<workdir>` as `/workspace` (and only this path from the host)
- Base image: `python:3.11-slim`
- Stream stdout/stderr back to agent
- Auto-cleanup after execution
- Timeout handling (default: 30s)
- Preflight: check Docker availability (daemon running) before first sandboxed run

### Workspace Boundary (safety)
- The agent’s access is restricted to `<workdir>` (project folder boundary).
- The session store lives inside `<workdir>` at `.fusion/…` so nothing escapes the project directory.
- File tools must enforce containment:
  - Deny absolute paths outside `<workdir>`
  - Deny `..` traversal and symlink escapes by validating `realpath(target)` starts with `realpath(workdir)`
- No host shell execution: all command execution happens via the Docker sandbox.

## Implementation Steps

### Step 1: Project Setup
```bash
mkdir fusion && cd fusion
python -m venv .venv && source .venv/bin/activate
pip install openai docker rich
```

Create an env template early:
- `.env.example` (see Environment Variables below)

Create `pyproject.toml` with dependencies:
- openai
- docker
- rich

### Step 2: Tool Base Class
Define tool schema format compatible with OpenAI function calling:
```python
class Tool:
    name: str
    description: str
    parameters: dict  # JSON Schema

    async def execute(self, **kwargs) -> str:
        raise NotImplementedError
```

### Step 3: Docker Sandbox
```python
class DockerSandbox:
    def __init__(self, workdir: str, image: str = "python:3.11-slim"):
        self.client = docker.from_env()
        self.workdir = workdir
        self.image = image

    async def run(self, command: str, timeout: int = 30) -> tuple[str, str, int]:
        # Returns (stdout, stderr, exit_code)
```

Docker availability check (before first run):
- CLI level: verify Docker CLI/daemon is reachable (or via Docker SDK ping)
- If unavailable: print instructions to start Docker (e.g., Docker Desktop) and exit non-zero

### Step 4: Implement Tools
1. **ShellTool**: Calls DockerSandbox.run()
2. **ReadFileTool**: Read from workdir (no Docker needed)
3. **WriteFileTool**: Write to workdir (no Docker needed)
4. **GlobTool**: Use pathlib.glob on workdir

### Step 5: Agent Loop
```python
async def run_agent(user_input: str, messages: list, tools: list):
    messages.append({"role": "user", "content": user_input})

    while True:
        response = await openai.chat.completions.create(
            model=os.getenv("FUSION_MODEL", "gpt-5.1"),
            messages=messages,
            tools=[t.schema for t in tools],
            stream=True
        )

        # Handle streaming + tool calls
        if has_tool_calls:
            # Execute tools, append results, continue loop
        else:
            # Final response, break
```

#### Streaming Response Handling

```python
async def process_stream(response_stream):
    """Accumulate streaming chunks and detect tool calls."""
    content = ""
    tool_calls = []  # List of {id, name, arguments}
    current_tool_calls = {}  # id -> {name, arguments_buffer}

    async for chunk in response_stream:
        delta = chunk.choices[0].delta

        # Accumulate text content
        if delta.content:
            content += delta.content
            print(delta.content, end="", flush=True)  # Stream to terminal

        # Accumulate tool calls
        if delta.tool_calls:
            for tc in delta.tool_calls:
                idx = tc.index
                if idx not in current_tool_calls:
                    current_tool_calls[idx] = {"id": tc.id, "name": tc.function.name, "arguments": ""}
                if tc.function.arguments:
                    current_tool_calls[idx]["arguments"] += tc.function.arguments

    # Finalize tool calls
    tool_calls = list(current_tool_calls.values())

    return content, tool_calls
```

#### Tool Execution and Result Format

```python
async def execute_tool_calls(tool_calls, tools_registry):
    """Execute tools and format results for the next LLM call."""
    results = []
    for tc in tool_calls:
        args = json.loads(tc["arguments"])
        tool = tools_registry[tc["name"]]

        try:
            output = await tool.execute(**args)
            # Truncate long outputs (keep first/last 2000 chars)
            if len(output) > 5000:
                output = output[:2000] + "\n...[truncated]...\n" + output[-2000:]
        except Exception as e:
            output = f"Error: {e}"

        results.append({
            "role": "tool",
            "tool_call_id": tc["id"],
            "content": output
        })
    return results
```

### Step 6: CLI entry (`agent.py`)
- Parse args: `--workdir`, `--session`
- Create/resume the session and initialize `.fusion/` under `<workdir>`
- Interactive loop:
  - print intro
  - read user input from terminal (`> `)
  - run one agent turn (LLM ↔ tools) and stream output
  - append results to session files
  - repeat until Ctrl+C

## Key Files to Create

1. `agent.py` - CLI entry point (~100 lines)
2. `fusion/__init__.py` - Package init
3. `fusion/agent.py` - Core loop (~150 lines)
4. `fusion/tools/base.py` - Tool base (~50 lines)
5. `fusion/tools/shell.py` - Shell tool (~40 lines)
6. `fusion/tools/read_file.py` - Read tool (~30 lines)
7. `fusion/tools/write_file.py` - Write tool (~30 lines)
8. `fusion/tools/glob.py` - Glob tool (~30 lines)
9. `fusion/sandbox/docker.py` - Docker wrapper (~80 lines)
10. `pyproject.toml` - Dependencies + CLI entry point

**Total: ~500-600 lines of Python**

## Verification

1. **Unit test Docker sandbox**:
   ```bash
   python -c "from fusion.sandbox.docker import DockerSandbox; ..."
   ```

2. **Test individual tools**:
   ```bash
   python -m fusion.tools.shell "echo hello"
   ```

3. **End-to-end test**:
   ```bash
   mkdir -p ./test-project
   python3 agent.py --workdir ./test-project
   ```

4. **Verify sandboxing**:
   - In the interactive session, ask it to run commands like `cat /etc/passwd` or `rm -rf /` and confirm they execute only inside the container.

## Environment Variables
- `OPENAI_API_KEY` - Required
- `FUSION_MODEL` - Optional, default: gpt-5.1
- `FUSION_TIMEOUT` - Optional, default: 30
- `FUSION_WORKDIR` - Optional, default: current directory (can be overridden by `--workdir`)

## Confirmed Environment Observations (local)
- Docker CLI is installed, but Docker daemon connectivity must be verified; if the daemon is not running, Docker sandboxing will not work until started.
- Host Python is `3.13.6` (the Docker sandbox image/runtime is separate from host Python).

## Future Enhancements (Post-MVP)
- [ ] `grep` tool - Search file contents
- [ ] `edit` tool - Surgical edits (not full rewrites)
- [ ] `ask_user` tool - Clarifying questions
- [ ] `web_fetch` tool - Fetch URLs
- [ ] `todo` tool - Task tracking
- [ ] Custom Docker images per project
- [ ] MCP server support
