"""Unit tests for ReadFileTool."""

import pytest
import tempfile
from pathlib import Path
from fusion.tools.read_file import ReadFileTool


@pytest.mark.asyncio
async def test_read_existing_file():
    """Test reading an existing file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test file
        test_file = Path(tmpdir) / "test.txt"
        test_content = "Hello, Fusion!"
        test_file.write_text(test_content)

        # Test reading
        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.txt")

        assert result == test_content


@pytest.mark.asyncio
async def test_read_nonexistent_file():
    """Test reading a non-existent file returns error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="nonexistent.txt")

        assert "error" in result.lower()
        assert "does not exist" in result.lower()


@pytest.mark.asyncio
async def test_read_with_path_traversal():
    """Test that path traversal is rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="../../../etc/passwd")

        assert "error" in result.lower() or "denied" in result.lower()


@pytest.mark.asyncio
async def test_read_absolute_path():
    """Test that absolute paths outside workdir are rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="/etc/passwd")

        assert "error" in result.lower() or "denied" in result.lower()


@pytest.mark.asyncio
async def test_read_directory():
    """Test reading a directory returns error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create subdirectory
        subdir = Path(tmpdir) / "subdir"
        subdir.mkdir()

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="subdir")

        assert "error" in result.lower()
        assert "not a file" in result.lower()


@pytest.mark.asyncio
async def test_read_binary_file():
    """Test reading a binary file returns appropriate error."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create binary file
        binary_file = Path(tmpdir) / "test.bin"
        binary_file.write_bytes(b"\x00\x01\x02\x03\xff\xfe")

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.bin")

        assert "error" in result.lower()
        assert "binary" in result.lower()


@pytest.mark.asyncio
async def test_read_nested_file():
    """Test reading a file in a nested directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create nested file
        nested_dir = Path(tmpdir) / "a" / "b" / "c"
        nested_dir.mkdir(parents=True)
        nested_file = nested_dir / "deep.txt"
        nested_file.write_text("Deep content")

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="a/b/c/deep.txt")

        assert result == "Deep content"


@pytest.mark.asyncio
async def test_read_unicode_content():
    """Test reading a file with unicode content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create file with unicode content
        test_file = Path(tmpdir) / "unicode.txt"
        unicode_content = "Hello 世界! 🚀 Émoji"
        test_file.write_text(unicode_content, encoding='utf-8')

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="unicode.txt")

        assert result == unicode_content


@pytest.mark.asyncio
async def test_read_empty_file():
    """Test reading an empty file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create empty file
        test_file = Path(tmpdir) / "empty.txt"
        test_file.write_text("")

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="empty.txt")

        assert result == ""


@pytest.mark.asyncio
async def test_read_large_file():
    """Test reading a large file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create large file (1MB)
        test_file = Path(tmpdir) / "large.txt"
        large_content = "A" * (1024 * 1024)
        test_file.write_text(large_content)

        tool = ReadFileTool(workdir=tmpdir)
        result = await tool.execute(path="large.txt")

        assert result == large_content


def test_tool_properties():
    """Test that tool properties are correct."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = ReadFileTool(workdir=tmpdir)

        assert tool.name == "read_file"
        assert "read" in tool.description.lower()
        assert "path" in tool.parameters["properties"]
        assert "path" in tool.parameters["required"]


def test_to_openai_schema():
    """Test OpenAI schema generation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = ReadFileTool(workdir=tmpdir)
        schema = tool.to_openai_schema()

        assert schema["type"] == "function"
        assert schema["function"]["name"] == "read_file"
        assert "description" in schema["function"]
        assert "parameters" in schema["function"]
