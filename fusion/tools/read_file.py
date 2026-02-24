"""Read file tool for Fusion agent.

This tool allows the agent to read file contents from the workspace with
path validation and security measures.
"""

from pathlib import Path
from .base import Tool
from ..utils import resolve_safe_path


class ReadFileTool(Tool):
    """Tool for reading file contents from the workspace.

    Provides secure file reading with:
    - Path validation (prevents directory traversal)
    - UTF-8 encoding with error handling
    - Binary file detection
    - Graceful error handling

    Example:
        tool = ReadFileTool(workdir="/path/to/workspace")
        content = await tool.execute(path="src/main.py")
    """

    def __init__(self, workdir: str):
        """Initialize the read file tool.

        Args:
            workdir: Root directory for file operations (workspace boundary)
        """
        self._workdir = Path(workdir).resolve()

    @property
    def name(self) -> str:
        return "read_file"

    @property
    def description(self) -> str:
        return "Read the contents of a file from the workspace."

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path to the file within the workspace"
                }
            },
            "required": ["path"]
        }

    async def execute(self, path: str) -> str:
        """Read file contents.

        Args:
            path: Relative path to the file within the workspace

        Returns:
            File contents as a string, or error message if reading fails
        """
        try:
            # Validate and resolve path
            safe_path = resolve_safe_path(path, self._workdir)

            # Check if file exists
            if not safe_path.exists():
                return f"Error: File '{path}' does not exist"

            # Check if it's a file (not a directory)
            if not safe_path.is_file():
                return f"Error: '{path}' is not a file"

            # Read file contents
            try:
                content = safe_path.read_text(encoding='utf-8')
                return content
            except UnicodeDecodeError:
                # Binary file detected
                return f"Error: '{path}' appears to be a binary file and cannot be read as text"
            except Exception as e:
                return f"Error reading file '{path}': {str(e)}"

        except ValueError as e:
            # Path validation error (traversal attempt, etc.)
            return f"Error: Access denied - {str(e)}"
        except PermissionError:
            return f"Error: Permission denied reading '{path}'"
        except Exception as e:
            return f"Error: Failed to read '{path}' - {str(e)}"
