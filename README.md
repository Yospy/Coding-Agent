# Fusion - Agentic Coding CLI Assistant

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Fusion is a CLI-based agentic coding assistant powered by OpenAI's GPT models and secured with Docker sandboxing. It provides an interactive terminal experience where an AI agent can read, write, and modify files, execute shell commands safely, and help you with coding tasks.

## Features

- **Interactive CLI**: Natural conversation with an AI coding assistant
- **Secure Execution**: All shell commands run in isolated Docker containers
- **File Operations**: Read, write, and search files within your workspace
- **Session Persistence**: Chat history and summaries saved automatically
- **Tool-Based Architecture**: Extensible system for adding new capabilities
- **Safety First**: Path validation prevents directory traversal attacks
- **Debug Mode**: Verbose logging with automatic API key sanitization

## Quick Start

### 1. Prerequisites

- **Python 3.11+**
- **Docker** (for shell command execution)
- **OpenAI API Key**

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/fusion.git
cd fusion

# Create virtual environment
python3.11 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install
pip install -e .
```

### 3. Configure API Key

```bash
echo "OPENAI_API_KEY=sk-your-api-key-here" > .env
```

### 4. Start Docker

```bash
# macOS
open -a Docker

# Verify it's running
docker ps
```

### 5. Run Fusion

```bash
fusion
```

## CLI Usage

### Basic Commands

```bash
# Start new session in current directory
fusion

# Start in specific directory
fusion --workdir /path/to/project

# Resume existing session
fusion --session abc12345

# Use specific model
fusion --model gpt-4-turbo

# Enable debug logging
fusion --debug

# Show version
fusion --version
```

### All Arguments

| Argument | Short | Default | Description |
|----------|-------|---------|-------------|
| `--workdir` | `-w` | Current directory | Working directory |
| `--session` | `-s` | New session | Resume session by ID |
| `--model` | `-m` | `gpt-4o-mini` | OpenAI model |
| `--timeout` | `-t` | `30` | Command timeout (seconds) |
| `--debug` | `-d` | Off | Enable verbose logging |
| `--log-file` | | None | Log file path |
| `--version` | `-V` | | Show version |
| `--help` | `-h` | | Show help |

### Interactive Commands

Once inside Fusion:

| Command | Description |
|---------|-------------|
| `/help` | Show available commands |
| `/session` | Show session information |
| `/clear` | Clear conversation history |
| `/exit` | Exit Fusion (or type `exit`) |

### Multi-line Input

Use backslash (`\`) to continue on the next line:

```
[abc12345]> I need you to: \
1. Find all Python files \
2. Add docstrings to functions
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | **Yes** | - | Your OpenAI API key |
| `FUSION_MODEL` | No | `gpt-4o-mini` | Default model |
| `FUSION_TIMEOUT` | No | `30` | Default command timeout |
| `FUSION_WORKDIR` | No | `.` | Default working directory |

**Example `.env` file:**
```bash
OPENAI_API_KEY=sk-your-actual-api-key-here
FUSION_MODEL=gpt-4-turbo
FUSION_TIMEOUT=60
```

## Session Management

Sessions persist chat history and summaries automatically.

### Session Storage

```
.fusion/
└── sessions/
    └── abc12345/
        ├── chat.md      # Full conversation history
        └── summary.md   # LLM-generated summary
```

### Listing Sessions

```bash
ls .fusion/sessions/
```

### Resuming Sessions

```bash
fusion --session abc12345
```

When resumed, Fusion:
- Loads the session summary for context
- Restores recent conversation history
- Continues where you left off

## Tools

Fusion comes with built-in tools:

| Tool | Description |
|------|-------------|
| `read_file` | Read file contents |
| `write_file` | Create or modify files |
| `glob` | Search for files by pattern |
| `shell` | Execute commands (Docker isolated) |

All file operations are restricted to the workspace directory.

## Security

Fusion implements multiple security layers:

1. **Path Validation**: Prevents directory traversal attacks
2. **Docker Isolation**: Shell commands run in ephemeral containers
3. **Timeout Protection**: Commands have configurable timeouts
4. **API Key Sanitization**: Keys are masked in all logs (`sk-***`)
5. **Workspace Boundaries**: File access limited to working directory

## Development

### Running Tests

```bash
# All tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=fusion --cov-report=term-missing

# Specific tests
pytest tests/test_e2e.py -v
```

### Test Coverage

- **180+ tests** across all modules
- **~90% code coverage**
- Includes unit, integration, and E2E tests

### Project Structure

```
fusion/
├── fusion/
│   ├── __init__.py          # Version info
│   ├── agent.py             # Core agent and CLI
│   ├── session.py           # Session management
│   ├── logging_config.py    # Logging with sanitization
│   ├── utils.py             # Path security utilities
│   ├── tools/               # Tool implementations
│   │   ├── base.py          # Tool ABC and registry
│   │   ├── read_file.py
│   │   ├── write_file.py
│   │   ├── glob.py
│   │   └── shell.py
│   └── sandbox/
│       └── docker.py        # Docker sandbox
├── tests/                   # Test suite
├── docs/                    # Documentation
│   ├── EXAMPLES.md          # Usage examples
│   ├── ARCHITECTURE.md      # Contributor guide
│   └── TROUBLESHOOTING.md   # FAQ and solutions
└── pyproject.toml           # Package configuration
```

## Troubleshooting

### Docker Not Running

```
⚠ Warning: Docker not available. Shell commands will not work.
```

**Solution:** Start Docker Desktop or run `sudo dockerd` on Linux.

### API Key Issues

```
✗ Error: OPENAI_API_KEY not set
```

**Solution:** Create `.env` file with your API key.

### More Help

- See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for detailed solutions
- See [docs/EXAMPLES.md](docs/EXAMPLES.md) for usage examples
- See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for contributors

## Current Status

Fusion follows a sprint-based development approach:

- ✅ **Sprint 1**: Foundation & Project Setup
- ✅ **Sprint 2**: Core Tool System
- ✅ **Sprint 3**: Docker Sandbox & Shell Tool
- ✅ **Sprint 4**: Agent Loop & OpenAI Integration
- ✅ **Sprint 5**: Session Management & Persistence
- ✅ **Sprint 6**: CLI Interface & Integration
- ✅ **Sprint 7**: Polish & Production Readiness

## Contributing

Contributions are welcome! Please:

1. Follow the existing code structure
2. Include tests for new features
3. Update documentation as needed
4. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for technical details

## License

MIT License - See [LICENSE](LICENSE) file for details.

## Support

- **Documentation**: See `docs/` directory
- **Issues**: Report bugs or request features on GitHub
- **Feedback**: We welcome your suggestions!
