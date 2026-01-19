"""Redis client for message queue and state management."""

import json
from typing import Any, Dict, List, Optional, Callable
import redis
from redis.exceptions import RedisError
import structlog

from orchestrator.config import config
from orchestrator.messaging.schemas import Message

logger = structlog.get_logger()


class RedisClient:
    """Redis client wrapper with connection pooling and error handling."""

    def __init__(self):
        """Initialize Redis client."""
        self.config = config.redis
        self.client: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None
        self._connect()

    def _connect(self):
        """Establish Redis connection."""
        try:
            self.client = redis.Redis(
                host=self.config.host,
                port=self.config.port,
                db=self.config.db,
                decode_responses=self.config.decode_responses,
                max_connections=self.config.max_connections,
            )

            # Test connection
            self.client.ping()

            logger.info(
                "redis_connected",
                host=self.config.host,
                port=self.config.port,
                db=self.config.db,
            )

        except RedisError as e:
            logger.error("redis_connection_error", error=str(e))
            raise ConnectionError(f"Failed to connect to Redis: {e}")

    def publish_message(self, channel: str, message: Message) -> bool:
        """Publish a message to a Redis channel.

        Args:
            channel: Channel name
            message: Message object

        Returns:
            True if published successfully
        """
        try:
            message_json = json.dumps(message.to_dict(), default=str)
            subscribers = self.client.publish(channel, message_json)

            logger.info(
                "message_published",
                channel=channel,
                message_id=message.message_id,
                message_type=message.message_type,
                subscribers=subscribers,
            )

            return True

        except Exception as e:
            logger.error(
                "publish_error",
                channel=channel,
                message_id=message.message_id,
                error=str(e),
            )
            return False

    def subscribe(self, channels: List[str], callback: Callable[[str, Message], None]):
        """Subscribe to Redis channels and process messages.

        Args:
            channels: List of channel names
            callback: Function to call for each message
        """
        try:
            self.pubsub = self.client.pubsub()
            self.pubsub.subscribe(*channels)

            logger.info("subscribed_to_channels", channels=channels)

            # Listen for messages
            for message in self.pubsub.listen():
                if message["type"] == "message":
                    channel = message["channel"]
                    try:
                        data = json.loads(message["data"])
                        msg = Message.from_dict(data)
                        callback(channel, msg)
                    except Exception as e:
                        logger.error("message_processing_error", channel=channel, error=str(e))

        except Exception as e:
            logger.error("subscribe_error", channels=channels, error=str(e))
            raise

    def unsubscribe(self, channels: Optional[List[str]] = None):
        """Unsubscribe from channels.

        Args:
            channels: List of channel names, or None to unsubscribe from all
        """
        if self.pubsub:
            if channels:
                self.pubsub.unsubscribe(*channels)
            else:
                self.pubsub.unsubscribe()
            logger.info("unsubscribed_from_channels", channels=channels)

    # Key-Value operations for state management

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set a key-value pair in Redis.

        Args:
            key: Key name
            value: Value (will be JSON serialized)
            ttl: Optional TTL in seconds

        Returns:
            True if successful
        """
        try:
            value_json = json.dumps(value, default=str)
            if ttl:
                self.client.setex(key, ttl, value_json)
            else:
                self.client.set(key, value_json)
            return True
        except Exception as e:
            logger.error("redis_set_error", key=key, error=str(e))
            return False

    def get(self, key: str) -> Optional[Any]:
        """Get a value from Redis.

        Args:
            key: Key name

        Returns:
            Value or None if not found
        """
        try:
            value = self.client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error("redis_get_error", key=key, error=str(e))
            return None

    def delete(self, key: str) -> bool:
        """Delete a key from Redis.

        Args:
            key: Key name

        Returns:
            True if deleted
        """
        try:
            return bool(self.client.delete(key))
        except Exception as e:
            logger.error("redis_delete_error", key=key, error=str(e))
            return False

    def exists(self, key: str) -> bool:
        """Check if a key exists.

        Args:
            key: Key name

        Returns:
            True if exists
        """
        try:
            return bool(self.client.exists(key))
        except Exception as e:
            logger.error("redis_exists_error", key=key, error=str(e))
            return False

    def keys(self, pattern: str = "*") -> List[str]:
        """Get keys matching a pattern.

        Args:
            pattern: Key pattern (e.g., "agent:*")

        Returns:
            List of matching keys
        """
        try:
            return self.client.keys(pattern)
        except Exception as e:
            logger.error("redis_keys_error", pattern=pattern, error=str(e))
            return []

    # Hash operations

    def hset(self, name: str, mapping: Dict[str, Any]) -> bool:
        """Set hash fields.

        Args:
            name: Hash name
            mapping: Dictionary of field-value pairs

        Returns:
            True if successful
        """
        try:
            # JSON serialize values
            serialized = {k: json.dumps(v, default=str) for k, v in mapping.items()}
            self.client.hset(name, mapping=serialized)
            return True
        except Exception as e:
            logger.error("redis_hset_error", name=name, error=str(e))
            return False

    def hget(self, name: str, key: str) -> Optional[Any]:
        """Get a hash field value.

        Args:
            name: Hash name
            key: Field name

        Returns:
            Field value or None
        """
        try:
            value = self.client.hget(name, key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            logger.error("redis_hget_error", name=name, key=key, error=str(e))
            return None

    def hgetall(self, name: str) -> Dict[str, Any]:
        """Get all hash fields.

        Args:
            name: Hash name

        Returns:
            Dictionary of field-value pairs
        """
        try:
            data = self.client.hgetall(name)
            return {k: json.loads(v) for k, v in data.items()}
        except Exception as e:
            logger.error("redis_hgetall_error", name=name, error=str(e))
            return {}

    def close(self):
        """Close Redis connections."""
        if self.pubsub:
            self.pubsub.close()
        if self.client:
            self.client.close()
        logger.info("redis_connections_closed")


# Global Redis client instance
redis_client = RedisClient()
