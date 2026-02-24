#!/usr/bin/env python3
"""
Quick script to view and manage sessions.
Usage: python view_sessions.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from fusion.session import SessionStorage

def main():
    workdir = Path(__file__).parent

    print("=" * 70)
    print("Fusion Session Viewer")
    print("=" * 70)
    print()

    # List all sessions
    sessions = SessionStorage.list_sessions(str(workdir))

    if not sessions:
        print("No sessions found in this workspace.")
        print(f"Sessions would be stored in: {workdir}/.fusion/sessions/")
        return

    print(f"Found {len(sessions)} session(s) in this workspace:\n")

    for i, session_id in enumerate(sessions, 1):
        print(f"{i}. Session: {session_id}")
        print("-" * 70)

        storage = SessionStorage(workdir=str(workdir), session_id=session_id)

        # Show file paths
        print(f"   📁 Location: {storage.session_dir}")
        print(f"   📄 Chat:     {storage.chat_file}")
        print(f"   📝 Summary:  {storage.summary_file}")

        # Show file sizes
        if storage.chat_file.exists():
            chat_size = storage.chat_file.stat().st_size
            print(f"   💾 Chat size: {chat_size} bytes ({chat_size / 1024:.1f} KB)")

        if storage.summary_file.exists():
            summary_size = storage.summary_file.stat().st_size
            print(f"   💾 Summary size: {summary_size} bytes")

        # Show summary preview
        if storage.summary_file.exists():
            summary = storage.read_summary()
            # Extract first line after header
            lines = [l for l in summary.split('\n') if l.strip() and not l.startswith('#')]
            if lines:
                preview = lines[0][:60]
                print(f"   📋 Preview: {preview}...")

        # Show turn count
        if storage.chat_file.exists():
            recent_turns = storage.get_recent_turns(n=100)
            # Each turn has 2 messages (user + assistant)
            turn_count = len(recent_turns) // 2
            print(f"   🔢 Turns: {turn_count}")

        print()

    print("=" * 70)
    print("Commands to view sessions:")
    print("=" * 70)
    print()
    print("View all sessions:")
    print(f"  ls {workdir}/.fusion/sessions/")
    print()
    print("View specific session:")
    print(f"  cat {workdir}/.fusion/sessions/<session-id>/chat.md")
    print(f"  cat {workdir}/.fusion/sessions/<session-id>/summary.md")
    print()
    print("Open in Finder (macOS):")
    print(f"  open {workdir}/.fusion/sessions/")
    print()
    print("Open in VS Code:")
    print(f"  code {workdir}/.fusion/sessions/")
    print()

if __name__ == "__main__":
    main()
