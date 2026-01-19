"""Task storage and persistence."""

import json
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import structlog

from orchestrator.tasks.task_model import Task, TaskFilter, TaskStatus, TaskSortBy
from orchestrator.config import config

logger = structlog.get_logger()


class TaskStore:
    """In-memory task store with JSON persistence."""

    def __init__(self, storage_path: Optional[Path] = None):
        """Initialize task store.

        Args:
            storage_path: Path to JSON file for persistence
        """
        self.storage_path = storage_path or (config.orchestrator.checkpoint_dir / "tasks.json")
        self.tasks: Dict[str, Task] = {}
        self._load_from_disk()

    def add(self, task: Task) -> Task:
        """Add a task to the store.

        Args:
            task: Task to add

        Returns:
            Added task
        """
        self.tasks[task.id] = task
        logger.info("task_added", task_id=task.id, task_number=task.task_number, title=task.title)
        self._save_to_disk()
        return task

    def get(self, task_id: str) -> Optional[Task]:
        """Get a task by ID.

        Args:
            task_id: Task ID

        Returns:
            Task if found, None otherwise
        """
        return self.tasks.get(task_id)

    def get_by_number(self, task_number: str) -> Optional[Task]:
        """Get a task by task number (e.g., BE-002).

        Args:
            task_number: Task number

        Returns:
            Task if found, None otherwise
        """
        for task in self.tasks.values():
            if task.task_number == task_number:
                return task
        return None

    def update(self, task: Task) -> Task:
        """Update a task.

        Args:
            task: Updated task

        Returns:
            Updated task
        """
        if task.id not in self.tasks:
            raise ValueError(f"Task {task.id} not found")

        self.tasks[task.id] = task
        logger.info("task_updated", task_id=task.id, status=task.status)
        self._save_to_disk()
        return task

    def delete(self, task_id: str):
        """Delete a task.

        Args:
            task_id: Task ID
        """
        if task_id in self.tasks:
            task = self.tasks.pop(task_id)
            logger.info("task_deleted", task_id=task_id, task_number=task.task_number)
            self._save_to_disk()

    def list_all(self) -> List[Task]:
        """List all tasks.

        Returns:
            List of all tasks
        """
        return list(self.tasks.values())

    def filter(
        self,
        filter_criteria: Optional[TaskFilter] = None,
        sort_by: TaskSortBy = TaskSortBy.CREATED_AT,
        reverse: bool = False,
    ) -> List[Task]:
        """Filter and sort tasks.

        Args:
            filter_criteria: Filter criteria
            sort_by: Field to sort by
            reverse: Reverse sort order

        Returns:
            Filtered and sorted list of tasks
        """
        filtered_tasks = list(self.tasks.values())

        if filter_criteria:
            if filter_criteria.status:
                filtered_tasks = [t for t in filtered_tasks if t.status in filter_criteria.status]

            if filter_criteria.assigned_to:
                filtered_tasks = [t for t in filtered_tasks if t.assigned_to in filter_criteria.assigned_to]

            if filter_criteria.priority:
                filtered_tasks = [t for t in filtered_tasks if t.priority in filter_criteria.priority]

            if filter_criteria.type:
                filtered_tasks = [t for t in filtered_tasks if t.type in filter_criteria.type]

            if filter_criteria.has_dependencies is not None:
                if filter_criteria.has_dependencies:
                    filtered_tasks = [t for t in filtered_tasks if t.dependencies]
                else:
                    filtered_tasks = [t for t in filtered_tasks if not t.dependencies]

            if filter_criteria.is_blocked is not None:
                if filter_criteria.is_blocked:
                    filtered_tasks = [t for t in filtered_tasks if t.status == TaskStatus.BLOCKED]
                else:
                    filtered_tasks = [t for t in filtered_tasks if t.status != TaskStatus.BLOCKED]

        # Sort
        if sort_by == TaskSortBy.CREATED_AT:
            filtered_tasks.sort(key=lambda t: t.created_at, reverse=reverse)
        elif sort_by == TaskSortBy.PRIORITY:
            priority_order = {"high": 3, "medium": 2, "low": 1}
            filtered_tasks.sort(key=lambda t: priority_order.get(t.priority, 0), reverse=reverse)
        elif sort_by == TaskSortBy.COMPLEXITY:
            filtered_tasks.sort(key=lambda t: t.estimated_complexity, reverse=reverse)
        elif sort_by == TaskSortBy.STATUS:
            filtered_tasks.sort(key=lambda t: t.status.value, reverse=reverse)

        return filtered_tasks

    def get_ready_tasks(self) -> List[Task]:
        """Get all tasks ready to be executed (dependencies met).

        Returns:
            List of ready tasks
        """
        completed_ids = [t.id for t in self.tasks.values() if t.status == TaskStatus.COMPLETE]

        ready_tasks = [
            t
            for t in self.tasks.values()
            if t.status in [TaskStatus.CREATED, TaskStatus.ASSIGNED] and t.is_ready(completed_ids)
        ]

        # Sort by priority then complexity
        priority_order = {"high": 3, "medium": 2, "low": 1}
        ready_tasks.sort(key=lambda t: (priority_order.get(t.priority, 0), -t.estimated_complexity), reverse=True)

        return ready_tasks

    def get_active_tasks(self) -> List[Task]:
        """Get all active (in progress) tasks.

        Returns:
            List of active tasks
        """
        return self.filter(TaskFilter(status=[TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW]))

    def get_blocked_tasks(self) -> List[Task]:
        """Get all blocked tasks.

        Returns:
            List of blocked tasks
        """
        return self.filter(TaskFilter(status=[TaskStatus.BLOCKED]))

    def get_completion_stats(self) -> Dict[str, int]:
        """Get task completion statistics.

        Returns:
            Dictionary of statistics
        """
        all_tasks = list(self.tasks.values())
        total = len(all_tasks)

        if total == 0:
            return {
                "total": 0,
                "completed": 0,
                "failed": 0,
                "in_progress": 0,
                "blocked": 0,
                "pending": 0,
                "completion_percentage": 0,
            }

        completed = len([t for t in all_tasks if t.status == TaskStatus.COMPLETE])
        failed = len([t for t in all_tasks if t.status == TaskStatus.FAILED])
        in_progress = len([t for t in all_tasks if t.status == TaskStatus.IN_PROGRESS])
        blocked = len([t for t in all_tasks if t.status == TaskStatus.BLOCKED])
        pending = total - completed - failed - in_progress - blocked

        return {
            "total": total,
            "completed": completed,
            "failed": failed,
            "in_progress": in_progress,
            "blocked": blocked,
            "pending": pending,
            "completion_percentage": round((completed / total) * 100, 1) if total > 0 else 0,
        }

    def _save_to_disk(self):
        """Save tasks to disk."""
        try:
            # Ensure directory exists
            self.storage_path.parent.mkdir(parents=True, exist_ok=True)

            # Convert tasks to dict
            tasks_data = {task_id: task.to_dict() for task_id, task in self.tasks.items()}

            # Write to file
            with open(self.storage_path, "w") as f:
                json.dump(tasks_data, f, indent=2, default=str)

            logger.debug("tasks_saved", count=len(self.tasks), path=str(self.storage_path))

        except Exception as e:
            logger.error("task_save_error", error=str(e), path=str(self.storage_path))

    def _load_from_disk(self):
        """Load tasks from disk."""
        if not self.storage_path.exists():
            logger.info("no_task_file", path=str(self.storage_path))
            return

        try:
            with open(self.storage_path, "r") as f:
                tasks_data = json.load(f)

            # Convert dict to tasks
            self.tasks = {task_id: Task.from_dict(data) for task_id, data in tasks_data.items()}

            logger.info("tasks_loaded", count=len(self.tasks), path=str(self.storage_path))

        except Exception as e:
            logger.error("task_load_error", error=str(e), path=str(self.storage_path))
            self.tasks = {}


# Global task store instance
task_store = TaskStore()
