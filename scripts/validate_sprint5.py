#!/usr/bin/env python3
"""
Sprint 5 Validation Script

Validates session management and persistence functionality:
1. Session creation and persistence
2. Chat history writing
3. Summary management
4. Session listing
5. Session resume (if API key available)

Run from any directory to verify location independence.
"""

import os
import sys
import asyncio
import tempfile
from pathlib import Path

# Add fusion to path
sys.path.insert(0, str(Path(__file__).parent))

from fusion.session import SessionStorage, SummaryGenerator
from fusion.agent import OpenAIClient


def print_section(title):
    """Print section header."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def test_session_creation():
    """Test 1: Session Creation & Directory Structure."""
    print_section("Test 1: Session Creation & Directory Structure")

    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"Working directory: {tmpdir}")

        # Create session
        storage = SessionStorage(workdir=tmpdir, session_id="test-session-1")
        print(f"✓ Created SessionStorage with ID: {storage.session_id}")

        # Ensure directories
        storage.ensure_directories()
        print(f"✓ Created directory structure")

        # Verify paths
        assert storage.session_dir.exists()
        print(f"✓ Session directory exists: {storage.session_dir}")

        print("\n✅ Test 1 PASSED\n")


def test_chat_history():
    """Test 2: Chat History Writing."""
    print_section("Test 2: Chat History Writing")

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = SessionStorage(workdir=tmpdir, session_id="test-session-2")

        # Write multiple turns
        for i in range(1, 4):
            storage.append_turn(
                turn_number=i,
                user_input=f"User message {i}",
                assistant_response=f"Assistant response {i}",
                tool_calls=None if i % 2 == 0 else [
                    {
                        "function": {"name": "test_tool", "arguments": "{}"},
                        "result": "Success"
                    }
                ]
            )
            print(f"✓ Appended turn {i}")

        # Read and verify
        content = storage.chat_file.read_text()
        assert "# Chat History" in content
        assert "Turn 1" in content
        assert "Turn 3" in content
        assert "User message 1" in content
        assert "Assistant response 3" in content

        print(f"✓ Chat history file created: {storage.chat_file}")
        print(f"✓ File size: {len(content)} characters")

        print("\n✅ Test 2 PASSED\n")


def test_summary_management():
    """Test 3: Summary File Management."""
    print_section("Test 3: Summary File Management")

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = SessionStorage(workdir=tmpdir, session_id="test-session-3")

        # Initially empty
        summary = storage.read_summary()
        assert summary == ""
        print("✓ Empty summary returns empty string")

        # Write summary
        test_summary = """
## Main Goal
Test the session management system

## Progress
- Created session storage
- Tested chat history
- Testing summary functionality

## Next Steps
- Validate session resume
- Test with real API
"""
        storage.write_summary(test_summary)
        print("✓ Summary written to disk")

        # Read back
        read_summary = storage.read_summary()
        assert test_summary in read_summary
        assert "# Session Summary" in read_summary
        print("✓ Summary read back successfully")
        print(f"✓ Summary file: {storage.summary_file}")

        print("\n✅ Test 3 PASSED\n")


def test_session_listing():
    """Test 4: Session Listing."""
    print_section("Test 4: Session Listing")

    with tempfile.TemporaryDirectory() as tmpdir:
        # Create multiple sessions
        session_ids = ["session-A", "session-B", "session-C"]

        for sid in session_ids:
            storage = SessionStorage(workdir=tmpdir, session_id=sid)
            storage.ensure_directories()
            print(f"✓ Created session: {sid}")

        # List sessions
        sessions = SessionStorage.list_sessions(tmpdir)
        print(f"\n✓ Found {len(sessions)} sessions")

        assert len(sessions) == 3
        for sid in session_ids:
            assert sid in sessions
            print(f"  - {sid}")

        print("\n✅ Test 4 PASSED\n")


def test_turn_parsing():
    """Test 5: Turn Parsing from chat.md."""
    print_section("Test 5: Turn Parsing from chat.md")

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = SessionStorage(workdir=tmpdir, session_id="test-session-5")

        # Create some turns
        for i in range(1, 6):
            storage.append_turn(
                turn_number=i,
                user_input=f"Question {i}",
                assistant_response=f"Answer {i}",
                tool_calls=None
            )

        # Parse recent turns
        recent_turns = storage.get_recent_turns(n=3)

        print(f"✓ Parsed {len(recent_turns)} messages from last 3 turns")
        assert len(recent_turns) == 6  # 3 turns * 2 messages each

        # Verify content
        messages_content = [msg["content"] for msg in recent_turns]
        assert any("Question 4" in m for m in messages_content)
        assert any("Answer 5" in m for m in messages_content)

        print("✓ Recent turns correctly parsed:")
        for msg in recent_turns[-4:]:  # Show last 2 turns
            role = msg["role"]
            content = msg["content"][:50]
            print(f"  - [{role}] {content}...")

        print("\n✅ Test 5 PASSED\n")


async def test_summary_generation():
    """Test 6: Summary Generation (with mock or real API)."""
    print_section("Test 6: Summary Generation")

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        print("⚠️  OPENAI_API_KEY not set - skipping real API test")
        print("   (This test would work with a valid API key)")
        print("\n⏭️  Test 6 SKIPPED\n")
        return

    try:
        # Test with real API
        client = OpenAIClient(api_key=api_key, model="gpt-4o-mini")
        generator = SummaryGenerator(client)

        print("✓ Created OpenAI client and SummaryGenerator")

        # Generate summary
        summary = await generator.generate_summary(
            existing_summary="",
            user_input="Create a Python script to calculate factorial",
            assistant_response="I'll create a factorial function...",
            tool_calls=[
                {
                    "function": {"name": "write_file"},
                    "result": "File created successfully"
                }
            ]
        )

        print("✓ Generated summary using OpenAI API")
        print(f"\nSummary preview:\n{summary[:200]}...\n")

        assert len(summary) > 0
        assert len(summary) < 5000  # Reasonable size

        print("\n✅ Test 6 PASSED\n")

    except Exception as e:
        print(f"❌ Test 6 FAILED: {e}")
        raise


def test_location_independence():
    """Test 7: Location Independence."""
    print_section("Test 7: Location Independence")

    # Test from /tmp to verify location independence
    import os
    original_cwd = os.getcwd()

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            # Change to temp directory
            os.chdir(tmpdir)
            print(f"✓ Changed to temp directory: {os.getcwd()}")

            # Create session in current directory
            storage = SessionStorage(workdir=".", session_id="test-location")
            storage.ensure_directories()

            # Write data
            storage.append_turn(1, "Test from /tmp", "Response", None)
            storage.write_summary("Testing location independence")

            # Verify files exist
            assert storage.chat_file.exists()
            assert storage.summary_file.exists()

            print("✓ Created session files in temp directory")
            print(f"  Session dir: {storage.session_dir}")

            # List sessions should work
            sessions = SessionStorage.list_sessions(".")
            assert "test-location" in sessions

            print(f"✓ Found session in listing: {sessions}")

            print("\n✅ Test 7 PASSED\n")

    finally:
        # Restore original directory
        os.chdir(original_cwd)


def main():
    """Run all validation tests."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║         Sprint 5: Session Management Validation              ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")

    print(f"Python: {sys.version}")
    print(f"Working directory: {os.getcwd()}")
    print(f"Script location: {Path(__file__).parent}")

    try:
        # Run synchronous tests
        test_session_creation()
        test_chat_history()
        test_summary_management()
        test_session_listing()
        test_turn_parsing()
        test_location_independence()

        # Run async test
        asyncio.run(test_summary_generation())

        # Final summary
        print_section("VALIDATION COMPLETE")
        print("✅ All core functionality validated successfully!")
        print("\nSession Management Features:")
        print("  ✓ Session creation and directory structure")
        print("  ✓ Chat history persistence (chat.md)")
        print("  ✓ Summary management (summary.md)")
        print("  ✓ Session listing")
        print("  ✓ Turn parsing for session resume")
        print("  ✓ Location independence")
        if os.getenv("OPENAI_API_KEY"):
            print("  ✓ Summary generation with OpenAI API")
        else:
            print("  ⏭  Summary generation (skipped - no API key)")

        print("\n" + "="*60)
        print("Sprint 5 implementation is complete and functional! 🎉")
        print("="*60 + "\n")

        return 0

    except Exception as e:
        print(f"\n❌ VALIDATION FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
