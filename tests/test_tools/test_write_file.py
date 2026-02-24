"""Unit tests for WriteFileTool."""

import pytest
import tempfile
from pathlib import Path
from fusion.tools.write_file import WriteFileTool


@pytest.mark.asyncio
async def test_write_new_file():
    """Test writing a new file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.txt", content="Hello, World!")

        # Check success message
        assert "success" in result.lower() or "written" in result.lower()

        # Check file was created with correct content
        test_file = Path(tmpdir) / "test.txt"
        assert test_file.exists()
        assert test_file.read_text() == "Hello, World!"


@pytest.mark.asyncio
async def test_write_overwrite_existing_file():
    """Test overwriting an existing file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create initial file
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("Old content")

        # Overwrite file
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.txt", content="New content")

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check file was overwritten
        assert test_file.read_text() == "New content"


@pytest.mark.asyncio
async def test_write_creates_nested_directories():
    """Test that writing creates parent directories automatically."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(
            path="a/b/c/nested.txt",
            content="Nested content"
        )

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check nested file was created
        nested_file = Path(tmpdir) / "a" / "b" / "c" / "nested.txt"
        assert nested_file.exists()
        assert nested_file.read_text() == "Nested content"


@pytest.mark.asyncio
async def test_write_with_path_traversal():
    """Test that path traversal is rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(
            path="../../../tmp/escape.txt",
            content="Bad content"
        )

        # Check error
        assert "error" in result.lower() or "denied" in result.lower()

        # Check file was not created outside workdir
        escape_file = Path("/tmp/escape.txt")
        assert not escape_file.exists()


@pytest.mark.asyncio
async def test_write_absolute_path():
    """Test that absolute paths outside workdir are rejected."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(
            path="/tmp/absolute.txt",
            content="Bad content"
        )

        # Check error
        assert "error" in result.lower() or "denied" in result.lower()


@pytest.mark.asyncio
async def test_write_unicode_content():
    """Test writing unicode content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        unicode_content = "Hello 世界! 🚀 Émoji"

        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="unicode.txt", content=unicode_content)

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check content
        test_file = Path(tmpdir) / "unicode.txt"
        assert test_file.read_text(encoding='utf-8') == unicode_content


@pytest.mark.asyncio
async def test_write_empty_content():
    """Test writing empty content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="empty.txt", content="")

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check file was created empty
        test_file = Path(tmpdir) / "empty.txt"
        assert test_file.exists()
        assert test_file.read_text() == ""


@pytest.mark.asyncio
async def test_write_large_content():
    """Test writing large content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        large_content = "A" * (1024 * 1024)  # 1MB

        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="large.txt", content=large_content)

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check content
        test_file = Path(tmpdir) / "large.txt"
        assert test_file.read_text() == large_content


@pytest.mark.asyncio
async def test_write_multiline_content():
    """Test writing multiline content."""
    with tempfile.TemporaryDirectory() as tmpdir:
        multiline_content = "Line 1\nLine 2\nLine 3\n"

        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="multiline.txt", content=multiline_content)

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check content
        test_file = Path(tmpdir) / "multiline.txt"
        assert test_file.read_text() == multiline_content


@pytest.mark.asyncio
async def test_write_with_special_characters_in_filename():
    """Test writing to file with special characters in name."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(
            path="test-file_2024.txt",
            content="Special name"
        )

        # Check success
        assert "success" in result.lower() or "written" in result.lower()

        # Check file was created
        test_file = Path(tmpdir) / "test-file_2024.txt"
        assert test_file.exists()


@pytest.mark.asyncio
async def test_write_reports_character_count():
    """Test that write result includes character count."""
    with tempfile.TemporaryDirectory() as tmpdir:
        content = "Hello, World!"

        tool = WriteFileTool(workdir=tmpdir)
        result = await tool.execute(path="test.txt", content=content)

        # Check that result contains character count
        assert str(len(content)) in result


def test_tool_properties():
    """Test that tool properties are correct."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)

        assert tool.name == "write_file"
        assert "write" in tool.description.lower()
        assert "path" in tool.parameters["properties"]
        assert "content" in tool.parameters["properties"]
        assert "path" in tool.parameters["required"]
        assert "content" in tool.parameters["required"]


def test_to_openai_schema():
    """Test OpenAI schema generation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = WriteFileTool(workdir=tmpdir)
        schema = tool.to_openai_schema()

        assert schema["type"] == "function"
        assert schema["function"]["name"] == "write_file"
        assert "description" in schema["function"]
        assert "parameters" in schema["function"]
