"""Simple task coordinator for managing agent workflows."""

import json
from pathlib import Path
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TaskCoordinator:
    """Coordinates agent work by managing task queue and assignments."""

    def __init__(self, tasks_file: Path = None):
        """Initialize coordinator.

        Args:
            tasks_file: Path to tasks.json file
        """
        if tasks_file is None:
            project_root = Path(__file__).parent.parent.resolve()
            tasks_file = project_root / "orchestrator" / "state" / "tasks.json"
        self.tasks_file = tasks_file
        self.tasks: List[Dict] = []
        self.load_tasks()

    def load_tasks(self):
        """Load tasks from JSON file."""
        if self.tasks_file.exists():
            try:
                with open(self.tasks_file, "r") as f:
                    self.tasks = json.load(f)
                logger.info(f"Tasks loaded: {len(self.tasks)}")
            except Exception as e:
                logger.error(f"Task load error: {e}")
                self.tasks = []
        else:
            logger.info(f"No tasks file at {self.tasks_file}")
            self.tasks = []

    def save_tasks(self):
        """Save tasks to JSON file."""
        try:
            self.tasks_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.tasks_file, "w") as f:
                json.dump(self.tasks, f, indent=2, default=str)
            logger.info(f"Tasks saved: {len(self.tasks)}")
        except Exception as e:
            logger.error(f"Task save error: {e}")

    def get_task(self, task_id: str) -> Optional[Dict]:
        """Get a task by ID.

        Args:
            task_id: Task ID or task_number

        Returns:
            Task dict or None
        """
        for task in self.tasks:
            if task.get("id") == task_id or task.get("task_number") == task_id:
                return task
        return None

    def update_task(self, task_id: str, updates: Dict):
        """Update a task.

        Args:
            task_id: Task ID or task_number
            updates: Dictionary of fields to update
        """
        from datetime import datetime
        for i, task in enumerate(self.tasks):
            if task.get("id") == task_id or task.get("task_number") == task_id:
                # Add timestamp for tracking
                updates["updated_at"] = datetime.now().isoformat()
                self.tasks[i].update(updates)
                self.save_tasks()
                logger.info(f"Task updated: {task_id} - {updates}")
                return
        logger.warning(f"Task not found: {task_id}")

    def get_ready_tasks(self, agent_type: str = None) -> List[Dict]:
        """Get tasks that are ready to be executed.

        Args:
            agent_type: Optional filter by agent type (BE, FE, etc.)

        Returns:
            List of ready tasks
        """
        completed_ids = {t.get("id") for t in self.tasks if t.get("status") == "complete"}

        ready_tasks = []
        for task in self.tasks:
            # Skip if not in assigned or created status
            if task.get("status") not in ["created", "assigned"]:
                continue

            # Filter by agent type if specified
            if agent_type and task.get("assigned_to") != agent_type:
                continue

            # Check if dependencies are met
            dependencies = task.get("dependencies", [])
            if all(dep_id in completed_ids for dep_id in dependencies):
                ready_tasks.append(task)

        # Sort by priority (high > medium > low)
        priority_order = {"high": 3, "medium": 2, "low": 1}
        ready_tasks.sort(
            key=lambda t: (priority_order.get(t.get("priority", "medium"), 2), -t.get("estimated_complexity", 5)),
            reverse=True,
        )

        return ready_tasks

    def get_next_task_for_agent(self, agent_type: str) -> Optional[Dict]:
        """Get the next task for a specific agent type.

        Args:
            agent_type: Agent type (PM, ARCH, BE, FE, QA, OPS)

        Returns:
            Next task or None
        """
        ready = self.get_ready_tasks(agent_type)
        return ready[0] if ready else None

    def get_status_summary(self) -> Dict:
        """Get summary of task statuses.

        Returns:
            Dictionary with status counts
        """
        total = len(self.tasks)
        if total == 0:
            return {"total": 0, "message": "No tasks yet"}

        statuses = {}
        by_agent = {}

        for task in self.tasks:
            status = task.get("status", "created")
            agent = task.get("assigned_to", "unassigned")

            statuses[status] = statuses.get(status, 0) + 1
            by_agent[agent] = by_agent.get(agent, 0) + 1

        completed = statuses.get("complete", 0)
        completion_pct = round((completed / total) * 100, 1) if total > 0 else 0

        return {
            "total": total,
            "statuses": statuses,
            "by_agent": by_agent,
            "completed": completed,
            "completion_percentage": completion_pct,
        }

    def get_agent_workload(self) -> Dict[str, List[Dict]]:
        """Get current workload for each agent type.

        Returns:
            Dictionary mapping agent type to list of assigned tasks
        """
        workload = {}
        for task in self.tasks:
            if task.get("status") in ["assigned", "in_progress"]:
                agent = task.get("assigned_to", "unassigned")
                if agent not in workload:
                    workload[agent] = []
                workload[agent].append(
                    {
                        "task_number": task.get("task_number"),
                        "title": task.get("title"),
                        "status": task.get("status"),
                        "priority": task.get("priority"),
                    }
                )
        return workload

    def suggest_next_agents(self) -> List[Dict]:
        """Suggest which agents should be spawned next.

        Returns:
            List of suggestions with agent type and task
        """
        suggestions = []

        # Check each agent type
        for agent_type in ["ARCH", "BE", "FE", "QA", "OPS"]:
            next_task = self.get_next_task_for_agent(agent_type)
            if next_task:
                suggestions.append(
                    {
                        "agent_type": agent_type,
                        "task_number": next_task.get("task_number"),
                        "task_title": next_task.get("title"),
                        "priority": next_task.get("priority"),
                        "complexity": next_task.get("estimated_complexity"),
                    }
                )

        # Sort by priority
        priority_order = {"high": 3, "medium": 2, "low": 1}
        suggestions.sort(key=lambda s: priority_order.get(s["priority"], 2), reverse=True)

        return suggestions

    def print_status(self):
        """Print current status to console."""
        print("\n" + "=" * 60)
        print("TASK COORDINATOR STATUS")
        print("=" * 60)

        summary = self.get_status_summary()

        if summary.get("total", 0) == 0:
            print("\n⚠️  No tasks found. Run PM agent first to create tasks.")
            return

        print(f"\n📊 Total Tasks: {summary['total']}")
        print(f"✅ Completed: {summary['completed']} ({summary['completion_percentage']}%)")

        print("\n📈 Status Breakdown:")
        for status, count in summary.get("statuses", {}).items():
            print(f"   {status}: {count}")

        print("\n👥 Tasks by Agent:")
        for agent, count in summary.get("by_agent", {}).items():
            print(f"   {agent}: {count}")

        print("\n🔄 Current Workload:")
        workload = self.get_agent_workload()
        if workload:
            for agent, tasks in workload.items():
                print(f"\n   {agent}:")
                for task in tasks:
                    print(f"      - {task['task_number']}: {task['title']} [{task['status']}]")
        else:
            print("   No active tasks")

        print("\n🎯 Next Recommended Agents to Spawn:")
        suggestions = self.suggest_next_agents()
        if suggestions:
            for i, sug in enumerate(suggestions[:5], 1):  # Top 5
                print(
                    f"   {i}. {sug['agent_type']}: {sug['task_number']} - {sug['task_title'][:50]} "
                    f"[{sug['priority']}] (complexity: {sug['complexity']})"
                )
        else:
            print("   No ready tasks. Check for blockers or dependencies.")

        print("\n" + "=" * 60 + "\n")


def main():
    """Main entry point for coordinator."""
    coordinator = TaskCoordinator()
    coordinator.print_status()


if __name__ == "__main__":
    main()
