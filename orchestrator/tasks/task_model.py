"""Task model and related data structures."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid


class TaskType(str, Enum):
    """Task type enumeration."""

    FEATURE = "feature"
    BUG = "bug"
    REFACTOR = "refactor"
    TEST = "test"
    DOCS = "docs"
    DEVOPS = "devops"
    ARCHITECTURE = "architecture"


class TaskPriority(str, Enum):
    """Task priority enumeration."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    """Task status enumeration."""

    CREATED = "created"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    IN_REVIEW = "in_review"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    MERGED = "merged"
    TESTED = "tested"
    COMPLETE = "complete"
    FAILED = "failed"


class Task(BaseModel):
    """Task model representing a unit of work."""

    # Core identifiers
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    task_number: Optional[str] = None  # e.g., "BE-002"
    title: str
    description: str

    # Classification
    type: TaskType = TaskType.FEATURE
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.CREATED

    # Assignment
    assigned_to: Optional[str] = None  # Agent type (BE, FE, QA, etc.)
    assigned_agent_id: Optional[str] = None  # Specific agent instance ID

    # Dependencies
    dependencies: List[str] = Field(default_factory=list)  # List of task IDs
    blocks: List[str] = Field(default_factory=list)  # Tasks this blocks

    # Requirements
    acceptance_criteria: List[str] = Field(default_factory=list)
    estimated_complexity: int = Field(default=5, ge=1, le=10)

    # Implementation details
    branch_name: Optional[str] = None
    pr_url: Optional[str] = None
    commit_shas: List[str] = Field(default_factory=list)

    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)  # File paths, endpoints, etc.
    labels: List[str] = Field(default_factory=list)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    assigned_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Error tracking
    error_message: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3

    def assign(self, agent_type: str, agent_id: Optional[str] = None):
        """Assign task to an agent.

        Args:
            agent_type: Agent type (BE, FE, etc.)
            agent_id: Specific agent instance ID
        """
        self.assigned_to = agent_type
        self.assigned_agent_id = agent_id
        self.status = TaskStatus.ASSIGNED
        self.assigned_at = datetime.now()

    def start(self):
        """Mark task as started."""
        self.status = TaskStatus.IN_PROGRESS
        self.started_at = datetime.now()

    def complete(self):
        """Mark task as complete."""
        self.status = TaskStatus.COMPLETE
        self.completed_at = datetime.now()

    def fail(self, error: str):
        """Mark task as failed.

        Args:
            error: Error message
        """
        self.status = TaskStatus.FAILED
        self.error_message = error
        self.completed_at = datetime.now()

    def block(self, reason: str):
        """Mark task as blocked.

        Args:
            reason: Reason for blocking
        """
        self.status = TaskStatus.BLOCKED
        self.error_message = reason

    def can_retry(self) -> bool:
        """Check if task can be retried.

        Returns:
            True if retry count is below max retries
        """
        return self.retry_count < self.max_retries

    def increment_retry(self):
        """Increment retry counter."""
        self.retry_count += 1

    def is_ready(self, completed_task_ids: List[str]) -> bool:
        """Check if task is ready to be executed.

        Args:
            completed_task_ids: List of completed task IDs

        Returns:
            True if all dependencies are complete
        """
        if not self.dependencies:
            return True
        return all(dep_id in completed_task_ids for dep_id in self.dependencies)

    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary.

        Returns:
            Dictionary representation
        """
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Task":
        """Create task from dictionary.

        Args:
            data: Dictionary representation

        Returns:
            Task instance
        """
        return cls.model_validate(data)

    def __repr__(self) -> str:
        """String representation."""
        return f"<Task {self.task_number or self.id[:8]} ({self.type}) - {self.status}>"


class TaskFilter(BaseModel):
    """Filter criteria for tasks."""

    status: Optional[List[TaskStatus]] = None
    assigned_to: Optional[List[str]] = None
    priority: Optional[List[TaskPriority]] = None
    type: Optional[List[TaskType]] = None
    has_dependencies: Optional[bool] = None
    is_blocked: Optional[bool] = None


class TaskSortBy(str, Enum):
    """Task sorting options."""

    CREATED_AT = "created_at"
    PRIORITY = "priority"
    COMPLEXITY = "estimated_complexity"
    STATUS = "status"
