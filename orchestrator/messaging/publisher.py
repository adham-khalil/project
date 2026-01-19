"""Message publisher for agent communication."""

from typing import Any, Dict, List, Optional
import structlog

from orchestrator.messaging.redis_client import redis_client
from orchestrator.messaging.schemas import (
    Message,
    MessageType,
    MessagePriority,
    TaskMessage,
    CodeReviewMessage,
    QuestionMessage,
    ResponseMessage,
)
from orchestrator.messaging.channels import Channel

logger = structlog.get_logger()


class MessagePublisher:
    """Publish messages to the message queue."""

    def __init__(self):
        """Initialize message publisher."""
        self.redis = redis_client

    def publish(self, channel: str, message: Message) -> bool:
        """Publish a message to a channel.

        Args:
            channel: Channel name
            message: Message object

        Returns:
            True if published successfully
        """
        return self.redis.publish_message(channel, message)

    def publish_task_new(
        self,
        sender: str,
        task_id: str,
        task_data: Dict[str, Any],
        recipients: List[str],
    ) -> bool:
        """Publish a new task assignment.

        Args:
            sender: Sender agent ID
            task_id: Task ID
            task_data: Task data dictionary
            recipients: List of recipient agent types

        Returns:
            True if published
        """
        message = TaskMessage(
            task_id=task_id,
            task_data=task_data,
            message_type=MessageType.TASK_NEW,
            sender=sender,
            recipients=recipients,
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.TASKS_NEW, message)

    def publish_task_status(
        self,
        sender: str,
        task_id: str,
        status: str,
        message_text: Optional[str] = None,
    ) -> bool:
        """Publish a task status update.

        Args:
            sender: Sender agent ID
            task_id: Task ID
            status: New status
            message_text: Optional status message

        Returns:
            True if published
        """
        payload = {"task_id": task_id, "status": status}
        if message_text:
            payload["message"] = message_text

        message = Message(
            message_type=MessageType.TASK_STATUS,
            sender=sender,
            payload=payload,
            broadcast=True,
        )
        return self.publish(Channel.TASKS_STATUS, message)

    def publish_task_complete(
        self,
        sender: str,
        task_id: str,
        result: Dict[str, Any],
    ) -> bool:
        """Publish task completion.

        Args:
            sender: Sender agent ID
            task_id: Task ID
            result: Result data

        Returns:
            True if published
        """
        message = Message(
            message_type=MessageType.TASK_COMPLETE,
            sender=sender,
            payload={"task_id": task_id, "result": result},
            broadcast=True,
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.TASKS_COMPLETE, message)

    def publish_task_failed(
        self,
        sender: str,
        task_id: str,
        error: str,
    ) -> bool:
        """Publish task failure.

        Args:
            sender: Sender agent ID
            task_id: Task ID
            error: Error message

        Returns:
            True if published
        """
        message = Message(
            message_type=MessageType.TASK_FAILED,
            sender=sender,
            payload={"task_id": task_id, "error": error},
            broadcast=True,
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.TASKS_FAILED, message)

    def publish_code_review_request(
        self,
        sender: str,
        pr_url: str,
        branch_name: str,
        task_id: str,
    ) -> bool:
        """Publish code review request.

        Args:
            sender: Sender agent ID
            pr_url: Pull request URL
            branch_name: Branch name
            task_id: Associated task ID

        Returns:
            True if published
        """
        message = CodeReviewMessage(
            pr_url=pr_url,
            branch_name=branch_name,
            review_data={"task_id": task_id},
            message_type=MessageType.CODE_REVIEW_REQUESTED,
            sender=sender,
            recipients=["CR"],
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.CODE_REVIEW_REQUESTED, message)

    def publish_code_review_complete(
        self,
        sender: str,
        pr_url: str,
        approved: bool,
        feedback: Optional[List[str]] = None,
        original_author: Optional[str] = None,
    ) -> bool:
        """Publish code review completion.

        Args:
            sender: Sender agent ID (CR agent)
            pr_url: Pull request URL
            approved: Whether PR is approved
            feedback: Optional list of feedback items
            original_author: Original PR author agent ID

        Returns:
            True if published
        """
        review_data = {"approved": approved}
        if feedback:
            review_data["feedback"] = feedback

        message = Message(
            message_type=MessageType.CODE_REVIEW_COMPLETED,
            sender=sender,
            recipients=[original_author] if original_author else [],
            broadcast=not original_author,
            payload={"pr_url": pr_url, "review_data": review_data},
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.CODE_REVIEW_COMPLETED, message)

    def publish_question(
        self,
        sender: str,
        question: str,
        recipients: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Publish a question to other agents.

        Args:
            sender: Sender agent ID
            question: Question text
            recipients: Optional specific recipients
            context: Optional context dictionary

        Returns:
            True if published
        """
        message = QuestionMessage(
            question=question,
            context=context,
            sender=sender,
            recipients=recipients or [],
            broadcast=not recipients,
        )
        return self.publish(Channel.QUESTIONS_BROADCAST, message)

    def publish_response(
        self,
        sender: str,
        answer: str,
        original_message_id: str,
        recipient: str,
    ) -> bool:
        """Publish a response to a question.

        Args:
            sender: Sender agent ID
            answer: Answer text
            original_message_id: ID of original question message
            recipient: Recipient agent ID

        Returns:
            True if published
        """
        message = ResponseMessage(
            answer=answer,
            original_message_id=original_message_id,
            sender=sender,
            recipients=[recipient],
        )
        return self.publish(Channel.QUESTIONS_RESPONSE, message)

    def publish_api_changes(
        self,
        sender: str,
        changes: List[Dict[str, Any]],
        api_spec_url: Optional[str] = None,
    ) -> bool:
        """Publish API contract changes.

        Args:
            sender: Sender agent ID (ARCH or BE)
            changes: List of API changes
            api_spec_url: Optional URL to OpenAPI spec

        Returns:
            True if published
        """
        payload = {"changes": changes}
        if api_spec_url:
            payload["api_spec_url"] = api_spec_url

        message = Message(
            message_type=MessageType.API_CHANGES,
            sender=sender,
            payload=payload,
            broadcast=True,
            priority=MessagePriority.HIGH,
        )
        return self.publish(Channel.API_CHANGES, message)


# Global publisher instance
publisher = MessagePublisher()
