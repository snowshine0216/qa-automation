"""
JQL Validation Utilities

This module provides validation functions for user-provided JQL queries.
These are NOT agent tools - they are called by the orchestration layer
after intent classification.

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md - Section 3
"""

from asgiref.sync import sync_to_async

from qm_app.services.configuration_service import get_config_service
from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.tools.models import JqlValidationResult
from qm_app.utils.logger import app_logger as logger


def _get_validation_config() -> tuple[int, int]:
    """
    Load JQL validation configuration from YAML.

    Returns:
        Tuple of (max_results_threshold, max_query_length)
    """
    config_service = get_config_service()
    qa_defects_config = config_service.get_config().get("qa_defects", {})
    jira_config = qa_defects_config.get("jira", {})
    validation_config = jira_config.get("validation", {})

    max_results_threshold = validation_config.get("max_results_threshold", 100)
    max_query_length = validation_config.get("max_query_length", 2000)

    return max_results_threshold, max_query_length


def validate_jql_sync(jql_query: str) -> JqlValidationResult:
    """
    Validate a user-provided JQL query before execution (sync version).

    This function checks:
    1. JQL syntax validity
    2. Result count against threshold (rejects if too many results)

    NOTE: This is a Python function called by the orchestration layer,
    NOT an agent tool. The LLM does not call this - Python always validates
    user-provided JQL after intent classification.

    Args:
        jql_query: The JQL query to validate

    Returns:
        JqlValidationResult with validation status and result count.
    """
    # Load configuration
    max_results_threshold, max_query_length = _get_validation_config()

    # Check query length
    if len(jql_query) > max_query_length:
        logger.warning(f"JQL query too long: {len(jql_query)} chars. Max: {max_query_length}")
        return JqlValidationResult(
            jql_query=jql_query,
            valid=False,
            result_count=0,
            exceeded_threshold=False,
            threshold=max_results_threshold,
            success=False,
            error_message=f"JQL query too long: {len(jql_query)} chars. Max allowed: {max_query_length}"
        )

    try:
        # Use existing JiraSearchService.validate_jql method
        search_service = JiraSearchService()
        validation_result = search_service.validate_jql(jql_query)

        if not validation_result.get("valid", False):
            error_msg = validation_result.get("message", "Invalid JQL syntax")
            logger.warning(f"JQL validation failed: {error_msg}")
            return JqlValidationResult(
                jql_query=jql_query,
                valid=False,
                result_count=0,
                exceeded_threshold=False,
                threshold=max_results_threshold,
                success=True,  # Validation completed, JQL is just invalid
                error_message=error_msg
            )

        # JQL is valid - now check result count
        # The validation_result from JiraSearchService already contains the results
        jira_results = validation_result.get("results")
        result_count = jira_results.total if jira_results else 0

        exceeded_threshold = result_count > max_results_threshold

        if exceeded_threshold:
            logger.warning(
                f"JQL query returns {result_count} issues, "
                f"exceeds threshold of {max_results_threshold}"
            )

        return JqlValidationResult(
            jql_query=jql_query,
            valid=True,
            result_count=result_count,
            exceeded_threshold=exceeded_threshold,
            threshold=max_results_threshold,
            success=True,
            error_message=(
                f"Query returns {result_count} issues, exceeds threshold of {max_results_threshold}"
                if exceeded_threshold else None
            )
        )

    except Exception as e:
        logger.error(f"JQL validation failed with exception: {str(e)}")
        return JqlValidationResult(
            jql_query=jql_query,
            valid=False,
            result_count=0,
            exceeded_threshold=False,
            threshold=max_results_threshold,
            success=False,
            error_message=f"JQL validation failed: {str(e)}"
        )


async def validate_jql(jql_query: str) -> JqlValidationResult:
    """
    Validate a user-provided JQL query before execution (async version).

    This function checks:
    1. JQL syntax validity
    2. Result count against threshold (rejects if too many results)

    NOTE: This is a Python function called by the orchestration layer,
    NOT an agent tool. The LLM does not call this - Python always validates
    user-provided JQL after intent classification.

    Args:
        jql_query: The JQL query to validate

    Returns:
        JqlValidationResult with validation status and result count.
    """
    return await sync_to_async(validate_jql_sync)(jql_query)


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "validate_jql",
    "validate_jql_sync",
]
