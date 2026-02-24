"""Unit tests for Tool base class and ToolRegistry."""

import pytest
from fusion.tools.base import Tool, ToolRegistry


class DummyTool(Tool):
    """Test tool for testing purposes."""

    @property
    def name(self) -> str:
        return "dummy"

    @property
    def description(self) -> str:
        return "A test tool for unit testing"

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
        message = kwargs.get("message", "")
        return f"Echo: {message}"


class AnotherTool(Tool):
    """Another test tool for registry testing."""

    @property
    def name(self) -> str:
        return "another"

    @property
    def description(self) -> str:
        return "Another test tool"

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {},
            "required": []
        }

    async def execute(self, **kwargs) -> str:
        return "Another tool executed"


def test_tool_abstract_class():
    """Test that Tool is an abstract class."""
    # Should not be able to instantiate Tool directly
    with pytest.raises(TypeError):
        Tool()


def test_tool_properties():
    """Test tool properties."""
    tool = DummyTool()

    assert tool.name == "dummy"
    assert tool.description == "A test tool for unit testing"
    assert isinstance(tool.parameters, dict)
    assert "properties" in tool.parameters
    assert "message" in tool.parameters["properties"]


@pytest.mark.asyncio
async def test_tool_execute():
    """Test tool execution."""
    tool = DummyTool()
    result = await tool.execute(message="Hello")

    assert result == "Echo: Hello"


def test_tool_to_openai_schema():
    """Test OpenAI schema generation."""
    tool = DummyTool()
    schema = tool.to_openai_schema()

    # Check structure
    assert schema["type"] == "function"
    assert "function" in schema

    # Check function details
    function = schema["function"]
    assert function["name"] == "dummy"
    assert function["description"] == "A test tool for unit testing"
    assert function["parameters"] == tool.parameters


def test_tool_registry_singleton():
    """Test that ToolRegistry is a singleton."""
    registry1 = ToolRegistry()
    registry2 = ToolRegistry()

    assert registry1 is registry2


def test_tool_registry_register():
    """Test registering a tool."""
    registry = ToolRegistry()
    registry.clear()  # Start fresh

    tool = DummyTool()
    registry.register(tool)

    # Should be able to retrieve it
    retrieved = registry.get("dummy")
    assert retrieved is tool


def test_tool_registry_register_duplicate():
    """Test that registering duplicate tool raises error."""
    registry = ToolRegistry()
    registry.clear()

    tool1 = DummyTool()
    tool2 = DummyTool()

    registry.register(tool1)

    # Registering same name should raise ValueError
    with pytest.raises(ValueError, match="already registered"):
        registry.register(tool2)


def test_tool_registry_get():
    """Test retrieving a tool by name."""
    registry = ToolRegistry()
    registry.clear()

    tool = DummyTool()
    registry.register(tool)

    # Should retrieve the tool
    retrieved = registry.get("dummy")
    assert retrieved is tool


def test_tool_registry_get_not_found():
    """Test retrieving non-existent tool raises KeyError."""
    registry = ToolRegistry()
    registry.clear()

    # Should raise KeyError
    with pytest.raises(KeyError, match="not found"):
        registry.get("nonexistent")


def test_tool_registry_get_all():
    """Test getting all registered tools."""
    registry = ToolRegistry()
    registry.clear()

    tool1 = DummyTool()
    tool2 = AnotherTool()

    registry.register(tool1)
    registry.register(tool2)

    # Should return both tools
    all_tools = registry.get_all()
    assert len(all_tools) == 2
    assert tool1 in all_tools
    assert tool2 in all_tools


def test_tool_registry_get_all_empty():
    """Test getting all tools when registry is empty."""
    registry = ToolRegistry()
    registry.clear()

    all_tools = registry.get_all()
    assert len(all_tools) == 0


def test_tool_registry_to_openai_schemas():
    """Test getting OpenAI schemas for all tools."""
    registry = ToolRegistry()
    registry.clear()

    tool1 = DummyTool()
    tool2 = AnotherTool()

    registry.register(tool1)
    registry.register(tool2)

    # Get schemas
    schemas = registry.to_openai_schemas()

    # Should have 2 schemas
    assert len(schemas) == 2

    # Check schema structure
    for schema in schemas:
        assert schema["type"] == "function"
        assert "function" in schema
        assert "name" in schema["function"]
        assert "description" in schema["function"]
        assert "parameters" in schema["function"]


def test_tool_registry_to_openai_schemas_empty():
    """Test getting schemas when registry is empty."""
    registry = ToolRegistry()
    registry.clear()

    schemas = registry.to_openai_schemas()
    assert len(schemas) == 0


def test_tool_registry_clear():
    """Test clearing the registry."""
    registry = ToolRegistry()
    registry.clear()

    # Register tools
    tool1 = DummyTool()
    tool2 = AnotherTool()
    registry.register(tool1)
    registry.register(tool2)

    # Verify tools are registered
    assert len(registry.get_all()) == 2

    # Clear registry
    registry.clear()

    # Should be empty
    assert len(registry.get_all()) == 0


def test_tool_registry_thread_safety():
    """Test that registry operations are thread-safe."""
    import threading

    registry = ToolRegistry()
    registry.clear()

    errors = []

    def register_tool(i):
        try:
            # Create unique tool instances
            class UniqueTool(Tool):
                @property
                def name(self):
                    return f"tool_{i}"

                @property
                def description(self):
                    return f"Tool {i}"

                @property
                def parameters(self):
                    return {"type": "object", "properties": {}}

                async def execute(self, **kwargs):
                    return f"Tool {i}"

            tool = UniqueTool()
            registry.register(tool)
        except Exception as e:
            errors.append(e)

    # Create multiple threads
    threads = []
    for i in range(10):
        t = threading.Thread(target=register_tool, args=(i,))
        threads.append(t)
        t.start()

    # Wait for all threads
    for t in threads:
        t.join()

    # Should have no errors
    assert len(errors) == 0

    # Should have all 10 tools
    assert len(registry.get_all()) == 10
