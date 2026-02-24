"""Write file tool for Fusion agent.

This tool allows the agent to write content to files in the workspace with
path validation and security measures.
"""

import asyncio
import fcntl
from pathlib import Path
from .base import Tool
from ..utils import resolve_safe_path


class FileLock:
    """Simple file lock for preventing concurrent writes.

    Uses fcntl (POSIX file locking) to ensure only one process can write
    to a file at a time. Prevents data corruption from concurrent writes.
    """

    def __init__(self, lockfile_path: Path):
        """Initialize file lock.

        Args:
            lockfile_path: Path to lock file
        """
        self.lockfile_path = lockfile_path
        self.lockfile = None

    async def __aenter__(self):
        """Acquire exclusive lock (async context manager)."""
        # Create lock file
        self.lockfile_path.parent.mkdir(parents=True, exist_ok=True)
        self.lockfile = open(self.lockfile_path, 'w')

        # Acquire exclusive lock (blocks if another process has lock)
        await asyncio.to_thread(fcntl.flock, self.lockfile.fileno(), fcntl.LOCK_EX)
        return self

    async def __aexit__(self, *args):
        """Release lock and cleanup."""
        if self.lockfile:
            fcntl.flock(self.lockfile.fileno(), fcntl.LOCK_UN)
            self.lockfile.close()
            self.lockfile_path.unlink(missing_ok=True)


class WriteFileTool(Tool):
    """Tool for writing content to files in the workspace.

    Provides secure file writing with:
    - Path validation (prevents directory traversal)
    - Automatic directory creation
    - UTF-8 encoding
    - Graceful error handling

    Creates new files or overwrites existing ones.

    Example:
        tool = WriteFileTool(workdir="/path/to/workspace")
        result = await tool.execute(path="src/main.py", content="print('hello')")
    """

    def __init__(self, workdir: str):
        """Initialize the write file tool.

        Args:
            workdir: Root directory for file operations (workspace boundary)
        """
        self._workdir = Path(workdir).resolve()

    @property
    def name(self) -> str:
        return "write_file"

    @property
    def description(self) -> str:
        return "Write content to a file in the workspace. Creates the file if it doesn't exist, overwrites if it does."

    @property
    def parameters(self) -> dict:
        return {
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

    async def execute(self, path: str, content: str) -> str:
        """Write content to a file with file locking for concurrent safety.

        Args:
            path: Relative path to the file within the workspace
            content: Content to write to the file

        Returns:
            Success message or error message if writing fails
        """
        try:
            # Validate and resolve path
            safe_path = resolve_safe_path(path, self._workdir)

            # Create parent directories if they don't exist
            try:
                safe_path.parent.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                return f"Error: Failed to create parent directories for '{path}' - {str(e)}"

            # Use file locking to prevent concurrent writes
            lockfile = safe_path.parent / f".{safe_path.name}.lock"

            try:
                async with FileLock(lockfile):
                    # Write file contents while holding lock
                    await asyncio.to_thread(safe_path.write_text, content, encoding='utf-8')
                    file_size = len(content)
                    return f"Successfully written {file_size} characters to '{path}'"
            except Exception as e:
                return f"Error writing to file '{path}': {str(e)}"

        except ValueError as e:
            # Path validation error (traversal attempt, etc.)
            return f"Error: Access denied - {str(e)}"
        except PermissionError as e:
            # Provide helpful context for permission errors
            import os
            parent_dir = Path(path).parent
            hints = []
            if parent_dir.exists() and not os.access(parent_dir, os.W_OK):
                hints.append(f"Directory '{parent_dir}' is not writable")
            if Path(path).exists() and not os.access(Path(path), os.W_OK):
                hints.append(f"File '{path}' is read-only")
            hint_str = f" ({'; '.join(hints)})" if hints else ""
            return f"Error: Permission denied writing to '{path}'{hint_str}. Check file/directory permissions."
        except OSError as e:
            # Disk full, read-only filesystem, etc.
            error_msg = str(e)
            if "No space left" in error_msg:
                return f"Error: Disk full - cannot write to '{path}'"
            elif "Read-only" in error_msg:
                return f"Error: Read-only filesystem - cannot write to '{path}'"
            return f"Error: Cannot write to '{path}' - {error_msg}"
        except Exception as e:
            return f"Error: Failed to write to '{path}' - {str(e)}"
