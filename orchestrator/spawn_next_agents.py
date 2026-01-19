#!/usr/bin/env python3
"""
Automated agent spawner - determines next tasks and spawns agents

This script analyzes the current state of the project and spawns the next
batch of agents to continue building the system.
"""

import json
import subprocess
import sys
from typing import List, Dict
from pathlib import Path

# PRD-based task queue
# Each task defines what needs to be built
TASK_QUEUE = [
    # Phase 1: Foundation (COMPLETE)
    {"id": "PM-001", "status": "complete", "title": "Project kickoff"},
    {"id": "ARCH-002", "status": "complete", "title": "API contract"},
    {"id": "ARCH-003", "status": "complete", "title": "System architecture"},
    {"id": "FE-001", "status": "complete", "title": "Next.js setup"},
    {"id": "BE-001", "status": "complete", "title": "FastAPI setup"},
    {"id": "PM-002", "status": "complete", "title": "Sprint planning"},
    {"id": "OPS-001", "status": "complete", "title": "Infrastructure"},
    {"id": "ARCH-004", "status": "complete", "title": "Forecast engine design"},

    # Phase 2: Core Implementation (IN PROGRESS)
    {"id": "BE-002", "status": "in_progress", "title": "Database models", "agent": "BE", "priority": "high"},
    {"id": "BE-003", "status": "in_progress", "title": "Authentication system", "agent": "BE", "priority": "high"},
    {"id": "BE-004", "status": "in_progress", "title": "Organizations & branches API", "agent": "BE", "priority": "high"},
    {"id": "FE-002", "status": "in_progress", "title": "Auth pages", "agent": "FE", "priority": "high"},
    {"id": "FE-003", "status": "in_progress", "title": "Layout & navigation", "agent": "FE", "priority": "high"},

    # Phase 3: Data Management (READY AFTER BE-002)
    {"id": "BE-005", "status": "ready", "title": "Counterparties API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},
    {"id": "BE-006", "status": "ready", "title": "Data sources & imports API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},
    {"id": "BE-007", "status": "ready", "title": "POS data API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},
    {"id": "BE-008", "status": "ready", "title": "AR invoices & collections API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},
    {"id": "BE-009", "status": "ready", "title": "AP invoices & payments API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},

    # Phase 4: Frontend Pages (READY AFTER FE-003, BE-003)
    {"id": "FE-004", "status": "ready", "title": "Dashboard/Home page", "agent": "FE", "priority": "high", "depends_on": ["FE-003", "BE-003"]},
    {"id": "FE-005", "status": "ready", "title": "Branches management pages", "agent": "FE", "priority": "medium", "depends_on": ["FE-003", "BE-004"]},
    {"id": "FE-006", "status": "ready", "title": "Data import wizard", "agent": "FE", "priority": "high", "depends_on": ["FE-003", "BE-006"]},

    # Phase 5: Forecast Engine (READY AFTER BE-002, BE-007, BE-008, BE-009)
    {"id": "BE-010", "status": "ready", "title": "Forecast engine implementation", "agent": "BE", "priority": "high", "depends_on": ["BE-002", "BE-007", "BE-008", "BE-009"]},
    {"id": "BE-011", "status": "ready", "title": "Scenarios & assumptions API", "agent": "BE", "priority": "high", "depends_on": ["BE-002"]},
    {"id": "BE-012", "status": "ready", "title": "Alerts engine", "agent": "BE", "priority": "high", "depends_on": ["BE-010"]},

    # Phase 6: Frontend Forecast Pages
    {"id": "FE-007", "status": "ready", "title": "Cash forecast page", "agent": "FE", "priority": "high", "depends_on": ["FE-003", "BE-010"]},
    {"id": "FE-008", "status": "ready", "title": "Alerts page", "agent": "FE", "priority": "high", "depends_on": ["FE-003", "BE-012"]},

    # Phase 7: Agent System
    {"id": "BE-013", "status": "ready", "title": "Agent framework & tools", "agent": "BE", "priority": "high", "depends_on": ["BE-010", "BE-012"]},
    {"id": "FE-009", "status": "ready", "title": "Agent chat interface", "agent": "FE", "priority": "high", "depends_on": ["FE-003", "BE-013"]},

    # Phase 8: Additional features & polish
    {"id": "QA-002", "status": "ready", "title": "E2E test implementation", "agent": "QA", "priority": "medium", "depends_on": ["FE-004", "BE-003"]},
    {"id": "OPS-002", "status": "ready", "title": "Terraform infrastructure", "agent": "OPS", "priority": "medium", "depends_on": ["OPS-001"]},
]


def run_cmd(cmd: str) -> str:
    """Run shell command and return output."""
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=5,
            cwd="/home/adham/pdr-agentic"
        )
        return result.stdout.strip()
    except:
        return ""


def get_merged_prs() -> List[str]:
    """Get list of merged PR titles to determine what's complete."""
    pr_json = run_cmd("gh pr list --state merged --json title")
    if not pr_json:
        return []
    try:
        prs = json.loads(pr_json)
        return [pr['title'] for pr in prs]
    except:
        return []


def count_active_agents() -> int:
    """Count active agent processes."""
    output_dir = Path("/tmp/claude/-home-adham-pdr-agentic/tasks")
    if not output_dir.exists():
        return 0
    return len(list(output_dir.glob("*.output")))


def get_ready_tasks(max_count: int = 5) -> List[Dict]:
    """Get tasks that are ready to be worked on."""
    merged_prs = get_merged_prs()

    # Update task statuses based on merged PRs
    for task in TASK_QUEUE:
        task_id = task["id"]
        # Check if this task has a matching merged PR
        for pr_title in merged_prs:
            if task_id in pr_title or task["title"].lower() in pr_title.lower():
                task["status"] = "complete"
                break

    # Find ready tasks
    ready_tasks = []
    for task in TASK_QUEUE:
        if task["status"] == "ready":
            # Check if dependencies are met
            depends_on = task.get("depends_on", [])
            if depends_on:
                all_complete = all(
                    any(t["id"] == dep_id and t["status"] == "complete" for t in TASK_QUEUE)
                    for dep_id in depends_on
                )
                if not all_complete:
                    continue  # Dependencies not met

            ready_tasks.append(task)

    # Sort by priority
    priority_order = {"high": 0, "medium": 1, "low": 2}
    ready_tasks.sort(key=lambda t: priority_order.get(t.get("priority", "medium"), 1))

    return ready_tasks[:max_count]


def print_status():
    """Print current project status."""
    completed = [t for t in TASK_QUEUE if t["status"] == "complete"]
    in_progress = [t for t in TASK_QUEUE if t["status"] == "in_progress"]
    ready = get_ready_tasks(max_count=100)
    active_agents = count_active_agents()

    print("\n" + "=" * 80)
    print("🎯 PROJECT STATUS & NEXT TASKS")
    print("=" * 80)

    print(f"\n📊 Progress:")
    print(f"   ✅ Completed: {len(completed)}/{len(TASK_QUEUE)} tasks")
    print(f"   🔄 In Progress: {len(in_progress)} tasks")
    print(f"   📋 Ready to Start: {len(ready)} tasks")
    print(f"   🤖 Active Agents: {active_agents}")

    if in_progress:
        print(f"\n🔄 Currently Working On:")
        for task in in_progress:
            print(f"   • {task['id']}: {task['title']}")

    if ready:
        print(f"\n📋 Next Tasks (Top 5):")
        for task in ready[:5]:
            deps = task.get("depends_on", [])
            deps_str = f" (depends on: {', '.join(deps)})" if deps else ""
            print(f"   • {task['id']}: {task['title']}{deps_str}")

    print("\n" + "=" * 80)
    print(f"\n💡 To spawn next batch of agents:")
    print(f"   Run this script from Claude Code, or manually spawn agents for tasks above")
    print("\n")


def main():
    """Main entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Spawn next agents")
    parser.add_argument("--status-only", action="store_true", help="Only show status, don't spawn")
    args = parser.parse_args()

    print_status()

    if args.status_only:
        return

    # Check if we can spawn more agents
    active = count_active_agents()
    max_agents = 5

    if active >= max_agents:
        print(f"⚠️  Max agents ({max_agents}) already running. Wait for some to complete.")
        return

    ready_tasks = get_ready_tasks(max_count=max_agents - active)

    if not ready_tasks:
        print("✅ No ready tasks found. Either waiting for dependencies or project is complete!")
        return

    print(f"\n🚀 Ready to spawn {len(ready_tasks)} agent(s)")
    print("   Note: Actual spawning requires Claude Code integration")
    print("   Tasks ready:")
    for task in ready_tasks:
        print(f"      • {task['id']}: {task['title']}")


if __name__ == "__main__":
    main()
