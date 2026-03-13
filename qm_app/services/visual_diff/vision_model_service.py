"""
Vision Model Service
Utility service to read and manage available vision models from configuration
"""

import yaml
from pathlib import Path
from typing import List, Dict, Optional
from django.conf import settings
from qm_app.utils.logger import app_logger as logger


class VisionModelService:
    """Service to manage vision model configurations"""

    @staticmethod
    def get_vision_models() -> List[Dict[str, str]]:
        """
        Read available vision models from visual_model.yaml

        Returns:
            List of dictionaries containing model information:
            [
                {'name': 'model/name', 'price': '0.05'},
                ...
            ]
        """
        try:
            # Get config file path
            config_path = Path(settings.BASE_DIR) / 'config' / 'visual_model.yaml'

            if not config_path.exists():
                logger.warning(f"visual_model.yaml not found at {config_path}")
                return VisionModelService._get_default_models()

            # Read YAML file
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)

            # Extract models list
            models = config.get('models', [])

            if not models:
                logger.warning("No models found in visual_model.yaml")
                return VisionModelService._get_default_models()

            return models

        except Exception as e:
            logger.error(f"Error reading vision models from config: {str(e)}", exc_info=True)
            return VisionModelService._get_default_models()

    @staticmethod
    def _get_default_models() -> List[Dict[str, str]]:
        """
        Return default models if config file is not available

        Returns:
            List of default model configurations
        """
        return [
            {'name': 'qwen/qwen2.5-vl-32b-instruct', 'price': '0.05'},
            {'name': 'mistralai/mistral-small-3.1-24b-instruct', 'price': '0.05'},
            {'name': 'meta-llama/llama-3.2-11b-vision-instruct', 'price': '0.0'},
        ]

    @staticmethod
    def get_default_model() -> str:
        """
        Get the default vision model name

        Returns:
            Default model name string
        """
        models = VisionModelService.get_vision_models()
        if models:
            return models[0]['name']
        return 'qwen/qwen2.5-vl-32b-instruct'

    @staticmethod
    def is_valid_model(model_name: str) -> bool:
        """
        Check if a model name is valid

        Args:
            model_name: Model name to validate

        Returns:
            True if model is in the configuration, False otherwise
        """
        models = VisionModelService.get_vision_models()
        valid_names = [model['name'] for model in models]
        return model_name in valid_names

    @staticmethod
    def get_model_info(model_name: str) -> Optional[Dict[str, str]]:
        """
        Get detailed information about a specific model

        Args:
            model_name: Model name to look up

        Returns:
            Dictionary with model info or None if not found
        """
        models = VisionModelService.get_vision_models()
        for model in models:
            if model['name'] == model_name:
                return model
        return None
