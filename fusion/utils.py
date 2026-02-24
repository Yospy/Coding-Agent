"""
Security utilities for Fusion agent.

This module provides functions for validating file paths to prevent
directory traversal attacks and ensure operations stay within the workspace.
"""

from pathlib import Path
from typing import Union


def is_safe_path(target_path: Union[str, Path], workdir: Union[str, Path]) -> bool:
    """
    Check if a target path is safe to access within the given working directory.

    A path is considered safe if:
    - It resolves to a location within the working directory
    - It doesn't use symlinks to escape the working directory
    - It doesn't contain directory traversal attempts that escape workdir

    Args:
        target_path: The path to validate (can be relative or absolute)
        workdir: The working directory that constrains access

    Returns:
        True if the path is safe to access, False otherwise

    Examples:
        >>> is_safe_path("file.txt", "/workspace")
        True

        >>> is_safe_path("./subdir/file.txt", "/workspace")
        True

        >>> is_safe_path("subdir/../file.txt", "/workspace")
        True

        >>> is_safe_path("/etc/passwd", "/workspace")
        False

        >>> is_safe_path("../../../etc/passwd", "/workspace")
        False
    """
    try:
        # Convert to Path objects and resolve to absolute paths
        workdir_path = Path(workdir).resolve()
        target_path_obj = Path(target_path)

        # If target is absolute, resolve it directly
        # If target is relative, resolve it relative to workdir
        if target_path_obj.is_absolute():
            resolved_target = target_path_obj.resolve()
        else:
            resolved_target = (workdir_path / target_path_obj).resolve()

        # Check if the resolved target is within the working directory
        # This handles symlinks and .. traversal attempts
        try:
            resolved_target.relative_to(workdir_path)
            return True
        except ValueError:
            # relative_to raises ValueError if resolved_target is not relative to workdir_path
            return False

    except (OSError, RuntimeError):
        # Handle various path resolution errors (e.g., too many symlinks)
        return False


def resolve_safe_path(target_path: Union[str, Path], workdir: Union[str, Path]) -> Path:
    """
    Resolve a target path and validate it's within the working directory.

    This function resolves the target path to an absolute path and ensures
    it stays within the working directory boundaries. It's the recommended
    way to handle user-provided paths in Fusion tools.

    Args:
        target_path: The path to resolve and validate
        workdir: The working directory that constrains access

    Returns:
        The resolved absolute Path object

    Raises:
        ValueError: If the path is outside the working directory or invalid

    Examples:
        >>> workdir = Path("/workspace")
        >>> resolve_safe_path("file.txt", workdir)
        PosixPath('/workspace/file.txt')

        >>> resolve_safe_path("./subdir/file.txt", workdir)
        PosixPath('/workspace/subdir/file.txt')

        >>> resolve_safe_path("/etc/passwd", workdir)
        Traceback (most recent call last):
            ...
        ValueError: Path '/etc/passwd' is outside working directory '/workspace'

        >>> resolve_safe_path("../../../etc/passwd", workdir)
        Traceback (most recent call last):
            ...
        ValueError: Path '/etc/passwd' is outside working directory '/workspace'
    """
    try:
        # Convert to Path objects and resolve to absolute paths
        workdir_path = Path(workdir).resolve()
        target_path_obj = Path(target_path)

        # If target is absolute, resolve it directly
        # If target is relative, resolve it relative to workdir
        if target_path_obj.is_absolute():
            resolved_target = target_path_obj.resolve()
        else:
            resolved_target = (workdir_path / target_path_obj).resolve()

        # Check if the resolved target is within the working directory
        try:
            resolved_target.relative_to(workdir_path)
            return resolved_target
        except ValueError:
            raise ValueError(
                f"Path '{resolved_target}' is outside working directory '{workdir_path}'"
            )

    except (OSError, RuntimeError) as e:
        raise ValueError(f"Invalid path '{target_path}': {e}")


def get_relative_path(target_path: Union[str, Path], workdir: Union[str, Path]) -> Path:
    """
    Get the relative path from workdir to target_path.

    This is useful for displaying paths in a user-friendly format.

    Args:
        target_path: The target path (must be within workdir)
        workdir: The working directory

    Returns:
        The relative path from workdir to target_path

    Raises:
        ValueError: If target_path is outside workdir

    Examples:
        >>> get_relative_path("/workspace/file.txt", "/workspace")
        PosixPath('file.txt')

        >>> get_relative_path("/workspace/subdir/file.txt", "/workspace")
        PosixPath('subdir/file.txt')
    """
    # First ensure the path is safe
    resolved = resolve_safe_path(target_path, workdir)
    workdir_path = Path(workdir).resolve()

    return resolved.relative_to(workdir_path)
