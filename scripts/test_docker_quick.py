#!/usr/bin/env python3
"""Quick Docker test with timeout"""

import asyncio
import signal
import sys
import tempfile
from pathlib import Path

# Add fusion to path
sys.path.insert(0, str(Path(__file__).parent))

from fusion.sandbox.docker import DockerSandbox, check_docker_available
from fusion.tools.shell import ShellTool


def timeout_handler(signum, frame):
    print("\n❌ Test timed out after 30 seconds - Docker may not be responding")
    sys.exit(1)


async def run_tests():
    """Run quick Sprint 3 tests"""
    print("=" * 70)
    print("SPRINT 3 QUICK TESTS")
    print("=" * 70)
    print()

    # Test 1: Availability
    print("TEST 1: Docker Availability")
    print("-" * 70)
    available, msg = check_docker_available()
    print(f"Available: {available}")
    print(f"Message: {msg if msg else 'Docker is ready!'}")

    if not available:
        print("\n❌ Docker is not available. Tests cannot proceed.")
        print("Please ensure Docker Desktop is fully started.")
        return False

    print("✅ PASSED")
    print()

    # Test 2: Simple command
    print("TEST 2: Simple Command Execution")
    print("-" * 70)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir, image="redis/redis-stack:latest")
            stdout, stderr, code = await sandbox.run("echo 'Hello Docker!'", timeout=10)

            print(f"Exit code: {code}")
            print(f"Output: {stdout.strip()}")

            if code == 0 and "Hello Docker!" in stdout:
                print("✅ PASSED")
            else:
                print("❌ FAILED")
                return False
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False

    print()

    # Test 3: ShellTool
    print("TEST 3: ShellTool Integration")
    print("-" * 70)
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = DockerSandbox(workdir=tmpdir, image="redis/redis-stack:latest")
            tool = ShellTool(workdir=tmpdir, sandbox=sandbox)

            result = await tool.execute(command="echo 'Tool test'", timeout=10)

            print(f"Tool name: {tool.name}")
            print(f"Result preview: {result[:100]}...")

            if "[Exit code: 0]" in result and "Tool test" in result:
                print("✅ PASSED")
            else:
                print("❌ FAILED")
                return False
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False

    print()
    print("=" * 70)
    print("✅ ALL QUICK TESTS PASSED!")
    print("=" * 70)
    return True


if __name__ == "__main__":
    # Set timeout for entire script
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(30)  # 30 second timeout

    try:
        success = asyncio.run(run_tests())
        signal.alarm(0)  # Cancel timeout
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        signal.alarm(0)
        print(f"\n\n❌ Tests failed with exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
