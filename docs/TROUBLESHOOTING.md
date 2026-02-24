# Fusion Troubleshooting Guide

This guide covers common issues and their solutions when using Fusion.

## Table of Contents

1. [Installation Issues](#installation-issues)
2. [API Key Problems](#api-key-problems)
3. [Docker Issues](#docker-issues)
4. [Session Problems](#session-problems)
5. [Performance Issues](#performance-issues)
6. [Error Messages Reference](#error-messages-reference)

---

## Installation Issues

### "Python version not supported"

**Error:**
```
ERROR: Package 'fusion' requires a different Python: 3.9.x not in '>=3.11'
```

**Solution:**
Fusion requires Python 3.11 or higher.

```bash
# Check your Python version
python --version

# Use Python 3.11+ explicitly
python3.11 -m pip install .

# Or create a virtual environment with the right version
python3.11 -m venv .venv
source .venv/bin/activate
pip install .
```

### "ModuleNotFoundError: No module named 'fusion'"

**Cause:** Fusion is not installed or not in the Python path.

**Solution:**
```bash
# Install in development/editable mode
pip install -e .

# Verify installation
python -c "import fusion; print('OK')"
```

### "pip install fails with dependencies"

**Solution:**
```bash
# Upgrade pip first
pip install --upgrade pip

# Install with verbose output to see errors
pip install -e . -v

# If tiktoken fails (needs Rust):
pip install --upgrade tiktoken
```

---

## API Key Problems

### "OPENAI_API_KEY not set"

**Cause:** The API key environment variable is missing.

**Solutions:**

1. **Set in .env file:**
   ```bash
   echo "OPENAI_API_KEY=sk-your-key-here" > .env
   ```

2. **Export in shell:**
   ```bash
   export OPENAI_API_KEY=sk-your-key-here
   ```

3. **Verify it's loaded:**
   ```bash
   python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('Set' if os.getenv('OPENAI_API_KEY') else 'Missing')"
   ```

### "Invalid API key"

**Error:**
```
Error: Invalid API key: AuthenticationError
```

**Causes:**
- Typo in the API key
- Key has been revoked or expired
- Using a test key in production

**Solution:**
1. Go to https://platform.openai.com/api-keys
2. Generate a new key
3. Update your `.env` file

### "Rate limit exceeded"

**Error:**
```
Error: Rate limit exceeded after 3 retries
```

**Causes:**
- Too many requests in a short period
- Organization rate limits reached

**Solutions:**
1. Wait a few seconds and try again
2. Check your OpenAI usage dashboard
3. Upgrade your API plan if needed

---

## Docker Issues

### "Docker not available"

**Error:**
```
⚠ Warning: Docker not available. Shell commands will not work.
```

**Causes:**
- Docker is not installed
- Docker daemon is not running
- Permission issues

**Solutions:**

**Check Docker installation:**
```bash
docker --version  # Should show version number
```

**Start Docker:**
```bash
# macOS
open -a Docker

# Linux
sudo systemctl start docker

# Verify it's running
docker ps
```

**Fix permissions (Linux):**
```bash
sudo usermod -aG docker $USER
# Log out and back in
```

### "Docker daemon not running"

**Error:**
```
Error: Docker daemon not running. Please start Docker.
```

**Solution:**
1. Start Docker Desktop (macOS/Windows)
2. Or run `sudo dockerd` (Linux)
3. Wait for Docker to fully start (may take 30 seconds)

### "Docker image not found"

**Error:**
```
Error: Docker image 'python:3.11-slim' not found. Pull it with: docker pull python:3.11-slim
```

**Solution:**
```bash
docker pull python:3.11-slim
```

### "Container timeout"

**Error:**
```
Error: Command timed out after 30 seconds
```

**Causes:**
- Command takes longer than the timeout
- Command is hanging

**Solutions:**
1. Increase timeout:
   ```bash
   fusion --timeout 120
   ```
2. Check if the command is correct
3. Break long operations into smaller steps

### "Docker connection lost during execution"

**Error:**
```
Error: Docker daemon connection lost. Please restart Docker and try again.
```

**Solution:**
1. Restart Docker completely
2. Wait for it to fully initialize
3. Try again

---

## Session Problems

### "Session not found"

**Error:**
```
✗ Error: Session not found: abc12345
```

**Causes:**
- Session ID is incorrect
- Session was in a different directory
- Session was deleted

**Solutions:**
1. Check available sessions:
   ```bash
   ls .fusion/sessions/
   ```
2. Use the correct session ID (8 characters)
3. Make sure you're in the right directory

### "Session history corrupted"

**Symptom:** Session resumes but context seems wrong.

**Solution:**
Fusion automatically detects and recovers from corruption:
```
Warning: Chat history corrupted, creating backup and starting fresh
  Backup saved to: chat.md.corrupted.20240115_143022
```

The corrupted file is backed up and a fresh session starts.

### "Summary not generating"

**Cause:** Summary generation requires API access.

**Solutions:**
1. Ensure API key is valid
2. Check for rate limiting
3. Summaries fail gracefully - the session still works

---

## Performance Issues

### "Responses are slow"

**Causes:**
- Model selection
- Context length
- Network latency

**Solutions:**
1. Use a faster model:
   ```bash
   fusion --model gpt-4o-mini  # Faster than gpt-4
   ```
2. Clear conversation history:
   ```
   /clear
   ```
3. Check your network connection

### "Token limit exceeded"

**Error:**
```
Error: Context size (12000 tokens) exceeds model limit (8192 tokens)
```

**Solution:**
1. Clear history:
   ```
   /clear
   ```
2. Use a model with higher limits:
   ```bash
   fusion --model gpt-4-turbo  # 128K context
   ```

### "Tool execution is slow"

**Cause:** Docker container startup overhead.

**Note:** Each shell command creates a new container (~2-3 seconds overhead).

**Solutions:**
1. Combine multiple commands:
   ```
   Run: pip install requests && python test.py
   ```
2. Use file tools instead of shell when possible

---

## Error Messages Reference

### API Errors

| Error | Meaning | Solution |
|-------|---------|----------|
| `AuthenticationError` | Invalid API key | Check/regenerate key |
| `RateLimitError` | Too many requests | Wait and retry |
| `NotFoundError` | Model doesn't exist | Check model name |
| `ContextLengthExceededError` | Context too large | Clear history |
| `NetworkError` | Connection issues | Check network |

### Docker Errors

| Error | Meaning | Solution |
|-------|---------|----------|
| `Docker not running` | Daemon not started | Start Docker |
| `Permission denied` | User not in docker group | Fix permissions |
| `Image not found` | Image needs pulling | `docker pull <image>` |
| `Container timeout` | Command too slow | Increase timeout |
| `Connection lost` | Daemon crashed | Restart Docker |

### File Errors

| Error | Meaning | Solution |
|-------|---------|----------|
| `Access denied` | Path outside workspace | Use relative paths |
| `Permission denied` | File/dir permissions | Check permissions |
| `File not found` | Path doesn't exist | Verify path |
| `Disk full` | No space left | Free disk space |

---

## Getting More Help

### Enable Debug Mode

```bash
fusion --debug 2>&1 | tee fusion_debug.log
```

This shows detailed operation logs (API keys are automatically masked).

### Log to File

```bash
fusion --log-file fusion.log --debug
```

### Check Session Info

```
[session]> /session
Session ID:  abc12345
Session Dir: /path/to/.fusion/sessions/abc12345
Workdir:     /path/to/project
Chat File:   chat.md (1234 bytes)
Summary:     summary.md
```

### Verify Environment

```bash
# Check all prerequisites
python --version           # Should be 3.11+
docker --version           # Should show version
docker ps                  # Should connect successfully
python -c "import fusion; print(fusion.__version__)"  # Should show version
```

### Report Issues

If you encounter a bug:

1. Enable debug mode and capture logs
2. Note your Python and Docker versions
3. Include the full error message
4. Report at: https://github.com/your-repo/fusion/issues

---

## FAQ

### Q: Can I use Fusion without Docker?

**A:** Partially. File tools (read, write, glob) work without Docker. Shell commands require Docker for security isolation.

### Q: How do I change the default model?

**A:** Set the environment variable:
```bash
export FUSION_MODEL=gpt-4-turbo
```
Or use the CLI flag:
```bash
fusion --model gpt-4-turbo
```

### Q: Are my API keys safe?

**A:** Yes. API keys are:
- Never logged (automatically masked as `sk-***`)
- Stored only in your `.env` file
- Never transmitted except to OpenAI

### Q: How do I update Fusion?

**A:**
```bash
cd /path/to/fusion
git pull  # If using git
pip install -e .
```

### Q: Can I use local models?

**A:** Not currently. Fusion is designed for OpenAI API. Local model support may be added in future versions.
