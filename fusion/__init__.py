"""Fusion - Agentic Coding CLI Assistant

An AI-powered coding assistant with Docker sandboxing for secure command execution.
"""

import importlib.metadata

try:
    __version__ = importlib.metadata.version("fusion")
except importlib.metadata.PackageNotFoundError:
    __version__ = "0.1.0"  # Fallback for development mode

__all__ = ["__version__"]
