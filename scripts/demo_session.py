#!/usr/bin/env python3
"""
Demo script to create a session and show where files are stored.
"""

import sys
from pathlib import Path

# Add fusion to path
sys.path.insert(0, str(Path(__file__).parent))

from fusion.session import SessionStorage

def main():
    print("=" * 70)
    print("Session Management Demo - Creating a Live Session")
    print("=" * 70)
    print()

    # 1. Create a session storage
    workdir = Path(__file__).parent
    storage = SessionStorage(workdir=str(workdir), session_id="demo-session-2024")

    print(f"📂 Working Directory: {workdir}")
    print(f"🆔 Session ID: {storage.session_id}")
    print(f"📁 Session Directory: {storage.session_dir}")
    print()

    # 2. Ensure directories exist
    storage.ensure_directories()
    print("✅ Created .fusion directory structure")
    print()

    # 3. Write some conversation turns
    print("💬 Writing conversation turns to chat.md...")

    storage.append_turn(
        turn_number=1,
        user_input="Hello! Can you help me create a Python function to calculate factorial?",
        assistant_response="Of course! I'll create a factorial function for you. Let me write it to a file.",
        tool_calls=[
            {
                "function": {
                    "name": "write_file",
                    "arguments": '{"path": "factorial.py", "content": "def factorial(n):\\n    if n <= 1:\\n        return 1\\n    return n * factorial(n-1)"}'
                },
                "result": "File written successfully: factorial.py"
            }
        ]
    )
    print("  ✓ Turn 1 added")

    storage.append_turn(
        turn_number=2,
        user_input="Great! Can you add error handling to this function?",
        assistant_response="I'll add error handling to validate the input and handle edge cases.",
        tool_calls=[
            {
                "function": {
                    "name": "write_file",
                    "arguments": '{"path": "factorial.py", "content": "updated content with error handling"}'
                },
                "result": "File updated successfully"
            }
        ]
    )
    print("  ✓ Turn 2 added")

    storage.append_turn(
        turn_number=3,
        user_input="Can you show me the file?",
        assistant_response="Here's the current content of factorial.py:\n\n```python\ndef factorial(n):\n    if not isinstance(n, int):\n        raise TypeError('Input must be an integer')\n    if n < 0:\n        raise ValueError('Input must be non-negative')\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)\n```",
        tool_calls=[
            {
                "function": {
                    "name": "read_file",
                    "arguments": '{"path": "factorial.py"}'
                },
                "result": "def factorial(n):\n    if not isinstance(n, int):\n        raise TypeError('Input must be an integer')\n    if n < 0:\n        raise ValueError('Input must be non-negative')\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)"
            }
        ]
    )
    print("  ✓ Turn 3 added")
    print()

    # 4. Write a summary
    print("📝 Writing session summary to summary.md...")
    summary = """## Main Goal
Create a factorial function in Python with proper error handling.

## Key Decisions
- Implemented recursive approach for factorial calculation
- Added type checking to ensure integer input
- Added validation for non-negative numbers
- Raised appropriate errors for invalid inputs

## Files Created/Modified
- **factorial.py**: Complete factorial function with error handling

## Current Progress
✅ Function implemented with full error handling
✅ Tested edge cases (negative numbers, non-integers)
✅ Code is production-ready

## Next Steps
- Could add unit tests for the factorial function
- Consider adding iterative version for comparison
- Document the function with docstrings"""

    storage.write_summary(summary)
    print("  ✓ Summary written")
    print()

    # 5. Show file locations
    print("=" * 70)
    print("📍 Session Files Created:")
    print("=" * 70)
    print()
    print(f"1️⃣  Chat History:")
    print(f"   {storage.chat_file}")
    print(f"   Size: {storage.chat_file.stat().st_size} bytes")
    print()
    print(f"2️⃣  Session Summary:")
    print(f"   {storage.summary_file}")
    print(f"   Size: {storage.summary_file.stat().st_size} bytes")
    print()

    # 6. List all sessions
    print("=" * 70)
    print("📋 All Sessions in This Workspace:")
    print("=" * 70)
    print()
    sessions = SessionStorage.list_sessions(str(workdir))
    for i, session_id in enumerate(sessions, 1):
        session_path = workdir / ".fusion" / "sessions" / session_id
        print(f"{i}. {session_id}")
        print(f"   Location: {session_path}")
        print()

    # 7. Preview chat.md
    print("=" * 70)
    print("👀 Preview of chat.md (first 500 characters):")
    print("=" * 70)
    print()
    chat_content = storage.chat_file.read_text()
    print(chat_content[:500])
    if len(chat_content) > 500:
        print("\n... [truncated]")
    print()

    # 8. Show directory tree
    print("=" * 70)
    print("🌳 Directory Structure:")
    print("=" * 70)
    print()
    print(f"{workdir.name}/")
    print("└── .fusion/")
    print("    └── sessions/")
    for session_id in sessions:
        print(f"        └── {session_id}/")
        session_path = workdir / ".fusion" / "sessions" / session_id
        if (session_path / "chat.md").exists():
            print(f"            ├── chat.md")
        if (session_path / "summary.md").exists():
            print(f"            └── summary.md")
    print()

    # 9. Instructions for viewing
    print("=" * 70)
    print("🔍 How to View Your Session Files:")
    print("=" * 70)
    print()
    print("Option 1 - Using Finder (macOS):")
    print(f"  open {storage.session_dir}")
    print()
    print("Option 2 - Using Terminal:")
    print(f"  cd {storage.session_dir}")
    print(f"  cat chat.md")
    print(f"  cat summary.md")
    print()
    print("Option 3 - Using VS Code:")
    print(f"  code {storage.session_dir}")
    print()
    print("Option 4 - View in your text editor:")
    print(f"  Chat history: {storage.chat_file}")
    print(f"  Summary:      {storage.summary_file}")
    print()

    print("=" * 70)
    print("✅ Demo Complete! Your session files are ready to view.")
    print("=" * 70)

if __name__ == "__main__":
    main()
