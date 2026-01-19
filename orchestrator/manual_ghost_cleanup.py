#!/usr/bin/env python3
"""
Manual Ghost Task Cleanup Script
Detects and resets tasks stuck in "in_progress" with no running container.
"""

import sys
import subprocess
from pathlib import Path
from typing import List, Dict

# Configure paths
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(PROJECT_ROOT / "orchestrator"))

from coordinator import TaskCoordinator


def list_active_containers() -> List[str]:
    """List active container names."""
    try:
        result = subprocess.run(
            ["docker", "ps", "-f", "name=pdr-agent-", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return [c for c in result.stdout.strip().split('\n') if c]
    except Exception:
        return []


def find_ghost_tasks() -> List[Dict]:
    """Find tasks in progress with no running container."""
    coord = TaskCoordinator()
    tasks = coord.tasks

    # Get actual running containers
    active_containers = list_active_containers()
    active_patterns = set()

    for container in active_containers:
        # Extract task number from: pdr-agent-be-002-1234567890
        parts = container.split('-')
        if len(parts) >= 3:
            # Rejoin: be-002 -> BE-002
            task_pattern = '-'.join(parts[2:4]).upper()
            active_patterns.add(task_pattern)

    # Find ghost tasks
    ghost_tasks = []
    for task in tasks:
        if task.get("status", "").lower() != "in_progress":
            continue

        # Handle both "task_number" and "id" fields
        task_number = task.get("task_number") or task.get("id")
        if not task_number:
            continue

        # No matching container = ghost
        if task_number not in active_patterns:
            ghost_tasks.append(task)

    return ghost_tasks


def main():
    """Main script entry point."""
    print("=" * 70)
    print("👻 MANUAL GHOST TASK CLEANUP")
    print("=" * 70)
    print()

    # Find ghost tasks
    print("🔍 Scanning for ghost tasks...")
    ghost_tasks = find_ghost_tasks()

    if not ghost_tasks:
        print("✅ No ghost tasks found! System is healthy.")
        return

    print(f"⚠️  Found {len(ghost_tasks)} ghost task(s):")
    print()

    for task in ghost_tasks:
        task_number = task.get("task_number") or task.get("id")
        title = task.get("title", "No title")
        assigned_to = task.get("assigned_to", "Unknown")
        print(f"   • {task_number}: {title}")
        print(f"     Assigned to: {assigned_to}")
        print()

    # Prompt for confirmation
    print("These tasks are marked 'in_progress' but have no running container.")
    print("They will be reset to 'created' status with error message:")
    print("'Container crashed - auto-reset'")
    print()
    response = input("Reset these tasks? [y/N]: ").strip().lower()

    if response != 'y':
        print("❌ Cancelled. No changes made.")
        return

    # Reset tasks
    print()
    print("🔄 Resetting tasks...")
    coord = TaskCoordinator()

    for task in ghost_tasks:
        task_number = task.get("task_number") or task.get("id")
        try:
            coord.update_task(task_number, {
                "status": "created",
                "error_message": "Container crashed - auto-reset (manual cleanup)"
            })
            print(f"   ✅ Reset {task_number}")
        except Exception as e:
            print(f"   ❌ Failed to reset {task_number}: {e}")

    print()
    print(f"✅ Successfully reset {len(ghost_tasks)} task(s)")
    print()
    print("Next steps:")
    print("  1. Verify with: jq '[.[] | select(.status==\"in_progress\")] | length' orchestrator/state/tasks.json")
    print("  2. Start daemon to process reset tasks: systemctl --user start pdr-docker-spawn")


if __name__ == "__main__":
    main()
