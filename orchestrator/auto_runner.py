"""Automated orchestrator runner with continuous monitoring.

This script continuously monitors agent progress and automatically spawns
new agents as tasks complete.
"""

import json
import time
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AutoRunner:
    """Automated runner that continuously orchestrates agents."""

    def __init__(self, tasks_file: Path = None, check_interval: int = 30):
        """Initialize auto runner.

        Args:
            tasks_file: Path to tasks.json
            check_interval: Seconds between status checks
        """
        if tasks_file is None:
            project_root = Path(__file__).parent.parent.resolve()
            tasks_file = project_root / "orchestrator" / "state" / "tasks.json"
        self.tasks_file = tasks_file
        self.check_interval = check_interval
        self.max_parallel_per_agent = 2
        self.max_total_parallel = 5
        self.running_agents: Dict[str, str] = {}  # task_number -> agent_id

    def load_tasks(self) -> List[Dict]:
        """Load tasks from JSON."""
        if self.tasks_file.exists():
            with open(self.tasks_file, "r") as f:
                return json.load(f)
        return []

    def get_stats(self, tasks: List[Dict]) -> Dict:
        """Get project statistics."""
        total = len(tasks)
        completed = sum(1 for t in tasks if t.get("status") == "complete")
        in_progress = sum(1 for t in tasks if t.get("status") == "in_progress")
        in_review = sum(1 for t in tasks if t.get("status") == "in_review")

        return {
            "total": total,
            "completed": completed,
            "in_progress": in_progress,
            "in_review": in_review,
            "completion_pct": round((completed / total * 100), 1) if total > 0 else 0
        }

    def get_ready_tasks(self, tasks: List[Dict]) -> List[Dict]:
        """Get tasks ready for execution."""
        completed_ids = {t["id"] for t in tasks if t.get("status") == "complete"}
        in_progress_by_agent = {}

        for task in tasks:
            if task.get("status") == "in_progress":
                agent = task.get("assigned_to", "unknown")
                in_progress_by_agent[agent] = in_progress_by_agent.get(agent, 0) + 1

        ready = []
        for task in tasks:
            if task.get("status") not in ["created", "assigned"]:
                continue

            agent = task.get("assigned_to", "unknown")
            if in_progress_by_agent.get(agent, 0) >= self.max_parallel_per_agent:
                continue

            dependencies = task.get("dependencies", [])
            if all(dep in completed_ids for dep in dependencies):
                ready.append(task)

        # Sort by priority
        priority_order = {"high": 3, "medium": 2, "low": 1}
        ready.sort(
            key=lambda t: (
                priority_order.get(t.get("priority", "medium"), 2),
                -t.get("estimated_complexity", 5)
            ),
            reverse=True
        )

        return ready

    def select_batch(self, ready_tasks: List[Dict], max_size: int) -> List[Dict]:
        """Select next batch of tasks."""
        batch = []
        agent_counts = {}

        for task in ready_tasks:
            if len(batch) >= max_size:
                break

            agent = task.get("assigned_to", "unknown")
            if agent_counts.get(agent, 0) >= self.max_parallel_per_agent:
                continue

            batch.append(task)
            agent_counts[agent] = agent_counts.get(agent, 0) + 1

        return batch

    def print_status(self, tasks: List[Dict], ready: List[Dict]):
        """Print current status."""
        stats = self.get_stats(tasks)

        print("\n" + "=" * 80)
        print(f"🤖 AUTO-RUNNER STATUS - {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 80)
        print(f"\n📊 Progress: {stats['completed']}/{stats['total']} "
              f"({stats['completion_pct']}%)")
        print(f"   ✅ Completed: {stats['completed']}")
        print(f"   🔄 In Progress: {stats['in_progress']}")
        print(f"   👀 In Review: {stats['in_review']}")
        print(f"   📋 Ready: {len(ready)}")

        if stats['completion_pct'] >= 100:
            print("\n🎉 PROJECT COMPLETE!")
            return True

        if ready:
            batch = self.select_batch(ready, self.max_total_parallel - stats['in_progress'])
            if batch:
                print(f"\n🎯 Next Batch ({len(batch)} tasks):")
                for task in batch:
                    print(f"   - {task['task_number']} ({task['assigned_to']}): "
                          f"{task['title'][:60]}")

        print("=" * 80)
        return False

    def run_cycle(self):
        """Run one monitoring cycle."""
        tasks = self.load_tasks()
        if not tasks:
            logger.warning("No tasks found")
            return False

        ready = self.get_ready_tasks(tasks)
        is_complete = self.print_status(tasks, ready)

        if is_complete:
            return True

        # Check if we can spawn more agents
        stats = self.get_stats(tasks)
        if ready and stats['in_progress'] < self.max_total_parallel:
            available_slots = self.max_total_parallel - stats['in_progress']
            batch = self.select_batch(ready, available_slots)

            if batch:
                logger.info(f"Would spawn {len(batch)} agents:")
                for task in batch:
                    logger.info(f"  - {task['task_number']} ({task['assigned_to']})")

                print("\n💡 TO SPAWN NEXT BATCH:")
                print("   Tell Claude Code to spawn these agents in parallel:")
                for task in batch:
                    print(f"   - {task['task_number']}")

        return False

    def run(self, max_cycles: int = None):
        """Run continuous monitoring loop.

        Args:
            max_cycles: Maximum number of cycles (None = infinite)
        """
        logger.info("Starting auto-runner")
        cycle = 0

        try:
            while True:
                cycle += 1
                if max_cycles and cycle > max_cycles:
                    logger.info(f"Reached max cycles: {max_cycles}")
                    break

                is_complete = self.run_cycle()
                if is_complete:
                    logger.info("Project complete!")
                    break

                logger.info(f"Sleeping for {self.check_interval} seconds...")
                time.sleep(self.check_interval)

        except KeyboardInterrupt:
            logger.info("Interrupted by user")
            print("\n\n⏸️  Monitoring stopped")


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Automated orchestrator runner")
    parser.add_argument(
        "--interval",
        type=int,
        default=30,
        help="Check interval in seconds (default: 30)"
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=None,
        help="Max cycles to run (default: infinite)"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit"
    )

    args = parser.parse_args()

    runner = AutoRunner(check_interval=args.interval)

    if args.once:
        runner.run_cycle()
    else:
        runner.run(max_cycles=args.cycles)


if __name__ == "__main__":
    main()
