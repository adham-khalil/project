"""Claude API client wrapper for agent interactions."""

import json
from typing import Any, Dict, List, Optional, Union
from anthropic import Anthropic, AnthropicBedrock
import structlog

from orchestrator.config import config

logger = structlog.get_logger()


class ClaudeClient:
    """Wrapper for Anthropic Claude API with retries and error handling."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize Claude client.

        Args:
            api_key: Anthropic API key. If not provided, uses config.
        """
        self.api_key = api_key or config.anthropic.api_key
        if not self.api_key:
            raise ValueError("Anthropic API key is required")

        self.client = Anthropic(api_key=self.api_key)
        self.sonnet_model = config.anthropic.sonnet_model
        self.haiku_model = config.anthropic.haiku_model
        self.max_tokens = config.anthropic.max_tokens
        self.temperature = config.anthropic.temperature

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        model: str = "sonnet",
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        stop_sequences: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Generate a completion from Claude.

        Args:
            prompt: The user prompt/message
            system: Optional system prompt
            model: Model to use ("sonnet" or "haiku")
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature (0-1)
            tools: Optional list of tools for function calling
            stop_sequences: Optional list of stop sequences

        Returns:
            Dict containing the response and metadata
        """
        model_id = self.sonnet_model if model == "sonnet" else self.haiku_model
        max_tokens = max_tokens or self.max_tokens
        temperature = temperature if temperature is not None else self.temperature

        logger.info(
            "claude_request",
            model=model_id,
            prompt_length=len(prompt),
            system_length=len(system) if system else 0,
            has_tools=bool(tools),
        )

        try:
            messages = [{"role": "user", "content": prompt}]

            kwargs: Dict[str, Any] = {
                "model": model_id,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
            }

            if system:
                kwargs["system"] = system

            if tools:
                kwargs["tools"] = tools

            if stop_sequences:
                kwargs["stop_sequences"] = stop_sequences

            response = self.client.messages.create(**kwargs)

            result = {
                "content": self._extract_content(response),
                "model": response.model,
                "stop_reason": response.stop_reason,
                "usage": {
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                },
                "raw_response": response,
            }

            logger.info(
                "claude_response",
                model=model_id,
                stop_reason=response.stop_reason,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            )

            return result

        except Exception as e:
            logger.error("claude_error", error=str(e), model=model_id)
            raise

    def generate_structured(
        self,
        prompt: str,
        system: Optional[str] = None,
        model: str = "sonnet",
        response_format: Optional[type] = None,
    ) -> Union[Dict[str, Any], Any]:
        """Generate a structured response (JSON) from Claude.

        Args:
            prompt: The user prompt/message
            system: Optional system prompt
            model: Model to use ("sonnet" or "haiku")
            response_format: Optional Pydantic model for validation

        Returns:
            Parsed JSON response or Pydantic model instance
        """
        # Add JSON formatting instruction to system prompt
        json_system = (system or "") + "\n\nYou must respond with valid JSON only. Do not include any text before or after the JSON."

        response = self.generate(
            prompt=prompt,
            system=json_system,
            model=model,
            temperature=0.0,  # Use 0 for structured outputs
        )

        content = response["content"]

        # Try to extract JSON from the response
        try:
            # If response is already JSON, parse it
            if content.strip().startswith("{") or content.strip().startswith("["):
                data = json.loads(content)
            else:
                # Try to find JSON in the response
                start = content.find("{")
                end = content.rfind("}") + 1
                if start >= 0 and end > start:
                    data = json.loads(content[start:end])
                else:
                    raise ValueError("No JSON found in response")

            # Validate with Pydantic if format provided
            if response_format:
                return response_format.model_validate(data)

            return data

        except (json.JSONDecodeError, ValueError) as e:
            logger.error("json_parse_error", error=str(e), content=content)
            raise ValueError(f"Failed to parse JSON response: {e}")

    def _extract_content(self, response) -> str:
        """Extract text content from Claude response.

        Args:
            response: Raw API response

        Returns:
            Extracted text content
        """
        if not response.content:
            return ""

        # Claude returns a list of content blocks
        text_parts = []
        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)

        return "\n".join(text_parts)


# Global client instance
claude_client = ClaudeClient()
