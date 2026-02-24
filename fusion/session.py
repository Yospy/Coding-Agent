"""
Fusion - Session Management & Persistence

This module handles:
1. Session storage (chat.md, summary.md)
2. Summary generation using LLM
3. Session resumption with context restoration
4. Location-independent session management
"""

import re
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional


# ============================================================================
# Session Storage
# ============================================================================

class SessionStorage:
    """
    Manages session persistence to disk.

    Features:
    - Auto-generates UUID session IDs
    - Creates .fusion/sessions/<session_id>/ directory structure
    - Manages chat.md and summary.md files
    - Location-independent (works from any directory)
    """

    def __init__(self, workdir: str, session_id: Optional[str] = None):
        """
        Initialize session storage.

        Args:
            workdir: Working directory (usually current directory)
            session_id: Optional session ID. If None, generates new UUID
        """
        self.workdir = Path(workdir).resolve()
        self.session_id = session_id or str(uuid.uuid4())

        # Define paths
        self.session_dir = self.workdir / ".fusion" / "sessions" / self.session_id
        self.chat_file = self.session_dir / "chat.md"
        self.summary_file = self.session_dir / "summary.md"

    def ensure_directories(self) -> None:
        """Create .fusion directory structure if it doesn't exist."""
        self.session_dir.mkdir(parents=True, exist_ok=True)

    def exists(self) -> bool:
        """
        Check if this session already exists on disk.

        Returns:
            True if session directory exists, False otherwise
        """
        return self.session_dir.exists()

    @staticmethod
    def list_sessions(workdir: str) -> list[str]:
        """
        List all session IDs in the given workdir.

        Args:
            workdir: Working directory to search for sessions

        Returns:
            List of session ID strings
        """
        sessions_dir = Path(workdir).resolve() / ".fusion" / "sessions"

        if not sessions_dir.exists():
            return []

        # List directories that look like UUIDs or valid session IDs
        session_ids = []
        for path in sessions_dir.iterdir():
            if path.is_dir():
                session_ids.append(path.name)

        return sorted(session_ids)

    # ========================================================================
    # Chat History Management (Task 5.2)
    # ========================================================================

    def append_turn(
        self,
        turn_number: int,
        user_input: str,
        assistant_response: str,
        tool_calls: Optional[list] = None
    ) -> None:
        """
        Append a conversation turn to chat.md.

        Format:
            ## Turn {N} — {ISO 8601 timestamp}

            **User:**
            {user message}

            **Assistant:**
            {assistant response}

            **Tools:**
            - `tool_name`: `truncated_input` → exit 0 (N lines)

        Args:
            turn_number: Turn number (1-indexed)
            user_input: User's message
            assistant_response: Assistant's response
            tool_calls: Optional list of tool call dictionaries
        """
        # Ensure directory exists
        self.ensure_directories()

        # Create file with header if this is the first turn
        if not self.chat_file.exists():
            header = f"# Chat History - Session {self.session_id}\n\n"
            header += f"Created: {datetime.now().isoformat()}\n\n"
            self.chat_file.write_text(header, encoding='utf-8')

        # Build turn content
        timestamp = datetime.now().isoformat()
        content = f"## Turn {turn_number} — {timestamp}\n\n"

        # User section
        content += "**User:**\n"
        content += f"{user_input}\n\n"

        # Assistant section
        content += "**Assistant:**\n"
        content += f"{assistant_response}\n\n"

        # Tools section (if tool calls exist)
        if tool_calls:
            content += "**Tools:**\n"
            for tool_call in tool_calls:
                tool_name = tool_call.get('function', {}).get('name', 'unknown')

                # Get tool arguments (truncate if too long)
                args = tool_call.get('function', {}).get('arguments', '{}')
                if len(args) > 100:
                    args = args[:97] + "..."

                # Get result from tool_call if available
                result = tool_call.get('result', 'pending')
                if isinstance(result, str) and len(result) > 200:
                    lines = result.count('\n') + 1
                    result = f"exit 0 ({lines} lines)"

                content += f"- `{tool_name}`: `{args}` → {result}\n"
            content += "\n"

        # Append to file
        with self.chat_file.open('a', encoding='utf-8') as f:
            f.write(content)

    # ========================================================================
    # Summary Management (Task 5.4)
    # ========================================================================

    def read_summary(self) -> str:
        """
        Read the current session summary.

        Returns:
            Summary content, or empty string if file doesn't exist
        """
        if not self.summary_file.exists():
            return ""

        try:
            return self.summary_file.read_text(encoding='utf-8')
        except Exception as e:
            print(f"Warning: Failed to read summary: {e}")
            return ""

    def write_summary(self, content: str) -> None:
        """
        Write/overwrite the session summary.

        Args:
            content: Summary content to write
        """
        # Ensure directory exists
        self.ensure_directories()

        # Write with timestamp header
        timestamp = datetime.now().isoformat()
        full_content = f"# Session Summary\n\n"
        full_content += f"Last updated: {timestamp}\n\n"
        full_content += f"{content}\n"

        try:
            self.summary_file.write_text(full_content, encoding='utf-8')
        except Exception as e:
            print(f"Warning: Failed to write summary: {e}")

    # ========================================================================
    # Session Resume Support (Task 5.6)
    # ========================================================================

    def get_recent_turns(self, n: int = 10) -> list[dict]:
        """
        Parse chat.md and extract the last N turns.

        Args:
            n: Number of recent turns to extract

        Returns:
            List of message dictionaries in OpenAI format
        """
        if not self.chat_file.exists():
            return []

        try:
            content = self.chat_file.read_text(encoding='utf-8')
            return self._parse_chat_history(content, n)
        except UnicodeDecodeError:
            # File is corrupted - backup and reset
            print(f"Warning: Chat history corrupted, creating backup and starting fresh")
            self._backup_and_reset_chat()
            return []
        except Exception as e:
            print(f"Warning: Failed to parse chat history: {e}")
            return []

    def _backup_and_reset_chat(self) -> None:
        """
        Backup corrupted chat file and create fresh one.

        Creates a backup with timestamp suffix before resetting.
        """
        if not self.chat_file.exists():
            return

        try:
            # Create backup filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = self.session_dir / f"chat.md.corrupted.{timestamp}"

            # Move corrupted file to backup
            self.chat_file.rename(backup_path)
            print(f"  Backup saved to: {backup_path.name}")

        except Exception as e:
            print(f"  Warning: Could not backup corrupted file: {e}")
            # Try to just remove the corrupted file
            try:
                self.chat_file.unlink()
            except Exception:
                pass

    def _parse_chat_history(self, content: str, max_turns: int) -> list[dict]:
        """
        Parse chat.md markdown into message dictionaries.

        Args:
            content: Full chat.md content
            max_turns: Maximum number of turns to extract

        Returns:
            List of message dictionaries
        """
        messages = []

        # Split by turn headers
        turn_pattern = r'## Turn \d+ — .+?\n\n'
        turns = re.split(turn_pattern, content)

        # Skip the header (first element)
        turns = turns[1:] if len(turns) > 1 else []

        # Take last N turns
        turns = turns[-max_turns:] if len(turns) > max_turns else turns

        for turn_content in turns:
            # Extract user message
            user_match = re.search(r'\*\*User:\*\*\n(.+?)\n\n', turn_content, re.DOTALL)
            if user_match:
                messages.append({
                    "role": "user",
                    "content": user_match.group(1).strip()
                })

            # Extract assistant message
            assistant_match = re.search(r'\*\*Assistant:\*\*\n(.+?)(?:\n\n|\Z)', turn_content, re.DOTALL)
            if assistant_match:
                messages.append({
                    "role": "assistant",
                    "content": assistant_match.group(1).strip()
                })

        return messages


# ============================================================================
# Summary Generation (Task 5.3)
# ============================================================================

class SummaryGenerator:
    """
    Generates and updates session summaries using LLM.

    Features:
    - Uses OpenAI client for summary generation
    - Follows specific prompt template
    - Max 300 words output
    - Graceful error handling (returns existing summary on failure)
    """

    def __init__(self, openai_client):
        """
        Initialize summary generator.

        Args:
            openai_client: OpenAIClient instance from fusion.agent
        """
        self.client = openai_client

    async def generate_summary(
        self,
        existing_summary: str,
        user_input: str,
        assistant_response: str,
        tool_calls: Optional[list] = None
    ) -> str:
        """
        Generate or update session summary based on the latest turn.

        Args:
            existing_summary: Current summary (or empty string)
            user_input: Latest user message
            assistant_response: Latest assistant response
            tool_calls: Optional list of tool calls

        Returns:
            Updated summary (max 300 words)
        """
        # Build tool summary
        tool_summary = "None"
        if tool_calls:
            tool_names = []
            for tc in tool_calls:
                name = tc.get('function', {}).get('name', 'unknown')
                result = tc.get('result', 'pending')
                # Simplify result
                if isinstance(result, str):
                    if 'Error' in result or 'error' in result:
                        status = '❌'
                    else:
                        status = '✓'
                else:
                    status = '?'
                tool_names.append(f"{name} ({status})")
            tool_summary = ", ".join(tool_names)

        # Build prompt
        prompt = f"""Based on the conversation so far, update this session summary.
Keep it concise (max 300 words).

Current summary:
{existing_summary or "No summary yet."}

Latest turn:
User: {user_input[:500]}
Assistant: {assistant_response[:500]}
Tools used: {tool_summary}

Write an updated summary covering:
1. Main goal/task
2. Key decisions made
3. Important files created/modified
4. Current progress
5. Immediate next steps (if any)

Output only the summary, no preamble."""

        try:
            # Create completion (non-streaming for summary)
            response = await self.client.create_completion(
                messages=[{"role": "user", "content": prompt}],
                tools=None,
                stream=False,
                max_tokens=500
            )

            # Extract summary from response
            if hasattr(response, 'choices') and len(response.choices) > 0:
                summary = response.choices[0].message.content
                return summary.strip()
            else:
                # Fallback if response format unexpected
                print("Warning: Unexpected response format from summary generation")
                return existing_summary

        except Exception as e:
            # On error, return existing summary
            print(f"Warning: Summary generation failed: {e}")
            return existing_summary
