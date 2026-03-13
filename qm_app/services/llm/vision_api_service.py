"""
Vision API Service - Vision-specific operations for image analysis.

This service inherits from OpenRouterService and provides vision-specific
functionality for analyzing images with LLM models. It supports flexible
payload preparation through functional programming patterns.
"""

import sys
import asyncio
from pathlib import Path
from typing import Callable, Optional, List, Dict, Any

# Add project root to path
project_root = Path(__file__).resolve().parents[3]
sys.path.append(str(project_root))
from qm_app.services.llm.openrouter_service import OpenRouterService
from qm_app.services.llm.models.open_router_model import (
    OpenRouterPayload,
    Message
)
from qm_app.services.llm.exceptions import VisionAPIError


class VisionAPIService(OpenRouterService):
    """Vision-specific operations inherits OpenRouterService"""

    def __init__(self, model: str = "qwen/qwen3-vl-8b-instruct"):
        """
        Initialize VisionAPIService.

        Args:
            model: Model name to use for vision operations
        """
        # Initialize parent class
        super().__init__(model=model)
        self.model = model

    def _default_prepare_payload(
        self,
        prompt: str,
        images: List[str],
        temperature: float = 0.0,
        max_tokens: int = 1000
    ) -> OpenRouterPayload:
        """Default payload preparation function for vision API"""
        # Create message with text + images using Message objects
        user_message = Message(role="user")
        user_message.add_text(prompt)
        for img_url in images:
            user_message.add_image(img_url)

        # Create payload using parent's prepare_payload method
        return self.prepare_payload(
            messages=[user_message],
            temperature=temperature,
            max_tokens=max_tokens
        )

    async def analyze_images(
        self,
        prompt: str,
        images: List[str],  # URLs or base64
        temperature: float = 0.0,
        max_tokens: int = 1000,
        cache_enabled: Optional[bool] = None,
        prepare_payload_fn: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Analyze images with vision model.

        Args:
            prompt: Text prompt for the vision model
            images: List of image URLs or base64 encoded images
            temperature: Temperature parameter for the model
            max_tokens: Maximum tokens in response
            cache_enabled: Whether to enable caching for this request
            prepare_payload_fn: Optional custom payload preparation function.
                                If None, uses default preparation.
                                Can be sync or async function.

        Returns:
            Dictionary containing vision analysis results

        Raises:
            VisionAPIError: If payload preparation fails or API call fails
        """
        try:
            # Use provided payload preparation function or default
            if prepare_payload_fn is None:
                prepare_payload_fn = self._default_prepare_payload

            # Prepare payload using the function (handle both sync and async)
            if asyncio.iscoroutinefunction(prepare_payload_fn):
                payload = await prepare_payload_fn(prompt, images, temperature, max_tokens)
            else:
                payload = prepare_payload_fn(prompt, images, temperature, max_tokens)

            # Ensure payload is OpenRouterPayload object
            if not isinstance(payload, OpenRouterPayload):
                raise ValueError("prepare_payload_fn must return OpenRouterPayload object")

            # Call inherited async API method with retry and caching
            response = await self.call_api_async(payload=payload, cache_enabled=cache_enabled)

            # Parse vision response
            return self._parse_vision_response(response)
        except Exception as e:
            raise VisionAPIError(f"Vision API analysis failed: {str(e)}") from e

    def _parse_vision_response(self, response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract vision analysis results from API response.

        Args:
            response: API response dictionary

        Returns:
            Dictionary containing parsed vision analysis results
        """
        # Parse response.choices[0].message.content
        content = self.parse_response(response)
        return {
            "content": content,
            "raw_response": response
        }


async def main():
    vision_api = VisionAPIService()
    response = await vision_api.analyze_images(
        prompt="What is in the image?",
        images=["https://gips3.baidu.com/it/u=1821127123,1149655687&fm=3028&app=3028&f=JPEG&fmt=auto?w=720&h=1280"]
    )
    print(response)

if __name__ == "__main__":
    asyncio.run(main())
