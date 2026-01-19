"""Automated orchestrator with parallel agent spawning.

This module automatically spawns agents in parallel based on task readiness.
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Set
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AutoOrchestrator:
    """Automated orchestrator for parallel agent execution."""

    def __init__(self, tasks_file: Path = None):
        """Initialize auto orchestrator.

        Args:
            tasks_file: Path to tasks.json
        """
        if tasks_file is None:
            project_root = Path(__file__).parent.parent.resolve()
            tasks_file = project_root / "orchestrator" / "state" / "tasks.json"
        self.tasks_file = tasks_file
        self.tasks: List[Dict] = []
        self.max_parallel_per_agent = 2  # Max concurrent tasks per agent type
        self.load_tasks()

    def load_tasks(self):
        """Load tasks from JSON."""
        if self.tasks_file.exists():
            with open(self.tasks_file, "r") as f:
                self.tasks = json.load(f)
            logger.info(f"Loaded {len(self.tasks)} tasks")
        else:
            logger.warning(f"No tasks file at {self.tasks_file}")
            self.tasks = []

    def get_completed_ids(self) -> Set[str]:
        """Get set of completed task IDs."""
        return {t["id"] for t in self.tasks if t.get("status") == "complete"}

    def get_in_progress_tasks(self) -> Dict[str, List[Dict]]:
        """Get tasks currently in progress, grouped by agent type."""
        in_progress = {}
        for task in self.tasks:
            if task.get("status") == "in_progress":
                agent = task.get("assigned_to", "unknown")
                if agent not in in_progress:
                    in_progress[agent] = []
                in_progress[agent].append(task)
        return in_progress

    def get_ready_tasks(self) -> List[Dict]:
        """Get tasks ready to execute (dependencies met, not started).

        Returns:
            List of ready tasks sorted by priority
        """
        completed_ids = self.get_completed_ids()
        in_progress = self.get_in_progress_tasks()

        ready_tasks = []
        for task in self.tasks:
            # Skip if not in created/assigned status
            if task.get("status") not in ["created", "assigned"]:
                continue

            # Check if agent is already at max capacity
            agent = task.get("assigned_to", "unknown")
            agent_workload = len(in_progress.get(agent, []))
            if agent_workload >= self.max_parallel_per_agent:
                continue

            # Check if dependencies are met
            dependencies = task.get("dependencies", [])
            if all(dep_id in completed_ids for dep_id in dependencies):
                ready_tasks.append(task)

        # Sort by priority (high > medium > low) then complexity (higher first)
        priority_order = {"high": 3, "medium": 2, "low": 1}
        ready_tasks.sort(
            key=lambda t: (
                priority_order.get(t.get("priority", "medium"), 2),
                -t.get("estimated_complexity", 5)
            ),
            reverse=True
        )

        return ready_tasks

    def select_parallel_batch(self, ready_tasks: List[Dict], max_batch_size: int = 5) -> List[Dict]:
        """Select a batch of tasks that can run in parallel.

        Args:
            ready_tasks: List of ready tasks
            max_batch_size: Maximum number of tasks to run in parallel

        Returns:
            List of tasks to spawn
        """
        batch = []
        agent_counts = {}

        for task in ready_tasks:
            if len(batch) >= max_batch_size:
                break

            agent = task.get("assigned_to", "unknown")
            current_count = agent_counts.get(agent, 0)

            # Don't exceed max parallel per agent type
            if current_count >= self.max_parallel_per_agent:
                continue

            batch.append(task)
            agent_counts[agent] = current_count + 1

        return batch

    def get_project_stats(self) -> Dict:
        """Get overall project statistics."""
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t.get("status") == "complete")
        in_progress = sum(1 for t in self.tasks if t.get("status") == "in_progress")
        in_review = sum(1 for t in self.tasks if t.get("status") == "in_review")

        return {
            "total": total,
            "completed": completed,
            "in_progress": in_progress,
            "in_review": in_review,
            "remaining": total - completed,
            "completion_pct": round((completed / total * 100), 1) if total > 0 else 0
        }

    def print_status(self):
        """Print current orchestration status."""
        stats = self.get_project_stats()
        ready = self.get_ready_tasks()
        in_progress = self.get_in_progress_tasks()

        print("\n" + "=" * 70)
        print("🤖 AUTOMATED ORCHESTRATOR STATUS")
        print("=" * 70)

        print(f"\n📊 Project Progress:")
        print(f"   Total Tasks: {stats['total']}")
        print(f"   ✅ Completed: {stats['completed']} ({stats['completion_pct']}%)")
        print(f"   🔄 In Progress: {stats['in_progress']}")
        print(f"   👀 In Review: {stats['in_review']}")
        print(f"   📋 Remaining: {stats['remaining']}")

        if in_progress:
            print(f"\n🔄 Currently Running:")
            for agent, tasks in sorted(in_progress.items()):
                print(f"   {agent}: {len(tasks)} task(s)")
                for task in tasks:
                    print(f"      - {task['task_number']}: {task['title'][:50]}")

        if ready:
            print(f"\n🎯 Ready to Execute: {len(ready)} task(s)")
            batch = self.select_parallel_batch(ready)
            print(f"\n📦 Next Parallel Batch ({len(batch)} tasks):")
            for task in batch:
                print(f"   - {task['task_number']} ({task['assigned_to']}): {task['title']}")
                print(f"     Priority: {task['priority']}, Complexity: {task['estimated_complexity']}/10")
        else:
            print(f"\n⏸️  No ready tasks at the moment")
            if in_progress:
                print("   Waiting for in-progress tasks to complete...")
            elif stats['completion_pct'] < 100:
                print("   Check for dependency blockers")

        print("\n" + "=" * 70)


def main():
    """Main entry point."""
    orchestrator = AutoOrchestrator()
    orchestrator.print_status()

    stats = orchestrator.get_project_stats()
    ready = orchestrator.get_ready_tasks()

    if stats['completion_pct'] >= 100:
        print("\n🎉 PROJECT COMPLETE!")
        return

    if ready:
        batch = orchestrator.select_parallel_batch(ready)
        print(f"\n💡 Next Step: Spawn {len(batch)} agents in parallel")
        print("\nTask numbers to spawn:")
        for task in batch:
            print(f"  - {task['task_number']} ({task['assigned_to']})")
    else:
        print("\n⏸️  No ready tasks. Check in-progress tasks or dependencies.")


if __name__ == "__main__":
    main()
