"""Message schemas for agent communication."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid


class MessagePriority(str, Enum):
    """Message priority levels."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class MessageType(str, Enum):
    """Message type enumeration."""

    TASK_NEW = "task.new"
    TASK_STATUS = "task.status"
    TASK_COMPLETE = "task.complete"
    TASK_FAILED = "task.failed"

    CODE_REVIEW_REQUESTED = "code.review_requested"
    CODE_REVIEW_COMPLETED = "code.review_completed"
    CODE_MERGE_READY = "code.merge_ready"
    CODE_MERGED = "code.merged"
    CODE_CONFLICTS = "code.conflicts"

    API_CHANGES = "api.changes"
    TESTS_FAILED = "tests.failed"
    TESTS_PASSED = "tests.passed"

    DEPLOY_STATUS = "deploy.status"

    QUESTION_BROADCAST = "question.broadcast"
    QUESTION_RESPONSE = "question.response"

    AGENT_STATUS = "agent.status"
    AGENT_HEARTBEAT = "agent.heartbeat"


class Message(BaseModel):
    """Base message model for agent communication."""

    # Identifiers
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: Optional[str] = None  # For threading messages
    timestamp: datetime = Field(default_factory=datetime.now)

    # Routing
    message_type: MessageType
    sender: str  # Agent ID
    recipients: List[str] = Field(default_factory=list)  # List of agent IDs or types
    broadcast: bool = False  # If true, send to all agents

    # Priority
    priority: MessagePriority = MessagePriority.MEDIUM

    # Content
    payload: Dict[str, Any] = Field(default_factory=dict)

    # Response handling
    requires_response: bool = False
    response_timeout_seconds: int = 300  # 5 minutes

    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary."""
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        """Create message from dictionary."""
        return cls.model_validate(data)

    def __repr__(self) -> str:
        """String representation."""
        return f"<Message {self.message_type} from {self.sender} at {self.timestamp}>"


class TaskMessage(Message):
    """Message for task-related communication."""

    def __init__(self, task_id: str, task_data: Optional[Dict[str, Any]] = None, **kwargs):
        """Initialize task message.

        Args:
            task_id: Task ID
            task_data: Optional task data dictionary
            **kwargs: Additional message fields
        """
        payload = {"task_id": task_id}
        if task_data:
            payload["task_data"] = task_data
        super().__init__(payload=payload, **kwargs)


class CodeReviewMessage(Message):
    """Message for code review communication."""

    def __init__(self, pr_url: str, branch_name: str, review_data: Optional[Dict[str, Any]] = None, **kwargs):
        """Initialize code review message.

        Args:
            pr_url: Pull request URL
            branch_name: Branch name
            review_data: Optional review data
            **kwargs: Additional message fields
        """
        payload = {
            "pr_url": pr_url,
            "branch_name": branch_name,
        }
        if review_data:
            payload["review_data"] = review_data
        super().__init__(payload=payload, **kwargs)


class QuestionMessage(Message):
    """Message for asking questions between agents."""

    def __init__(self, question: str, context: Optional[Dict[str, Any]] = None, **kwargs):
        """Initialize question message.

        Args:
            question: The question text
            context: Optional context dictionary
            **kwargs: Additional message fields
        """
        payload = {"question": question}
        if context:
            payload["context"] = context
        super().__init__(
            message_type=MessageType.QUESTION_BROADCAST, requires_response=True, payload=payload, **kwargs
        )


class ResponseMessage(Message):
    """Message for responding to questions."""

    def __init__(self, answer: str, original_message_id: str, **kwargs):
        """Initialize response message.

        Args:
            answer: The answer text
            original_message_id: ID of the original question message
            **kwargs: Additional message fields
        """
        super().__init__(
            message_type=MessageType.QUESTION_RESPONSE,
            correlation_id=original_message_id,
            payload={"answer": answer, "original_message_id": original_message_id},
            **kwargs,
        )
