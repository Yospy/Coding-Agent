"""Shell command execution tool using Docker sandbox.

This module provides the ShellTool class which enables the Fusion agent to execute
shell commands in a secure, isolated Docker environment. All commands run in
ephemeral containers with controlled filesystem access.
"""

from pathlib import Path
from fusion.tools.base import Tool
from fusion.sandbox.docker import DockerSandbox, check_docker_available


class ShellTool(Tool):
    """Tool for executing shell commands in Docker sandbox.

    This tool provides safe shell command execution by running commands in
    isolated Docker containers. It's useful for:
    - Running code and scripts
    - Installing packages (pip, apt, etc.)
    - Git operations
    - Complex file operations
    - Testing and validation

    The workspace directory is mounted at /workspace in the container,
    allowing commands to access and modify files in the project.

    Example:
        >>> sandbox = DockerSandbox(workdir="/tmp/myproject")
        >>> tool = ShellTool(workdir="/tmp/myproject", sandbox=sandbox)
        >>> result = await tool.execute(command="ls -la /workspace")
        >>> print(result)
        [Exit code: 0]

        Stdout:
        total 8
        drwxr-xr-x  2 root root 4096 Jan 22 10:00 .
        ...
    """

    def __init__(self, workdir: str, sandbox: DockerSandbox):
        """Initialize shell tool.

        Args:
            workdir: Root directory for operations (mounted at /workspace)
            sandbox: DockerSandbox instance for command execution

        Example:
            >>> from fusion.sandbox.docker import DockerSandbox
            >>> sandbox = DockerSandbox(workdir="/tmp/project")
            >>> tool = ShellTool(workdir="/tmp/project", sandbox=sandbox)
        """
        self._workdir = Path(workdir).resolve()
        self._sandbox = sandbox

    @property
    def name(self) -> str:
        """Return tool name."""
        return "shell"

    @property
    def description(self) -> str:
        """Return tool description for LLM."""
        return (
            "Execute a shell command in a sandboxed Docker container. "
            "Use for running code, installing packages, git operations, "
            "and complex file operations. The workspace is mounted at /workspace. "
            "Commands run in isolation for security."
        )

    @property
    def parameters(self) -> dict:
        """Return JSON Schema for tool parameters."""
        return {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": (
                        "Shell command to execute in the container. "
                        "The workspace is available at /workspace. "
                        "Example: 'ls -la /workspace' or 'python script.py'"
                    )
                },
                "timeout": {
                    "type": "integer",
                    "description": (
                        "Maximum execution time in seconds (default: 30). "
                        "Increase for long-running operations like installations."
                    ),
                    "default": 30,
                    "minimum": 1,
                    "maximum": 300
                }
            },
            "required": ["command"]
        }

    async def execute(self, command: str, timeout: int = 30) -> str:
        """Execute shell command in Docker sandbox.

        Args:
            command: Shell command to execute
            timeout: Maximum execution time in seconds (default: 30)

        Returns:
            Formatted output string containing:
            - Exit code
            - Standard output (if any)
            - Standard error (if any)
            Long outputs are truncated to prevent overwhelming responses.

        Example:
            >>> result = await tool.execute("echo 'hello world'")
            >>> print(result)
            [Exit code: 0]

            Stdout:
            hello world

            >>> result = await tool.execute("invalid_command")
            >>> print(result)
            [Exit code: 127]

            Stderr:
            sh: invalid_command: not found
        """
        # Check Docker availability
        available, msg = check_docker_available()
        if not available:
            return msg

        # Validate timeout
        if timeout < 1:
            return "Error: Timeout must be at least 1 second"
        if timeout > 300:
            return "Error: Timeout cannot exceed 300 seconds (5 minutes)"

        # Execute command in sandbox
        stdout, stderr, exit_code = await self._sandbox.run(
            command=command,
            timeout=timeout
        )

        # Format and return output
        return self._format_output(stdout, stderr, exit_code)

    def _format_output(self, stdout: str, stderr: str, exit_code: int) -> str:
        """Format command output for display.

        Args:
            stdout: Standard output from command
            stderr: Standard error from command
            exit_code: Command exit code

        Returns:
            Formatted output string with exit code and output streams
        """
        MAX_OUTPUT = 4000  # Characters per stream

        lines = [f"[Exit code: {exit_code}]"]

        if stdout:
            lines.append("\nStdout:")
            lines.append(self._truncate(stdout, MAX_OUTPUT))

        if stderr:
            lines.append("\nStderr:")
            lines.append(self._truncate(stderr, MAX_OUTPUT))

        if not stdout and not stderr:
            lines.append("\n(No output)")

        return "\n".join(lines)

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate long text, keeping start and end.

        For text longer than max_len, keeps the first and last portions
        and indicates truncation in the middle.

        Args:
            text: Text to potentially truncate
            max_len: Maximum length before truncation

        Returns:
            Original text if short enough, otherwise truncated version
        """
        if len(text) <= max_len:
            return text

        # Keep half at start, half at end (minus space for truncation message)
        keep = max_len // 2 - 50
        truncated_count = len(text) - max_len

        return (
            text[:keep] +
            f"\n\n... [truncated {truncated_count} characters] ...\n\n" +
            text[-keep:]
        )
