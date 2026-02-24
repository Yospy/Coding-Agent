"""Glob tool for Fusion agent.

This tool allows the agent to find files matching glob patterns in the workspace
with security measures to prevent access outside the workspace boundary.
"""

from pathlib import Path
from .base import Tool


class GlobTool(Tool):
    """Tool for finding files matching glob patterns in the workspace.

    Provides secure file pattern matching with:
    - Standard glob patterns (*, **, ?, [])
    - Recursive directory search
    - Security boundary enforcement (only returns paths within workdir)
    - Relative path output

    Example:
        tool = GlobTool(workdir="/path/to/workspace")
        matches = await tool.execute(pattern="**/*.py")
    """

    def __init__(self, workdir: str):
        """Initialize the glob tool.

        Args:
            workdir: Root directory for file operations (workspace boundary)
        """
        self._workdir = Path(workdir).resolve()

    @property
    def name(self) -> str:
        return "glob"

    @property
    def description(self) -> str:
        return "Find files matching a glob pattern in the workspace."

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern (e.g., '**/*.py', 'src/*.js', '*.txt')"
                }
            },
            "required": ["pattern"]
        }

    async def execute(self, pattern: str) -> str:
        """Find files matching a glob pattern.

        Args:
            pattern: Glob pattern to match files

        Returns:
            Newline-separated list of matching file paths (relative to workdir),
            or error message if pattern is invalid
        """
        try:
            # Perform glob search
            matches = list(self._workdir.glob(pattern))

            # Filter to ensure all matches are within workdir (security check)
            # and convert to relative paths
            relative_paths = []
            for match in matches:
                try:
                    # Resolve to handle any symlinks
                    resolved = match.resolve()
                    # Check if it's within workdir
                    if resolved.is_relative_to(self._workdir):
                        # Get relative path
                        rel_path = resolved.relative_to(self._workdir)
                        relative_paths.append(str(rel_path))
                except (ValueError, OSError):
                    # Skip files we can't access or resolve
                    continue

            # Sort for consistent output
            relative_paths.sort()

            if not relative_paths:
                return f"No files found matching pattern '{pattern}'"

            return "\n".join(relative_paths)

        except ValueError as e:
            # Invalid pattern
            return f"Error: Invalid glob pattern '{pattern}' - {str(e)}"
        except Exception as e:
            return f"Error: Failed to search for pattern '{pattern}' - {str(e)}"
