"""Message queue channel definitions."""

from enum import Enum


class Channel(str, Enum):
    """Message queue channels for agent communication."""

    # Task-related channels
    TASKS_NEW = "tasks.new"
    TASKS_STATUS = "tasks.status"
    TASKS_COMPLETE = "tasks.complete"
    TASKS_FAILED = "tasks.failed"

    # Code review channels
    CODE_REVIEW_REQUESTED = "code.review_requested"
    CODE_REVIEW_COMPLETED = "code.review_completed"
    CODE_MERGE_READY = "code.merge_ready"
    CODE_MERGED = "code.merged"
    CODE_CONFLICTS = "code.conflicts"

    # API and testing channels
    API_CHANGES = "api.changes"
    TESTS_FAILED = "tests.failed"
    TESTS_PASSED = "tests.passed"

    # Deployment channels
    DEPLOY_STATUS = "deploy.status"
    DEPLOY_SUCCESS = "deploy.success"
    DEPLOY_FAILED = "deploy.failed"

    # Communication channels
    QUESTIONS_BROADCAST = "questions.broadcast"
    QUESTIONS_RESPONSE = "questions.response"

    # Agent status channels
    AGENT_STATUS = "agent.status"
    AGENT_HEARTBEAT = "agent.heartbeat"
    AGENT_ERROR = "agent.error"

    # System channels
    SYSTEM_ALERTS = "system.alerts"
    SYSTEM_SHUTDOWN = "system.shutdown"


class AgentChannels:
    """Channel subscriptions for each agent type."""

    @staticmethod
    def get_channels(agent_type: str) -> list[str]:
        """Get list of channels an agent type should subscribe to.

        Args:
            agent_type: Agent type code (PM, BE, FE, QA, OPS, CR, IM, ARCH)

        Returns:
            List of channel names
        """
        # Common channels all agents subscribe to
        common = [
            Channel.SYSTEM_ALERTS,
            Channel.SYSTEM_SHUTDOWN,
            Channel.QUESTIONS_BROADCAST,
        ]

        # Agent-specific channels
        agent_channels = {
            "PM": common
            + [
                Channel.TASKS_STATUS,
                Channel.TASKS_COMPLETE,
                Channel.TASKS_FAILED,
                Channel.AGENT_STATUS,
            ],
            "ARCH": common
            + [
                Channel.TASKS_NEW,
                Channel.QUESTIONS_BROADCAST,
                Channel.API_CHANGES,
            ],
            "BE": common
            + [
                Channel.TASKS_NEW,
                Channel.CODE_REVIEW_COMPLETED,
                Channel.API_CHANGES,
                Channel.TESTS_FAILED,
            ],
            "FE": common
            + [
                Channel.TASKS_NEW,
                Channel.CODE_REVIEW_COMPLETED,
                Channel.API_CHANGES,
                Channel.TESTS_FAILED,
            ],
            "QA": common
            + [
                Channel.TASKS_NEW,
                Channel.CODE_MERGED,
                Channel.TESTS_FAILED,
            ],
            "OPS": common
            + [
                Channel.TASKS_NEW,
                Channel.CODE_MERGED,
                Channel.TESTS_PASSED,
                Channel.DEPLOY_STATUS,
            ],
            "CR": common
            + [
                Channel.CODE_REVIEW_REQUESTED,
            ],
            "IM": common
            + [
                Channel.CODE_MERGE_READY,
                Channel.CODE_CONFLICTS,
                Channel.TESTS_PASSED,
            ],
        }

        return agent_channels.get(agent_type, common)
