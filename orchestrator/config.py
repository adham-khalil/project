"""Configuration management for the agentic orchestrator."""

import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class AnthropicConfig(BaseModel):
    """Anthropic API configuration."""

    api_key: str = Field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    sonnet_model: str = "claude-sonnet-4-5-20250929"
    haiku_model: str = "claude-3-5-haiku-20241022"
    max_tokens: int = 8000
    temperature: float = 0.7


class RedisConfig(BaseModel):
    """Redis configuration."""

    host: str = Field(default_factory=lambda: os.getenv("REDIS_HOST", "localhost"))
    port: int = Field(default_factory=lambda: int(os.getenv("REDIS_PORT", "6379")))
    db: int = 0
    decode_responses: bool = True
    max_connections: int = 10


class PostgresConfig(BaseModel):
    """PostgreSQL configuration."""

    host: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
    port: int = Field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
    user: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "pdr_user"))
    password: str = Field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "pdr_password"))
    database: str = Field(default_factory=lambda: os.getenv("POSTGRES_DB", "pdr_agentic"))

    @property
    def connection_string(self) -> str:
        """Get PostgreSQL connection string."""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"


class GitConfig(BaseModel):
    """Git configuration."""

    main_branch: str = "main"
    develop_branch: str = "develop"
    feature_branch_prefix: str = "feature/"
    commit_author_name: str = "Agentic Orchestrator"
    commit_author_email: str = "agents@pdr-agentic.local"


class OrchestratorConfig(BaseModel):
    """Main orchestrator configuration."""

    project_name: str = "AutoPilot F&B Cash + FP&A"
    project_path: Path = Field(default_factory=lambda: Path.cwd())
    prd_path: Optional[Path] = None

    # Message queue settings
    message_ttl_days: int = 7
    message_ack_timeout_seconds: int = 300  # 5 minutes

    # Agent settings
    max_retries: int = 3
    agent_timeout_seconds: int = 1800  # 30 minutes
    max_active_tasks_per_agent: int = 2

    # LangGraph settings
    checkpoint_dir: Path = Field(default_factory=lambda: Path.cwd() / "orchestrator" / "state")
    enable_checkpoints: bool = True

    # Logging settings
    log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    log_dir: Path = Field(default_factory=lambda: Path.cwd() / "orchestrator" / "logs")


class Config(BaseModel):
    """Global configuration."""

    anthropic: AnthropicConfig = Field(default_factory=AnthropicConfig)
    redis: RedisConfig = Field(default_factory=RedisConfig)
    postgres: PostgresConfig = Field(default_factory=PostgresConfig)
    git: GitConfig = Field(default_factory=GitConfig)
    orchestrator: OrchestratorConfig = Field(default_factory=OrchestratorConfig)

    def validate_config(self) -> bool:
        """Validate that all required configuration is present."""
        if not self.anthropic.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is required")
        return True


# Global config instance
config = Config()
