"""Tool base class and registry for Fusion agent.

This module provides the abstract base class for all tools and a registry system
for managing and looking up tools by name.
"""

from abc import ABC, abstractmethod
from typing import Dict, List
import threading


class Tool(ABC):
    """Abstract base class for all Fusion tools.

    Tools implement specific functionality that the agent can use, such as
    reading files, running shell commands, or searching for files.

    All tools must:
    - Define a unique name
    - Provide a description for the LLM
    - Define parameters in JSON Schema format
    - Implement async execute() method

    Example:
        class DummyTool(Tool):
            @property
            def name(self) -> str:
                return "dummy"

            @property
            def description(self) -> str:
                return "A test tool"

            @property
            def parameters(self) -> dict:
                return {
                    "type": "object",
                    "properties": {
                        "message": {
                            "type": "string",
                            "description": "Message to echo"
                        }
                    },
                    "required": ["message"]
                }

            async def execute(self, **kwargs) -> str:
                return f"Echo: {kwargs.get('message', '')}"
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this tool."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Description of what this tool does (shown to LLM)."""
        pass

    @property
    @abstractmethod
    def parameters(self) -> dict:
        """JSON Schema describing the tool's parameters."""
        pass

    @abstractmethod
    async def execute(self, **kwargs) -> str:
        """Execute the tool with given parameters.

        Args:
            **kwargs: Tool-specific parameters

        Returns:
            Result as a string (success message, error message, or output)
        """
        pass

    def to_openai_schema(self) -> dict:
        """Convert tool definition to OpenAI function calling format.

        Returns:
            Dictionary in OpenAI function calling schema format:
            {
                "type": "function",
                "function": {
                    "name": "tool_name",
                    "description": "Tool description",
                    "parameters": {...}
                }
            }
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


class ToolRegistry:
    """Registry for managing and looking up tools.

    The registry provides a centralized way to register tools and look them up
    by name. It's implemented as a singleton to ensure a single registry instance
    across the application.

    Thread-safe for concurrent registration and lookup.

    Example:
        registry = ToolRegistry()

        # Register a tool
        tool = DummyTool()
        registry.register(tool)

        # Get a tool by name
        tool = registry.get("dummy")

        # Get all tools
        all_tools = registry.get_all()

        # Get OpenAI schemas for all tools
        schemas = registry.to_openai_schemas()
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        """Ensure singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._tools: Dict[str, Tool] = {}
                    cls._instance._tools_lock = threading.Lock()
        return cls._instance

    def register(self, tool: Tool) -> None:
        """Register a tool in the registry.

        Args:
            tool: Tool instance to register

        Raises:
            ValueError: If a tool with the same name is already registered
        """
        with self._tools_lock:
            if tool.name in self._tools:
                raise ValueError(f"Tool '{tool.name}' is already registered")
            self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        """Retrieve a tool by name.

        Args:
            name: Name of the tool to retrieve

        Returns:
            Tool instance

        Raises:
            KeyError: If no tool with the given name is registered
        """
        with self._tools_lock:
            if name not in self._tools:
                raise KeyError(f"Tool '{name}' not found in registry")
            return self._tools[name]

    def get_all(self) -> List[Tool]:
        """Get all registered tools.

        Returns:
            List of all registered tool instances
        """
        with self._tools_lock:
            return list(self._tools.values())

    def to_openai_schemas(self) -> List[dict]:
        """Get OpenAI function calling schemas for all registered tools.

        Returns:
            List of tool schemas in OpenAI function calling format
        """
        with self._tools_lock:
            return [tool.to_openai_schema() for tool in self._tools.values()]

    def clear(self) -> None:
        """Clear all registered tools (useful for testing)."""
        with self._tools_lock:
            self._tools.clear()

    def list_tools(self) -> List[str]:
        """Get list of registered tool names.

        Returns:
            List of tool names
        """
        with self._tools_lock:
            return list(self._tools.keys())

    def get_tool_schemas(self) -> List[dict]:
        """Get OpenAI function calling schemas for all registered tools.

        Alias for to_openai_schemas() for compatibility.

        Returns:
            List of tool schemas in OpenAI function calling format
        """
        return self.to_openai_schemas()

    @classmethod
    def from_tools(cls, tools: List[Tool]) -> 'ToolRegistry':
        """Create a new non-singleton registry instance from a list of tools.

        This is useful for testing where you want isolated registries.

        Args:
            tools: List of tools to register

        Returns:
            ToolRegistry instance with all tools registered
        """
        # Create a new instance bypassing singleton
        instance = object.__new__(cls)
        instance._tools: Dict[str, Tool] = {}
        instance._tools_lock = threading.Lock()

        # Register all tools
        for tool in tools:
            instance._tools[tool.name] = tool

        return instance
