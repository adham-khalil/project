"""Base agent class for all agentic team members."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from datetime import datetime
import structlog

from orchestrator.llm.claude_client import claude_client
from orchestrator.llm.prompts import get_agent_prompt
from orchestrator.config import config

logger = structlog.get_logger()


class AgentStatus:
    """Agent status constants."""

    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    OFFLINE = "offline"


class BaseAgent(ABC):
    """Base class for all agents in the system."""

    def __init__(
        self,
        agent_id: str,
        agent_type: str,
        name: str,
        model: str = "sonnet",
    ):
        """Initialize base agent.

        Args:
            agent_id: Unique identifier for this agent instance
            agent_type: Type code (PM, BE, FE, QA, OPS, CR, IM, ARCH)
            name: Human-readable name
            model: LLM model to use ("sonnet" or "haiku")
        """
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.name = name
        self.model = model
        self.status = AgentStatus.IDLE
        self.current_task_id: Optional[str] = None
        self.system_prompt = get_agent_prompt(agent_type)

        # Stats tracking
        self.tasks_completed = 0
        self.tasks_failed = 0
        self.tokens_used = 0
        self.created_at = datetime.now()
        self.last_active = datetime.now()

        logger.info(
            "agent_initialized",
            agent_id=self.agent_id,
            agent_type=self.agent_type,
            name=self.name,
            model=self.model,
        )

    @abstractmethod
    def execute_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a task assigned to this agent.

        Args:
            task: Task dictionary with all task details

        Returns:
            Result dictionary with status and output
        """
        pass

    def generate_response(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Generate a response using Claude.

        Args:
            prompt: User prompt
            temperature: Optional temperature override
            max_tokens: Optional max tokens override

        Returns:
            Response dictionary from Claude
        """
        try:
            self.last_active = datetime.now()

            response = claude_client.generate(
                prompt=prompt,
                system=self.system_prompt,
                model=self.model,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            # Track token usage
            self.tokens_used += response["usage"]["input_tokens"]
            self.tokens_used += response["usage"]["output_tokens"]

            logger.info(
                "agent_llm_call",
                agent_id=self.agent_id,
                input_tokens=response["usage"]["input_tokens"],
                output_tokens=response["usage"]["output_tokens"],
                total_tokens_used=self.tokens_used,
            )

            return response

        except Exception as e:
            logger.error(
                "agent_llm_error",
                agent_id=self.agent_id,
                error=str(e),
            )
            raise

    def generate_structured_response(
        self,
        prompt: str,
        response_format: Optional[type] = None,
    ) -> Any:
        """Generate a structured (JSON) response using Claude.

        Args:
            prompt: User prompt
            response_format: Optional Pydantic model for validation

        Returns:
            Parsed JSON or Pydantic model instance
        """
        try:
            self.last_active = datetime.now()

            response = claude_client.generate_structured(
                prompt=prompt,
                system=self.system_prompt,
                model=self.model,
                response_format=response_format,
            )

            logger.info(
                "agent_structured_response",
                agent_id=self.agent_id,
                has_format=bool(response_format),
            )

            return response

        except Exception as e:
            logger.error(
                "agent_structured_error",
                agent_id=self.agent_id,
                error=str(e),
            )
            raise

    def set_status(self, status: str, task_id: Optional[str] = None):
        """Update agent status.

        Args:
            status: New status
            task_id: Optional task ID being worked on
        """
        old_status = self.status
        self.status = status
        self.current_task_id = task_id
        self.last_active = datetime.now()

        logger.info(
            "agent_status_change",
            agent_id=self.agent_id,
            old_status=old_status,
            new_status=status,
            task_id=task_id,
        )

    def mark_task_complete(self, success: bool = True):
        """Mark current task as complete.

        Args:
            success: Whether task completed successfully
        """
        if success:
            self.tasks_completed += 1
            logger.info(
                "agent_task_complete",
                agent_id=self.agent_id,
                task_id=self.current_task_id,
                total_completed=self.tasks_completed,
            )
        else:
            self.tasks_failed += 1
            logger.warning(
                "agent_task_failed",
                agent_id=self.agent_id,
                task_id=self.current_task_id,
                total_failed=self.tasks_failed,
            )

        self.set_status(AgentStatus.IDLE)

    def get_stats(self) -> Dict[str, Any]:
        """Get agent statistics.

        Returns:
            Dictionary of agent stats
        """
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "name": self.name,
            "status": self.status,
            "current_task_id": self.current_task_id,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "tokens_used": self.tokens_used,
            "created_at": self.created_at.isoformat(),
            "last_active": self.last_active.isoformat(),
            "uptime_seconds": (datetime.now() - self.created_at).total_seconds(),
        }

    def __repr__(self) -> str:
        """String representation of agent."""
        return f"<{self.__class__.__name__} {self.agent_id} ({self.agent_type}) - {self.status}>"
