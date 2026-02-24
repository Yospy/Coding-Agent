"""
Unit tests for fusion.utils module.

Tests path validation utilities to ensure security against directory traversal attacks.
"""

import pytest
from pathlib import Path
import tempfile
import os
from fusion.utils import is_safe_path, resolve_safe_path, get_relative_path


class TestIsSafePath:
    """Test cases for is_safe_path function."""

    def test_relative_path_within_workdir(self):
        """Test that relative paths within workdir are allowed."""
        workdir = "/workspace"
        assert is_safe_path("file.txt", workdir) is True
        assert is_safe_path("./file.txt", workdir) is True
        assert is_safe_path("subdir/file.txt", workdir) is True
        assert is_safe_path("./subdir/file.txt", workdir) is True

    def test_relative_path_with_parent_within_workdir(self):
        """Test that .. traversal staying within workdir is allowed."""
        workdir = "/workspace"
        assert is_safe_path("subdir/../file.txt", workdir) is True
        assert is_safe_path("a/b/../../file.txt", workdir) is True

    def test_absolute_path_within_workdir(self):
        """Test that absolute paths within workdir are allowed."""
        workdir = "/workspace"
        assert is_safe_path("/workspace/file.txt", workdir) is True
        assert is_safe_path("/workspace/subdir/file.txt", workdir) is True

    def test_absolute_path_outside_workdir(self):
        """Test that absolute paths outside workdir are rejected."""
        workdir = "/workspace"
        assert is_safe_path("/etc/passwd", workdir) is False
        assert is_safe_path("/tmp/file.txt", workdir) is False
        assert is_safe_path("/", workdir) is False

    def test_parent_traversal_escape(self):
        """Test that .. traversal escaping workdir is rejected."""
        workdir = "/workspace"
        assert is_safe_path("../etc/passwd", workdir) is False
        assert is_safe_path("../../etc/passwd", workdir) is False
        assert is_safe_path("../../../etc/passwd", workdir) is False
        assert is_safe_path("subdir/../../../etc/passwd", workdir) is False

    def test_with_real_temp_directory(self):
        """Test with a real temporary directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a test file
            test_file = Path(tmpdir) / "test.txt"
            test_file.write_text("test")

            # Should allow access to file in tmpdir
            assert is_safe_path(str(test_file), tmpdir) is True
            assert is_safe_path("test.txt", tmpdir) is True

            # Should reject paths outside tmpdir
            assert is_safe_path("/etc/passwd", tmpdir) is False
            assert is_safe_path("../test.txt", tmpdir) is False

    def test_empty_path(self):
        """Test handling of empty path."""
        workdir = "/workspace"
        assert is_safe_path("", workdir) is True  # Empty path resolves to workdir itself

    def test_dot_path(self):
        """Test handling of . path."""
        workdir = "/workspace"
        assert is_safe_path(".", workdir) is True
        assert is_safe_path("./", workdir) is True


class TestResolveSafePath:
    """Test cases for resolve_safe_path function."""

    def test_relative_path_resolution(self):
        """Test that relative paths resolve correctly."""
        workdir = "/workspace"
        result = resolve_safe_path("file.txt", workdir)
        assert result == Path("/workspace/file.txt")

        result = resolve_safe_path("subdir/file.txt", workdir)
        assert result == Path("/workspace/subdir/file.txt")

    def test_relative_path_with_parent_resolution(self):
        """Test that .. traversal within workdir resolves correctly."""
        workdir = "/workspace"
        result = resolve_safe_path("subdir/../file.txt", workdir)
        assert result == Path("/workspace/file.txt")

    def test_absolute_path_within_workdir(self):
        """Test that absolute paths within workdir resolve correctly."""
        workdir = "/workspace"
        result = resolve_safe_path("/workspace/file.txt", workdir)
        assert result == Path("/workspace/file.txt")

    def test_absolute_path_outside_workdir_raises(self):
        """Test that absolute paths outside workdir raise ValueError."""
        workdir = "/workspace"
        with pytest.raises(ValueError, match="outside working directory"):
            resolve_safe_path("/etc/passwd", workdir)

        with pytest.raises(ValueError, match="outside working directory"):
            resolve_safe_path("/tmp/file.txt", workdir)

    def test_parent_traversal_escape_raises(self):
        """Test that .. traversal escaping workdir raises ValueError."""
        workdir = "/workspace"
        with pytest.raises(ValueError, match="outside working directory"):
            resolve_safe_path("../etc/passwd", workdir)

        with pytest.raises(ValueError, match="outside working directory"):
            resolve_safe_path("../../etc/passwd", workdir)

    def test_with_real_temp_directory(self):
        """Test with a real temporary directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a subdirectory
            subdir = Path(tmpdir) / "subdir"
            subdir.mkdir()

            # Should resolve paths within tmpdir (resolve expected path too for macOS symlink handling)
            result = resolve_safe_path("test.txt", tmpdir)
            assert result == (Path(tmpdir) / "test.txt").resolve()

            result = resolve_safe_path("subdir/test.txt", tmpdir)
            assert result == (Path(tmpdir) / "subdir" / "test.txt").resolve()

            # Should reject paths outside tmpdir
            with pytest.raises(ValueError, match="outside working directory"):
                resolve_safe_path("../test.txt", tmpdir)

    def test_dot_path_resolution(self):
        """Test that . path resolves to workdir."""
        workdir = "/workspace"
        result = resolve_safe_path(".", workdir)
        assert result == Path("/workspace")

    def test_path_object_input(self):
        """Test that Path objects work as input."""
        workdir = Path("/workspace")
        target = Path("file.txt")
        result = resolve_safe_path(target, workdir)
        assert result == Path("/workspace/file.txt")


class TestGetRelativePath:
    """Test cases for get_relative_path function."""

    def test_file_in_workdir_root(self):
        """Test relative path for file in workdir root."""
        workdir = "/workspace"
        target = "/workspace/file.txt"
        result = get_relative_path(target, workdir)
        assert result == Path("file.txt")

    def test_file_in_subdirectory(self):
        """Test relative path for file in subdirectory."""
        workdir = "/workspace"
        target = "/workspace/subdir/file.txt"
        result = get_relative_path(target, workdir)
        assert result == Path("subdir/file.txt")

    def test_file_outside_workdir_raises(self):
        """Test that paths outside workdir raise ValueError."""
        workdir = "/workspace"
        target = "/etc/passwd"
        with pytest.raises(ValueError, match="outside working directory"):
            get_relative_path(target, workdir)

    def test_with_relative_input(self):
        """Test with relative path input."""
        workdir = "/workspace"
        target = "subdir/file.txt"
        result = get_relative_path(target, workdir)
        assert result == Path("subdir/file.txt")

    def test_workdir_itself(self):
        """Test relative path for workdir itself."""
        workdir = "/workspace"
        target = "/workspace"
        result = get_relative_path(target, workdir)
        assert result == Path(".")


class TestIntegrationScenarios:
    """Integration tests for common usage scenarios."""

    def test_typical_file_operation_workflow(self):
        """Test a typical workflow of validating and resolving paths."""
        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)

            # User wants to access "project/src/main.py"
            user_path = "project/src/main.py"

            # First check if it's safe
            assert is_safe_path(user_path, workdir) is True

            # Then resolve to absolute path (resolve expected path too for macOS symlink handling)
            resolved = resolve_safe_path(user_path, workdir)
            assert resolved == (workdir / "project" / "src" / "main.py").resolve()

            # Get display-friendly relative path
            relative = get_relative_path(resolved, workdir)
            assert relative == Path("project/src/main.py")

    def test_malicious_path_attempt(self):
        """Test that malicious path attempts are properly blocked."""
        with tempfile.TemporaryDirectory() as tmpdir:
            workdir = Path(tmpdir)

            # Attacker tries to escape workdir
            malicious_paths = [
                "../../../etc/passwd",
                "/etc/passwd",
                "subdir/../../../etc/passwd",
            ]

            for malicious_path in malicious_paths:
                # Should be detected as unsafe
                assert is_safe_path(malicious_path, workdir) is False

                # Should raise when trying to resolve
                with pytest.raises(ValueError, match="outside working directory"):
                    resolve_safe_path(malicious_path, workdir)
