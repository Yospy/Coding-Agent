"""
Fusion - Logging Configuration

Provides secure logging with:
- API key sanitization (masks sk-*** patterns)
- Configurable log levels (debug mode)
- Optional file logging
- Structured output format
"""

import logging
import re
import sys
from pathlib import Path
from typing import Optional


class SanitizingFilter(logging.Filter):
    """
    Logging filter that masks sensitive information.

    Masks patterns that look like API keys:
    - OpenAI keys: sk-... → sk-***
    - Generic secrets: key=... → key=***
    """

    # Patterns to sanitize
    PATTERNS = [
        # OpenAI API keys
        (re.compile(r'sk-[a-zA-Z0-9]{20,}'), 'sk-***'),
        # Generic API key patterns
        (re.compile(r'(api[_-]?key["\s:=]+)["\']?([a-zA-Z0-9-_]{16,})["\']?', re.IGNORECASE), r'\1***'),
        # Bearer tokens
        (re.compile(r'(Bearer\s+)[a-zA-Z0-9-_.]+', re.IGNORECASE), r'\1***'),
        # Authorization headers
        (re.compile(r'(Authorization["\s:=]+)["\']?([a-zA-Z0-9-_.]+)["\']?', re.IGNORECASE), r'\1***'),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        """
        Filter and sanitize log record.

        Args:
            record: Log record to filter

        Returns:
            Always True (record is always included, just sanitized)
        """
        # Sanitize the message
        if record.msg:
            record.msg = self._sanitize(str(record.msg))

        # Sanitize args if present
        if record.args:
            sanitized_args = []
            for arg in record.args:
                if isinstance(arg, str):
                    sanitized_args.append(self._sanitize(arg))
                else:
                    sanitized_args.append(arg)
            record.args = tuple(sanitized_args)

        return True

    def _sanitize(self, text: str) -> str:
        """Apply all sanitization patterns to text."""
        for pattern, replacement in self.PATTERNS:
            text = pattern.sub(replacement, text)
        return text


class ColoredFormatter(logging.Formatter):
    """
    Formatter that adds colors for terminal output.

    Colors:
    - DEBUG: Cyan
    - INFO: Green
    - WARNING: Yellow
    - ERROR: Red
    - CRITICAL: Bold Red
    """

    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[1;31m', # Bold Red
    }
    RESET = '\033[0m'

    def __init__(self, fmt: str = None, use_colors: bool = True):
        super().__init__(fmt or '%(asctime)s [%(levelname)s] %(name)s: %(message)s')
        self.use_colors = use_colors

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with optional colors."""
        formatted = super().format(record)

        if self.use_colors and record.levelname in self.COLORS:
            color = self.COLORS[record.levelname]
            formatted = f"{color}{formatted}{self.RESET}"

        return formatted


def setup_logging(
    debug: bool = False,
    log_file: Optional[str] = None,
    name: str = "fusion"
) -> logging.Logger:
    """
    Configure logging for Fusion.

    Args:
        debug: Enable debug level logging
        log_file: Optional path to log file
        name: Logger name (default: "fusion")

    Returns:
        Configured logger instance

    Example:
        logger = setup_logging(debug=True)
        logger.debug("Detailed info here")
        logger.info("Normal operation")
        logger.warning("Something unexpected")
        logger.error("Something failed")
    """
    # Get or create logger
    logger = logging.getLogger(name)

    # Set level based on debug flag
    level = logging.DEBUG if debug else logging.INFO
    logger.setLevel(level)

    # Clear existing handlers (prevents duplicate logs)
    logger.handlers.clear()

    # Add sanitizing filter
    sanitizer = SanitizingFilter()

    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(ColoredFormatter(use_colors=sys.stderr.isatty()))
    console_handler.addFilter(sanitizer)
    logger.addHandler(console_handler)

    # File handler (if specified)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_path, encoding='utf-8')
        file_handler.setLevel(level)
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
        ))
        file_handler.addFilter(sanitizer)
        logger.addHandler(file_handler)

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


def get_logger(name: str = "fusion") -> logging.Logger:
    """
    Get a logger instance by name.

    Args:
        name: Logger name (use dot notation for hierarchy, e.g., "fusion.agent")

    Returns:
        Logger instance

    Example:
        logger = get_logger("fusion.tools")
        logger.debug("Tool operation")
    """
    return logging.getLogger(name)
