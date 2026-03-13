"""
Visual Diff Analyzer - Image URL Converter (REFACTORED)
Converts internal image URLs to MinIO S3 storage with presigned URLs

Changes from original:
- Delegates image download/conversion to ImageConvertService
- Stores images in MinIO S3 instead of data URIs
- Uses presigned URLs for image access
- Delegates DB cache checking to ImageConvertService
- Maintains same public API and behavior
"""

import asyncio
from typing import List, Optional, Dict, Tuple
from pathlib import Path
import os


# Django setup
import django
from django.conf import settings

if not settings.configured:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
    django.setup()

from qm_app.utils.logger import app_logger as logger
from qm_app.services.visual_diff.data_model import TestCase, TestGroup, ImageModel
from qm_app.services.image_convert_service.image_convert_service import ImageConvertService
from qm_app.services.image_convert_service.models import ImageConversionResult
from qm_app.services.image_convert_service.minio_storage_service import MinIOStorageService
from qm_app.services.storage import get_visual_diff_storage


class ImageURLConverter:
    """
    Convert internal image URLs to MinIO S3 storage with presigned URLs

    This class now delegates image conversion to ImageConvertService and
    stores images in MinIO S3. All caching logic (Redis and database) is
    handled by ImageConvertService.
    """

    def __init__(
        self,
        credentials: Optional[Dict[str, str]] = None,
        concurrency_limit: int = 10,
        max_image_size: int = 5 * 1024 * 1024,  # 5MB limit
        cache_enabled: bool = True,  # Enable Redis caching for MinIO object keys
        bucket_name: Optional[str] = None,  # MinIO bucket name (deprecated, uses centralized config)
        ttl_days: int = 7  # Time-to-live (deprecated, uses centralized config)
    ):
        """
        Initialize Image URL Converter with MinIO S3 storage

        Args:
            credentials: Authentication credentials for internal URLs
            concurrency_limit: Maximum concurrent image downloads
            max_image_size: Maximum image size to process (bytes)
            cache_enabled: Enable Redis caching for MinIO object keys
            bucket_name: MinIO bucket name (deprecated, uses centralized config)
            ttl_days: Time-to-live (deprecated, uses centralized config)
        """
        self.credentials = credentials
        self.concurrency_limit = concurrency_limit
        self.max_image_size = max_image_size

        # Use centralized storage service for visual diff images
        self.storage_service = get_visual_diff_storage()

        # Initialize ImageConvertService with dedicated storage service
        self.image_convert_service = ImageConvertService(
            concurrency_limit=concurrency_limit,
            cache_enabled=cache_enabled,
            storage_service=self.storage_service
        )

        # Configure authentication in download service if credentials provided
        if credentials:
            self._configure_authentication(credentials)

        logger.info(
            f"ImageURLConverter initialized with MinIO S3 storage "
            f"(bucket={bucket_name}, concurrency={concurrency_limit}, "
            f"cache_enabled={cache_enabled}, ttl_days={ttl_days})"
        )

    def _configure_authentication(self, credentials: Dict[str, str]):
        """
        Configure authentication in ImageConvertService's download service

        Args:
            credentials: Dict with 'username' and 'password' keys
        """
        if not isinstance(credentials, dict):
            logger.warning("Invalid credentials format, skipping authentication setup")
            return

        username = credentials.get('username', '')
        password = credentials.get('password', '')

        if username and password:
            # Set auth headers in the download service
            import base64
            auth_string = f"{username}:{password}"
            auth_bytes = auth_string.encode('ascii')
            auth_b64 = base64.b64encode(auth_bytes).decode('ascii')

            # Update download service headers
            self.image_convert_service.download_service.auth_headers = {
                'Authorization': f'Basic {auth_b64}'
            }
            logger.info("Authentication configured for image downloads")

    async def convert_image_url(
        self,
        url: str,
        test_id: str = None,
        scenario: str = None,
        screenshot_name: str = None,
        image_type: str = None
    ) -> ImageConversionResult:
        """
        Convert single image URL and store in MinIO S3

        Args:
            url: Original image URL
            test_id: Test case ID (for MinIO storage path)
            scenario: Test scenario (for MinIO storage path)
            screenshot_name: Screenshot name (for MinIO storage path)
            image_type: Image type: 'baseline', 'current', or 'mismatch'

        Returns:
            ImageConversionResult with:
            - presigned_url: MinIO presigned URL (if MinIO enabled)
            - data_uri: Base64 data URI (if use_data_uri=True)
            - minio_object_key: MinIO object key (if MinIO enabled)
            - success: True if conversion succeeded
            - error: Error message if failed
        """
        if not url:
            return ImageConversionResult(
                success=False,
                error="No URL provided"
            )

        # Build object key for viz-diff-analyze bucket if we have required params
        object_key = None
        metadata = None

        if all([test_id, scenario, screenshot_name, image_type]):
            # Format: visual-diff/{test_id}/{scenario}/{screenshot_name}_{image_type}.png
            object_key = MinIOStorageService.build_object_key(
                'visual-diff',
                test_id,
                scenario,
                f"{screenshot_name}_{image_type}",
                extension='png'
            )

            # Prepare metadata for MinIO object
            metadata = {
                'test_id': test_id,
                'scenario': scenario,
                'screenshot_name': screenshot_name,
                'image_type': image_type
            }

        # Convert and store using ImageConvertService
        # ImageConvertService will use MinIO if configured and object_key is provided
        result = await self.image_convert_service.convert_and_store_image(
            url=url,
            object_key=object_key,
            metadata=metadata
        )

        if result.success:
            if result.minio_object_key:
                logger.info(f"Successfully stored image in MinIO: {result.minio_object_key}")
            else:
                logger.info(f"Successfully converted image to data URI: {len(result.data_uri or '')} chars")
        else:
            logger.warning(f"Failed to convert image: {result.error}")

        return result

    async def _convert_and_store_image(
        self,
        image_model: ImageModel,
        url: Optional[str],
        test_id: str,
        scenario: str,
        screenshot_name: str,
        image_type: str
    ) -> Optional[ImageConversionResult]:
        """
        Helper function to convert a single image and return the result

        Args:
            image_model: ImageModel to update
            url: Image URL to convert
            test_id: Test case ID
            scenario: Test scenario
            screenshot_name: Screenshot name
            image_type: Type of image ('baseline', 'current', or 'mismatch')

        Returns:
            ImageConversionResult if URL exists, None otherwise
        """
        if not url:
            return None

        result = await self.convert_image_url(
            url=url,
            test_id=test_id,
            scenario=scenario,
            screenshot_name=screenshot_name,
            image_type=image_type
        )

        if result.success:
            # Store results in appropriate fields based on image type
            if image_type == 'baseline':
                image_model.baseline_image_element = result.presigned_url
                image_model.baseline_data_uri = result.data_uri
                image_model.baseline_minio_key = result.minio_object_key
            elif image_type == 'current':
                image_model.current_image_element = result.presigned_url
                image_model.current_data_uri = result.data_uri
                image_model.current_minio_key = result.minio_object_key
            elif image_type == 'mismatch':
                image_model.mismatch_image_element = result.presigned_url
                image_model.mismatch_data_uri = result.data_uri
                image_model.mismatch_minio_key = result.minio_object_key

        return result

    async def convert_image_model(
        self,
        image_model: ImageModel,
        test_id: str,
        scenario: str
    ) -> ImageModel:
        """
        Convert all image URLs in an ImageModel and store in MinIO S3

        Stores both presigned URLs (for display) and data URIs (for vision API):
        - Presigned URLs: Stored in *_image_element fields (for report rendering)
        - Data URIs: Stored in *_data_uri fields (for vision API analysis)
        - MinIO keys: Stored in *_minio_key fields (for future retrieval)

        Args:
            image_model: ImageModel with internal image URLs
            test_id: Test case ID (for MinIO storage)
            scenario: Test scenario (for MinIO storage)

        Returns:
            ImageModel with presigned URLs, data URIs, and MinIO object keys
        """
        logger.info(f"Converting images for: {image_model.screenshot_name}")

        # Convert all three images in parallel using asyncio.gather
        baseline_task = self._convert_and_store_image(
            image_model,
            image_model.baseline_image_url,
            test_id,
            scenario,
            image_model.screenshot_name,
            'baseline'
        )

        current_task = self._convert_and_store_image(
            image_model,
            image_model.current_image_url,
            test_id,
            scenario,
            image_model.screenshot_name,
            'current'
        )

        mismatch_task = self._convert_and_store_image(
            image_model,
            image_model.mismatch_image_url,
            test_id,
            scenario,
            image_model.screenshot_name,
            'mismatch'
        )

        # Execute all conversions in parallel
        await asyncio.gather(baseline_task, current_task, mismatch_task)

        logger.info(
            f"Converted image model '{image_model.screenshot_name}' - "
            f"baseline: {'✓' if image_model.baseline_image_element else '✗'}, "
            f"current: {'✓' if image_model.current_image_element else '✗'}, "
            f"mismatch: {'✓' if image_model.mismatch_image_element else '✗'}"
        )

        return image_model

    async def convert_test_case_images(
        self,
        test_case: TestCase
    ) -> TestCase:
        """
        Convert all image URLs in a test case

        Database cache checking is now handled by ImageConvertService,
        so this method simply coordinates the conversion of all images
        in the test case.

        Args:
            test_case: Test case with internal image URLs

        Returns:
            Test case with converted image URLs
        """
        logger.info(f"Converting images for test: {test_case.test_id} / {test_case.scenario}")

        # Process ImageModel objects using ImageConvertService with MinIO storage
        if test_case.images:
            # Convert all ImageModel objects in parallel, passing test_id and scenario
            tasks = [
                self.convert_image_model(img, test_case.test_id, test_case.scenario)
                for img in test_case.images
            ]
            test_case.images = await asyncio.gather(*tasks)

            logger.info(
                f"Converted {len(test_case.images)} image models for test case: {test_case.test_id}"
            )

        return test_case

    async def convert_batch_images(
        self,
        test_cases: List[TestCase],
        progress_callback: Optional[callable] = None
    ) -> List[TestCase]:
        """
        Convert images for multiple test cases in parallel

        Args:
            test_cases: List of test cases
            progress_callback: Optional callback function(current, total) for progress updates

        Returns:
            List of test cases with converted images
        """
        logger.info(f"Starting batch image conversion for {len(test_cases)} test cases")

        converted_cases = []
        total = len(test_cases)

        # Process test cases in parallel with controlled concurrency
        tasks = []
        for i, test_case in enumerate(test_cases):
            task = self.convert_test_case_images(test_case)
            tasks.append(task)

        # Wait for all conversions to complete
        for i, task in enumerate(asyncio.as_completed(tasks)):
            converted_case = await task
            converted_cases.append(converted_case)

            # Progress callback
            if progress_callback:
                progress_callback(i + 1, total)

            logger.info(f"Progress: {i + 1}/{total} test cases converted")

        logger.info(f"Batch conversion complete: {len(converted_cases)} test cases")
        return converted_cases

    async def convert_batch_group_images(
        self,
        test_groups: List['TestGroup'],
        progress_callback: Optional[callable] = None
    ) -> List['TestGroup']:
        """
        Convert images for multiple test groups in parallel

        Args:
            test_groups: List of test groups (each containing test cases)
            progress_callback: Optional callback function(current_group, total_groups, group_name)

        Returns:
            List of test groups with converted images
        """
        from qm_app.services.visual_diff.data_model import TestGroup

        logger.info(
            f"Starting batch group image conversion for {len(test_groups)} test groups, "
            f"total tests: {sum(len(g.test_cases) for g in test_groups)}"
        )

        converted_groups = []
        total_groups = len(test_groups)

        for group_idx, test_group in enumerate(test_groups):
            logger.info(
                f"Processing test group '{test_group.group_name}' "
                f"({group_idx + 1}/{total_groups}) with {len(test_group.test_cases)} tests"
            )

            # Convert all test cases in this group
            converted_test_cases = await self.convert_batch_images(
                test_cases=test_group.test_cases
            )

            # Create new test group with converted test cases
            converted_group = TestGroup(
                group_name=test_group.group_name,
                group_url=test_group.group_url,
                test_cases=converted_test_cases,
                report_type=test_group.report_type,
                timestamp=test_group.timestamp
            )

            converted_groups.append(converted_group)

            # Progress callback
            if progress_callback:
                progress_callback(group_idx + 1, total_groups, test_group.group_name)

            logger.info(
                f"Group '{test_group.group_name}' converted: "
                f"{len(converted_test_cases)} tests processed"
            )

        total_tests = sum(len(g.test_cases) for g in converted_groups)

        logger.info(
            f"Batch group conversion complete: {len(converted_groups)} groups, "
            f"{total_tests} total tests"
        )

        return converted_groups
