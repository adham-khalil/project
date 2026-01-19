#!/usr/bin/env python3
"""Continuous agent spawner - fully automated orchestration.

This script continuously monitors task status and automatically spawns
agents in parallel as soon as tasks become ready.
"""

import json
import time
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ContinuousSpawner:
    """Continuously spawn agents as tasks become ready."""

    def __init__(self, tasks_file: Path = None):
        """Initialize continuous spawner.

        Args:
            tasks_file: Path to tasks.json
        """
        if tasks_file is None:
            project_root = Path(__file__).parent.parent.resolve()
            tasks_file = project_root / "orchestrator" / "state" / "tasks.json"
        self.tasks_file = tasks_file
        self.max_parallel_per_agent = 2
        self.max_total_parallel = 5
        self.check_interval = 15  # Check every 15 seconds
        self.spawned_tasks: Set[str] = set()  # Track what we've spawned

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

            # Skip if already spawned
            if task["task_number"] in self.spawned_tasks:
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

    def select_batch(self, ready_tasks: List[Dict], current_in_progress: int) -> List[Dict]:
        """Select next batch of tasks."""
        available_slots = self.max_total_parallel - current_in_progress
        if available_slots <= 0:
            return []

        batch = []
        agent_counts = {}

        for task in ready_tasks:
            if len(batch) >= available_slots:
                break

            agent = task.get("assigned_to", "unknown")
            if agent_counts.get(agent, 0) >= self.max_parallel_per_agent:
                continue

            batch.append(task)
            agent_counts[agent] = agent_counts.get(agent, 0) + 1

        return batch

    def spawn_agent(self, task: Dict) -> bool:
        """Spawn an agent for a task using Claude Code.

        Args:
            task: Task dictionary

        Returns:
            True if spawn command was issued successfully
        """
        task_number = task["task_number"]
        agent_type = task["assigned_to"]
        title = task["title"]

        logger.info(f"🚀 Auto-spawning: {task_number} ({agent_type}) - {title}")

        # Build the prompt based on agent type
        prompt = self._build_agent_prompt(task)

        # Create spawn command file for Claude Code to execute
        spawn_file = Path(f"/tmp/spawn_{task_number}.txt")
        spawn_file.write_text(f"""
AGENT TO SPAWN: {task_number}
TYPE: {agent_type}
TITLE: {title}
PRIORITY: {task.get('priority', 'medium')}

This task is ready and should be spawned automatically.

Use Task tool with:
- subagent_type: general-purpose
- description: {agent_type} agent - {task_number}
- prompt: [See agent_prompts.py for {agent_type}]
- run_in_background: true
""")

        # Mark as spawned
        self.spawned_tasks.add(task_number)

        # Update task status to in_progress
        self._update_task_status(task_number, "in_progress")

        logger.info(f"✅ Spawn command prepared for {task_number}")
        return True

    def _build_agent_prompt(self, task: Dict) -> str:
        """Build agent prompt based on task type."""
        # This would load from agent_prompts.py
        # For now, return a placeholder
        return f"Execute task {task['task_number']}"

    def _update_task_status(self, task_number: str, status: str):
        """Update task status in tasks.json."""
        tasks = self.load_tasks()
        for task in tasks:
            if task.get("task_number") == task_number:
                task["status"] = status
                break

        with open(self.tasks_file, "w") as f:
            json.dump(tasks, f, indent=2, default=str)

    def print_status(self, tasks: List[Dict], ready: List[Dict]):
        """Print current status."""
        stats = self.get_stats(tasks)

        print("\n" + "=" * 80)
        print(f"🤖 CONTINUOUS SPAWNER - {datetime.now().strftime('%H:%M:%S')}")
        print("=" * 80)
        print(f"\n📊 Progress: {stats['completed']}/{stats['total']} ({stats['completion_pct']}%)")
        print(f"   ✅ Complete: {stats['completed']}")
        print(f"   🔄 In Progress: {stats['in_progress']}")
        print(f"   👀 In Review: {stats['in_review']}")
        print(f"   📋 Ready: {len(ready)}")
        print(f"   🚀 Spawned this session: {len(self.spawned_tasks)}")

        if stats['completion_pct'] >= 100:
            print("\n🎉 PROJECT COMPLETE!")
            return True

        return False

    def run_cycle(self) -> bool:
        """Run one monitoring and spawning cycle.

        Returns:
            True if project is complete
        """
        tasks = self.load_tasks()
        if not tasks:
            logger.warning("No tasks found")
            return False

        stats = self.get_stats(tasks)
        ready = self.get_ready_tasks(tasks)

        # Check if complete
        if stats['completion_pct'] >= 100:
            self.print_status(tasks, ready)
            return True

        # Spawn agents for ready tasks
        batch = self.select_batch(ready, stats['in_progress'])

        if batch:
            logger.info(f"📦 Spawning batch of {len(batch)} agents...")
            for task in batch:
                self.spawn_agent(task)

            # Print status after spawning
            self.print_status(tasks, ready)
        else:
            # Just print status periodically
            if int(time.time()) % 60 == 0:  # Every minute
                self.print_status(tasks, ready)

        return False

    def run(self):
        """Run continuous monitoring and spawning loop."""
        logger.info("🚀 Starting continuous agent spawner...")
        logger.info(f"   Max parallel per agent: {self.max_parallel_per_agent}")
        logger.info(f"   Max total parallel: {self.max_total_parallel}")
        logger.info(f"   Check interval: {self.check_interval}s")

        try:
            while True:
                is_complete = self.run_cycle()
                if is_complete:
                    logger.info("🎉 Project complete! Stopping spawner.")
                    break

                time.sleep(self.check_interval)

        except KeyboardInterrupt:
            logger.info("\n⏸️  Spawner stopped by user")
            print(f"\n✅ Spawned {len(self.spawned_tasks)} tasks this session")


def main():
    """Main entry point."""
    spawner = ContinuousSpawner()
    spawner.run()


if __name__ == "__main__":
    main()
