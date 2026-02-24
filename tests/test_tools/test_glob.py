"""Unit tests for GlobTool."""

import pytest
import tempfile
from pathlib import Path
from fusion.tools.glob import GlobTool


@pytest.mark.asyncio
async def test_glob_simple_pattern():
    """Test simple glob pattern matching."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test files
        Path(tmpdir, "file1.py").touch()
        Path(tmpdir, "file2.py").touch()
        Path(tmpdir, "file3.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="*.py")

        # Check matches
        assert "file1.py" in result
        assert "file2.py" in result
        assert "file3.txt" not in result


@pytest.mark.asyncio
async def test_glob_recursive_pattern():
    """Test recursive glob pattern matching."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create nested structure
        Path(tmpdir, "file1.py").touch()
        Path(tmpdir, "subdir").mkdir()
        Path(tmpdir, "subdir/file2.py").touch()
        Path(tmpdir, "subdir/nested").mkdir()
        Path(tmpdir, "subdir/nested/file3.py").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="**/*.py")

        # Check all Python files are found
        assert "file1.py" in result
        assert "subdir/file2.py" in result or "subdir\\file2.py" in result
        assert "subdir/nested/file3.py" in result or "subdir\\nested\\file3.py" in result


@pytest.mark.asyncio
async def test_glob_no_matches():
    """Test glob with no matches."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create some files
        Path(tmpdir, "file1.txt").touch()
        Path(tmpdir, "file2.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="*.py")

        # Check no matches message
        assert "no files found" in result.lower()


@pytest.mark.asyncio
async def test_glob_exact_filename():
    """Test glob with exact filename."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test file
        Path(tmpdir, "specific.txt").touch()
        Path(tmpdir, "other.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="specific.txt")

        # Check only specific file is matched
        assert "specific.txt" in result
        assert "other.txt" not in result


@pytest.mark.asyncio
async def test_glob_question_mark_pattern():
    """Test glob with ? wildcard."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test files
        Path(tmpdir, "file1.txt").touch()
        Path(tmpdir, "file2.txt").touch()
        Path(tmpdir, "file10.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="file?.txt")

        # Check single character matches
        assert "file1.txt" in result
        assert "file2.txt" in result
        assert "file10.txt" not in result


@pytest.mark.asyncio
async def test_glob_bracket_pattern():
    """Test glob with [] character class."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test files
        Path(tmpdir, "file1.txt").touch()
        Path(tmpdir, "file2.txt").touch()
        Path(tmpdir, "file3.txt").touch()
        Path(tmpdir, "file4.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="file[12].txt")

        # Check character class matches
        assert "file1.txt" in result
        assert "file2.txt" in result
        assert "file3.txt" not in result
        assert "file4.txt" not in result


@pytest.mark.asyncio
async def test_glob_nested_directories():
    """Test glob in nested directory structure."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create nested structure
        nested = Path(tmpdir, "a/b/c")
        nested.mkdir(parents=True)
        Path(tmpdir, "a/file1.txt").touch()
        Path(tmpdir, "a/b/file2.txt").touch()
        Path(tmpdir, "a/b/c/file3.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="a/**/*.txt")

        # Check all nested files are found
        assert "file1.txt" in result
        assert "file2.txt" in result
        assert "file3.txt" in result


@pytest.mark.asyncio
async def test_glob_multiple_extensions():
    """Test glob matching multiple file extensions."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test files
        Path(tmpdir, "file1.py").touch()
        Path(tmpdir, "file2.js").touch()
        Path(tmpdir, "file3.txt").touch()

        tool = GlobTool(workdir=tmpdir)

        # Match Python files
        result_py = await tool.execute(pattern="*.py")
        assert "file1.py" in result_py
        assert "file2.js" not in result_py

        # Match JavaScript files
        result_js = await tool.execute(pattern="*.js")
        assert "file2.js" in result_js
        assert "file1.py" not in result_js


@pytest.mark.asyncio
async def test_glob_hidden_files():
    """Test glob with hidden files (dotfiles)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create hidden and normal files
        Path(tmpdir, ".hidden").touch()
        Path(tmpdir, "visible.txt").touch()

        tool = GlobTool(workdir=tmpdir)

        # Match all files
        result_all = await tool.execute(pattern="*")
        # Hidden files may or may not be included depending on glob behavior

        # Match hidden files explicitly
        result_hidden = await tool.execute(pattern=".*")
        assert ".hidden" in result_hidden


@pytest.mark.asyncio
async def test_glob_empty_directory():
    """Test glob in empty directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="*.txt")

        # Check no files found
        assert "no files found" in result.lower()


@pytest.mark.asyncio
async def test_glob_sorted_output():
    """Test that glob output is sorted."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create files in random order
        Path(tmpdir, "zebra.txt").touch()
        Path(tmpdir, "apple.txt").touch()
        Path(tmpdir, "banana.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="*.txt")

        # Check files are in sorted order
        lines = result.strip().split("\n")
        assert lines == sorted(lines)


@pytest.mark.asyncio
async def test_glob_relative_paths():
    """Test that glob returns relative paths."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create nested file
        nested = Path(tmpdir, "subdir")
        nested.mkdir()
        Path(tmpdir, "subdir/file.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="**/*.txt")

        # Check path is relative (doesn't contain tmpdir)
        assert tmpdir not in result
        assert "subdir" in result or "subdir\\file.txt" in result


@pytest.mark.asyncio
async def test_glob_security_boundary():
    """Test that glob respects workspace boundary."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create file in workdir
        Path(tmpdir, "inside.txt").touch()

        tool = GlobTool(workdir=tmpdir)
        result = await tool.execute(pattern="*")

        # Only inside files should be returned
        assert "inside.txt" in result

        # Should not escape to parent directory
        assert ".." not in result
        assert Path(tmpdir).parent.name not in result


def test_tool_properties():
    """Test that tool properties are correct."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = GlobTool(workdir=tmpdir)

        assert tool.name == "glob"
        assert "find" in tool.description.lower() or "pattern" in tool.description.lower()
        assert "pattern" in tool.parameters["properties"]
        assert "pattern" in tool.parameters["required"]


def test_to_openai_schema():
    """Test OpenAI schema generation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tool = GlobTool(workdir=tmpdir)
        schema = tool.to_openai_schema()

        assert schema["type"] == "function"
        assert schema["function"]["name"] == "glob"
        assert "description" in schema["function"]
        assert "parameters" in schema["function"]
