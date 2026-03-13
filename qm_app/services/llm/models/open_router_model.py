"""
OpenRouter API payload dataclasses for type safety and better structure.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Union


@dataclass
class ImageURL:
    """Represents an image URL structure for OpenRouter API."""
    url: str

    def to_dict(self) -> Dict[str, str]:
        """Convert ImageURL to dictionary."""
        return {
            "url": self.url
        }

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> 'ImageURL':
        """Create ImageURL from dictionary data."""
        return cls(url=data.get("url", ""))


@dataclass
class TextContent:
    """Represents a text content item."""
    type: str = "text"
    text: str = ""

    def to_dict(self) -> Dict[str, str]:
        """Convert TextContent to dictionary."""
        return {
            "type": self.type,
            "text": self.text
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TextContent':
        """Create TextContent from dictionary data."""
        return cls(
            type=data.get("type", "text"),
            text=data.get("text", "")
        )


@dataclass
class ImageContent:
    """Represents an image content item."""
    type: str = "image_url"
    image_url: ImageURL = field(default_factory=lambda: ImageURL(url=""))

    def to_dict(self) -> Dict[str, Any]:
        """Convert ImageContent to dictionary."""
        return {
            "type": self.type,
            "image_url": self.image_url.to_dict()
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ImageContent':
        """Create ImageContent from dictionary data."""
        image_url_data = data.get("image_url", {})
        image_url = ImageURL.from_dict(image_url_data) if image_url_data else ImageURL(url="")
        return cls(
            type=data.get("type", "image_url"),
            image_url=image_url
        )


# Union type for content items
ContentItem = Union[TextContent, ImageContent]


@dataclass
class Message:
    """Represents a message in OpenRouter API format."""
    role: str
    content: List[Union[TextContent, ImageContent]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert Message to dictionary."""
        return {
            "role": self.role,
            "content": [item.to_dict() for item in self.content]
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """Create Message from dictionary data."""
        content_items = []
        content_list = data.get("content", [])

        for item in content_list:
            item_type = item.get("type", "")
            if item_type == "text":
                content_items.append(TextContent.from_dict(item))
            elif item_type == "image_url":
                content_items.append(ImageContent.from_dict(item))

        return cls(
            role=data.get("role", "user"),
            content=content_items
        )

    def add_text(self, text: str) -> None:
        """Add a text content item to the message."""
        self.content.append(TextContent(type="text", text=text))

    def add_image(self, image_url: str) -> None:
        """Add an image content item to the message."""
        self.content.append(ImageContent(
            type="image_url",
            image_url=ImageURL(url=image_url)
        ))


@dataclass
class OpenRouterExtraHeaders:
    """Represents extra headers for OpenRouter API."""
    http_referer: Optional[str] = None
    x_title: Optional[str] = None

    def to_dict(self) -> Dict[str, str]:
        """Convert extra headers to dictionary format."""
        headers = {}
        if self.http_referer:
            headers["HTTP-Referer"] = self.http_referer
        if self.x_title:
            headers["X-Title"] = self.x_title
        return headers

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> 'OpenRouterExtraHeaders':
        """Create OpenRouterExtraHeaders from dictionary data."""
        return cls(
            http_referer=data.get("HTTP-Referer") or data.get("http_referer"),
            x_title=data.get("X-Title") or data.get("x_title")
        )


@dataclass
class OpenRouterPayload:
    """Represents the complete OpenRouter API payload."""
    model: str
    messages: List[Message] = field(default_factory=list)
    extra_headers: OpenRouterExtraHeaders = field(default_factory=lambda: OpenRouterExtraHeaders())
    extra_body: Dict[str, Any] = field(default_factory=dict)
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    response_format: Dict[str, Any] = field(default_factory=lambda: {"type": "json_object"})

    def to_dict(self) -> Dict[str, Any]:
        """Convert OpenRouterPayload to dictionary format."""
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [msg.to_dict() for msg in self.messages]
        }

        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        if self.response_format:
            payload["response_format"] = self.response_format

        # Add extra_body fields
        payload.update(self.extra_body)

        return payload

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OpenRouterPayload':
        """Create OpenRouterPayload from dictionary data."""
        messages = []
        messages_data = data.get("messages", [])
        for msg_data in messages_data:
            messages.append(Message.from_dict(msg_data))

        extra_headers = None
        if "extra_headers" in data:
            extra_headers = OpenRouterExtraHeaders.from_dict(data["extra_headers"])

        return cls(
            model=data.get("model", ""),
            messages=messages,
            extra_headers=extra_headers,
            extra_body=data.get("extra_body", {}),
            temperature=data.get("temperature"),
            max_tokens=data.get("max_tokens"),
            response_format=data.get("response_format") or {"type": "json_object"}
        )

    def add_message(self, message: Message) -> None:
        """Add a message to the payload."""
        self.messages.append(message)

    def get_extra_headers_dict(self) -> Dict[str, str]:
        """Get extra headers as dictionary."""
        if self.extra_headers:
            return self.extra_headers.to_dict()
        return {}


@dataclass
class OpenRouterUsageMetrics:
    """
    Usage metrics extracted from OpenRouter API response.

    Used to track detailed cost and performance metrics for vision API calls.
    Extracted from the raw response 'usage' field.

    Attributes:
        prompt_tokens: Number of input tokens used (from usage.prompt_tokens)
        completion_tokens: Number of output tokens generated (from usage.completion_tokens)
        total_tokens: Total token usage (from usage.total_tokens)
        response_time_ms: Time taken for API call in milliseconds
        model_used: Name of the vision model used
        input_price_per_m: Input price per million tokens (from config)
        output_price_per_m: Output price per million tokens (from config)
        input_cost_usd: Calculated input cost in USD
        output_cost_usd: Calculated output cost in USD
        estimated_cost_usd: Total estimated API cost in USD

    Example usage:
        >>> response = openrouter_service.call_api_sync(payload)
        >>> metrics = OpenRouterUsageMetrics.from_response(response, model="openai/gpt-5.1-codex-mini")
        >>> metrics.calculate_cost(input_price=0.25, output_price=2.0)
        >>> print(f"Total cost: ${metrics.estimated_cost_usd}")
    """

    # Token usage (from OpenRouter response)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    # Timing
    response_time_ms: int = 0

    # Model info
    model_used: str = ""

    # Pricing info (from visual_model.yaml)
    input_price_per_m: float = 0.0   # $/million input tokens
    output_price_per_m: float = 0.0  # $/million output tokens

    # Cost breakdown
    input_cost_usd: float = 0.0
    output_cost_usd: float = 0.0
    estimated_cost_usd: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dict for API response and database storage."""
        return {
            'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'total_tokens': self.total_tokens,
            'response_time_ms': self.response_time_ms,
            'model_used': self.model_used,
            'input_price_per_m': self.input_price_per_m,
            'output_price_per_m': self.output_price_per_m,
            'input_cost_usd': self.input_cost_usd,
            'output_cost_usd': self.output_cost_usd,
            'estimated_cost_usd': self.estimated_cost_usd,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'OpenRouterUsageMetrics':
        """Create from dict (e.g., from database)."""
        return cls(
            prompt_tokens=data.get('prompt_tokens', 0),
            completion_tokens=data.get('completion_tokens', 0),
            total_tokens=data.get('total_tokens', 0),
            response_time_ms=data.get('response_time_ms', 0),
            model_used=data.get('model_used', ''),
            input_price_per_m=data.get('input_price_per_m', 0.0),
            output_price_per_m=data.get('output_price_per_m', 0.0),
            input_cost_usd=data.get('input_cost_usd', 0.0),
            output_cost_usd=data.get('output_cost_usd', 0.0),
            estimated_cost_usd=data.get('estimated_cost_usd', 0.0),
        )

    @classmethod
    def from_response(
        cls,
        response: Dict[str, Any],
        model: str = "",
        response_time_ms: int = 0
    ) -> 'OpenRouterUsageMetrics':
        """
        Extract metrics from OpenRouter API response.

        The OpenRouter response contains a 'usage' field with token counts:
        {
            "id": "...",
            "model": "...",
            "choices": [...],
            "usage": {
                "prompt_tokens": 2870,
                "completion_tokens": 2922,
                "total_tokens": 5792
            }
        }

        Args:
            response: Raw API response dict containing 'usage' field
            model: Model name used for the request (optional, will use response.model if not provided)
            response_time_ms: Time taken for the API call

        Returns:
            OpenRouterUsageMetrics instance with token counts populated
        """
        usage = response.get('usage', {}) or {}

        return cls(
            prompt_tokens=usage.get('prompt_tokens', 0),
            completion_tokens=usage.get('completion_tokens', 0),
            total_tokens=usage.get('total_tokens', 0),
            response_time_ms=response_time_ms,
            model_used=model or response.get('model', ''),
        )

    def calculate_cost(
        self,
        input_price: float = None,
        output_price: float = None
    ) -> 'OpenRouterUsageMetrics':
        """
        Calculate estimated cost based on token usage and pricing.

        Cost Formula:
        - Input cost = (prompt_tokens / 1,000,000) * input_price
        - Output cost = (completion_tokens / 1,000,000) * output_price
        - Total cost = input_cost + output_cost

        Pricing is in $/million tokens. For example:
        - input_price = 0.25 means $0.25 per million input tokens
        - output_price = 2.0 means $2.00 per million output tokens

        Args:
            input_price: Price per million input tokens ($/M). If None, uses self.input_price_per_m
            output_price: Price per million output tokens ($/M). If None, uses self.output_price_per_m

        Returns:
            self (for method chaining)

        Example:
            >>> metrics = OpenRouterUsageMetrics.from_response(response)
            >>> metrics.calculate_cost(input_price=0.25, output_price=2.0)
            >>> # For 2870 prompt tokens and 2922 completion tokens:
            >>> # Input cost = (2870 / 1,000,000) * 0.25 = $0.0007175
            >>> # Output cost = (2922 / 1,000,000) * 2.0 = $0.005844
            >>> # Total = $0.0065615
        """
        # Use provided prices or fall back to stored prices
        inp_price = input_price if input_price is not None else self.input_price_per_m
        out_price = output_price if output_price is not None else self.output_price_per_m

        # Store the prices used
        self.input_price_per_m = inp_price
        self.output_price_per_m = out_price

        # Calculate costs (price is per million tokens)
        self.input_cost_usd = (self.prompt_tokens / 1_000_000) * inp_price
        self.output_cost_usd = (self.completion_tokens / 1_000_000) * out_price
        self.estimated_cost_usd = round(self.input_cost_usd + self.output_cost_usd, 8)

        return self

    def load_pricing_from_config(self, model_name: str = None) -> 'OpenRouterUsageMetrics':
        """
        Load pricing from visual_model.yaml config for the specified model.

        Reads the input_price and output_price from config/visual_model.yaml:

        models:
        - name: "openai/gpt-5.1-codex-mini"
          price: "0.25"
          input_price: "0.25"
          output_price: "2"

        Args:
            model_name: Model name to look up. If None, uses self.model_used

        Returns:
            self (for method chaining)
        """
        from qm_app.services.configuration_service.configuration_service import ConfigurationService

        model = model_name or self.model_used
        if not model:
            return self

        try:
            config_service = ConfigurationService()
            config = config_service.get_config('visual_model')

            if not config:
                return self

            models = config.get('models', [])
            for model_config in models:
                if model_config.get('name') == model:
                    # Read prices from config (stored as strings, convert to float)
                    self.input_price_per_m = float(model_config.get('input_price', 0))
                    self.output_price_per_m = float(model_config.get('output_price', 0))
                    break

        except Exception:
            # Fall back to default pricing if config read fails
            pass

        return self

    def calculate_cost_from_config(self, model_name: str = None) -> 'OpenRouterUsageMetrics':
        """
        Load pricing from config and calculate cost.

        Convenience method that combines load_pricing_from_config() and calculate_cost().

        Args:
            model_name: Model name to look up. If None, uses self.model_used

        Returns:
            self (for method chaining)

        Example:
            >>> metrics = OpenRouterUsageMetrics.from_response(response, model="openai/gpt-5.1-codex-mini")
            >>> metrics.calculate_cost_from_config()
            >>> print(f"Cost: ${metrics.estimated_cost_usd:.6f}")
        """
        return self.load_pricing_from_config(model_name).calculate_cost()
