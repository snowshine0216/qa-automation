#!/usr/bin/env python3
"""
Debug Playground for Retry Service Consolidation Refactor

NO MOCKS - Real integration testing.

Usage:
    source .venv/bin/activate
    python debug_playground_retry_consolidation.py
"""

import asyncio
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from qm_app.utils.logger import app_logger as logger
from qm_app.utils.retry import with_retry, retry_async_call, api_retry, default_retry


def test_sync_retry():
    """Test sync retry with with_retry decorator."""
    logger.info("\n" + "="*80)
    logger.info("TEST 1: Testing sync retry with with_retry decorator")
    logger.info("="*80)
    
    attempt_count = 0
    
    @with_retry(max_attempts=3, min_wait=0.5, max_wait=2.0, jitter=0.1)
    def flaky_function():
        nonlocal attempt_count
        attempt_count += 1
        logger.info(f"Attempt #{attempt_count}: Executing flaky_function")
        
        if attempt_count < 2:
            raise ConnectionError("Simulated connection error")
        
        return "Success!"
    
    try:
        result = flaky_function()
        logger.info(f"✅ Test 1 PASSED: Function succeeded after {attempt_count} attempts with result: {result}")
    except Exception as e:
        logger.error(f"❌ Test 1 FAILED: {e}")


async def test_async_retry():
    """Test async retry with retry_async_call."""
    logger.info("\n" + "="*80)
    logger.info("TEST 2: Testing async retry with retry_async_call")
    logger.info("="*80)
    
    attempt_count = 0
    
    async def flaky_async_function():
        nonlocal attempt_count
        attempt_count += 1
        logger.info(f"Attempt #{attempt_count}: Executing flaky_async_function")
        
        if attempt_count < 2:
            raise TimeoutError("Simulated timeout error")
        
        await asyncio.sleep(0.1)
        return "Async Success!"
    
    try:
        result = await retry_async_call(
            flaky_async_function,
            max_attempts=3,
            min_wait=0.5,
            max_wait=2.0,
            jitter=0.1
        )
        logger.info(f"✅ Test 2 PASSED: Function succeeded after {attempt_count} attempts with result: {result}")
    except Exception as e:
        logger.error(f"❌ Test 2 FAILED: {e}")


async def test_github_service():
    """Test GitHub service integration."""
    logger.info("\n" + "="*80)
    logger.info("TEST 3: Testing GitHub Auto-Approve Service Integration")
    logger.info("="*80)
    
    try:
        from qm_app.services.github_service.github_auto_approve_service import GitHubAutoApproveService
        
        service = GitHubAutoApproveService()
        logger.info("✅ GitHub Auto-Approve Service initialized successfully")
        logger.info(f"   - Enabled: {service.enabled}")
        logger.info(f"   - Auto-approve users: {len(service.auto_approve_users)}")
        logger.info("✅ Test 3 PASSED")
        
    except Exception as e:
        logger.error(f"❌ Test 3 FAILED: {e}", exc_info=True)


async def main():
    """Run all debug tests."""
    logger.info("\n" + "#"*80)
    logger.info("# RETRY SERVICE CONSOLIDATION - DEBUG PLAYGROUND".center(80))
    logger.info("#"*80)
    
    test_sync_retry()
    await test_async_retry()
    await test_github_service()
    
    logger.info("\n" + "#"*80)
    logger.info("# ALL TESTS COMPLETED".center(80))
    logger.info("#"*80)


if __name__ == "__main__":
    asyncio.run(main())
