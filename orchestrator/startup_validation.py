#!/usr/bin/env python3
"""Startup validation for external service dependencies.

This module checks that all required external services are available
before the orchestrator starts.
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple
import socket
import subprocess

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()


def check_redis() -> Tuple[bool, str]:
    """Check if Redis is accessible.

    Returns:
        Tuple of (success, message)
    """
    host = os.getenv('REDIS_HOST', 'localhost')
    port = int(os.getenv('REDIS_PORT', 6379))

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()

        if result == 0:
            return True, f"✅ Redis accessible at {host}:{port}"
        else:
            return False, f"❌ Redis not accessible at {host}:{port}"
    except Exception as e:
        return False, f"❌ Redis check failed: {e}"


def check_postgres() -> Tuple[bool, str]:
    """Check if PostgreSQL is accessible.

    Returns:
        Tuple of (success, message)
    """
    host = os.getenv('POSTGRES_HOST', 'localhost')
    port = int(os.getenv('POSTGRES_PORT', 5432))

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex((host, port))
        sock.close()

        if result == 0:
            return True, f"✅ PostgreSQL accessible at {host}:{port}"
        else:
            return False, f"❌ PostgreSQL not accessible at {host}:{port}"
    except Exception as e:
        return False, f"❌ PostgreSQL check failed: {e}"


def check_docker() -> Tuple[bool, str]:
    """Check if Docker is available.

    Returns:
        Tuple of (success, message)
    """
    try:
        result = subprocess.run(
            ['docker', 'info'],
            capture_output=True,
            timeout=5
        )
        if result.returncode == 0:
            return True, "✅ Docker is available"
        else:
            return False, "❌ Docker is not running"
    except FileNotFoundError:
        return False, "❌ Docker command not found"
    except subprocess.TimeoutExpired:
        return False, "❌ Docker check timed out"
    except Exception as e:
        return False, f"❌ Docker check failed: {e}"


def check_git() -> Tuple[bool, str]:
    """Check if Git is available and repo is valid.

    Returns:
        Tuple of (success, message)
    """
    try:
        # Check if git is installed
        result = subprocess.run(
            ['git', '--version'],
            capture_output=True,
            timeout=5,
            cwd=str(PROJECT_ROOT)
        )
        if result.returncode != 0:
            return False, "❌ Git command not found"

        # Check if we're in a git repo
        result = subprocess.run(
            ['git', 'rev-parse', '--git-dir'],
            capture_output=True,
            timeout=5,
            cwd=str(PROJECT_ROOT)
        )
        if result.returncode == 0:
            return True, "✅ Git repository is valid"
        else:
            return False, "❌ Not in a git repository"
    except FileNotFoundError:
        return False, "❌ Git command not found"
    except subprocess.TimeoutExpired:
        return False, "❌ Git check timed out"
    except Exception as e:
        return False, f"❌ Git check failed: {e}"


def check_github_cli() -> Tuple[bool, str]:
    """Check if GitHub CLI (gh) is available and authenticated.

    Returns:
        Tuple of (success, message)
    """
    try:
        # Check if gh is installed
        result = subprocess.run(
            ['gh', '--version'],
            capture_output=True,
            timeout=5
        )
        if result.returncode != 0:
            return False, "❌ GitHub CLI (gh) not found"

        # Check if authenticated
        result = subprocess.run(
            ['gh', 'auth', 'status'],
            capture_output=True,
            timeout=5
        )
        if result.returncode == 0:
            return True, "✅ GitHub CLI is authenticated"
        else:
            return False, "⚠️  GitHub CLI not authenticated (run 'gh auth login')"
    except FileNotFoundError:
        return False, "❌ GitHub CLI (gh) not found"
    except subprocess.TimeoutExpired:
        return False, "❌ GitHub CLI check timed out"
    except Exception as e:
        return False, f"❌ GitHub CLI check failed: {e}"


def check_env_file() -> Tuple[bool, str]:
    """Check if .env file exists with required variables.

    Returns:
        Tuple of (success, message)
    """
    env_file = PROJECT_ROOT / ".env"

    if not env_file.exists():
        return False, "❌ .env file not found"

    required_vars = [
        'ANTHROPIC_API_KEY',
        'REDIS_HOST',
        'REDIS_PORT',
        'POSTGRES_HOST',
        'POSTGRES_PORT',
        'POSTGRES_USER',
        'POSTGRES_PASSWORD',
        'POSTGRES_DB'
    ]

    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)

    if missing_vars:
        return False, f"⚠️  .env file exists but missing variables: {', '.join(missing_vars)}"

    return True, "✅ .env file configured"


def check_tasks_file() -> Tuple[bool, str]:
    """Check if tasks.json exists.

    Returns:
        Tuple of (success, message)
    """
    tasks_file = PROJECT_ROOT / "orchestrator" / "state" / "tasks.json"

    if tasks_file.exists():
        return True, f"✅ tasks.json exists ({tasks_file.stat().st_size} bytes)"
    else:
        return False, "❌ tasks.json not found"


def check_venv() -> Tuple[bool, str]:
    """Check if virtual environment exists.

    Returns:
        Tuple of (success, message)
    """
    venv_path = PROJECT_ROOT / "orchestrator" / "venv"
    venv_python = venv_path / "bin" / "python3"

    if venv_python.exists():
        return True, f"✅ Virtual environment configured at {venv_path}"
    else:
        return False, f"❌ Virtual environment not found at {venv_path}"


def validate_startup(required_only: bool = False) -> Dict[str, Tuple[bool, str]]:
    """Run all startup validations.

    Args:
        required_only: If True, only check critical dependencies

    Returns:
        Dictionary mapping check name to (success, message) tuple
    """
    checks = {
        # Critical checks
        'env_file': check_env_file(),
        'tasks_file': check_tasks_file(),
        'venv': check_venv(),
        'git': check_git(),
    }

    if not required_only:
        # Optional but recommended checks
        checks.update({
            'redis': check_redis(),
            'postgres': check_postgres(),
            'docker': check_docker(),
            'github_cli': check_github_cli(),
        })

    return checks


def print_validation_report(checks: Dict[str, Tuple[bool, str]]) -> bool:
    """Print validation report and return overall success status.

    Args:
        checks: Dictionary of check results

    Returns:
        True if all critical checks passed
    """
    print("\n" + "=" * 70)
    print("🔍 STARTUP VALIDATION REPORT")
    print("=" * 70 + "\n")

    critical_checks = ['env_file', 'tasks_file', 'venv', 'git']
    optional_checks = ['redis', 'postgres', 'docker', 'github_cli']

    # Print critical checks
    print("Critical Checks:")
    critical_passed = True
    for check_name in critical_checks:
        if check_name in checks:
            success, message = checks[check_name]
            print(f"  {message}")
            if not success:
                critical_passed = False

    # Print optional checks
    print("\nOptional Checks:")
    for check_name in optional_checks:
        if check_name in checks:
            success, message = checks[check_name]
            print(f"  {message}")

    print("\n" + "=" * 70)

    if critical_passed:
        print("✅ All critical checks passed - system ready to start")
    else:
        print("❌ Critical checks failed - please fix issues before starting")

    print("=" * 70 + "\n")

    return critical_passed


def main():
    """Run validation and exit with appropriate code."""
    # Load .env file if it exists
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file)
        except ImportError:
            print("⚠️  python-dotenv not installed, environment variables not loaded")

    checks = validate_startup()
    success = print_validation_report(checks)

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
