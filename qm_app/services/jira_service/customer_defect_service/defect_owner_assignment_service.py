"""
Defect Owner Assignment Service with Redis caching support.

This service uses LLM to intelligently assign defects to team owners based on
their feature responsibilities, with 1-hour cache TTL for assignments.

Cache Strategy:
- Assignment Cache TTL: 1 hour (3600 seconds)
- Cache key pattern: "customer_defect:assignment:{defect_key}:{content_hash}"
- Owner Context Cache TTL: 24 hours (86400 seconds)
- Cache key: "customer_defect:owners:context"
Usage:
    assignment_service = DefectOwnerAssignmentService()
    # Batch assign owners to list of JiraIssue objects
    updated_issues = await assignment_service.batch_assign_owners_async(
        jira_issues=[issue1, issue2, issue3],
        use_cache=True
    )
    # Clear cache for specific defect
    await assignment_service.clear_assignment_cache("BI-12345")
    # Invalidate owner context (after updating team config)
    await assignment_service.invalidate_owner_context_cache()
"""

from typing import Dict, Any, List, Optional
import hashlib
import json
import re
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set, safe_cache_delete
from qm_app.services.jira_service.models.jira_issue_model import (
    JiraIssue,
    JiraAssignmentStats,
    JiraAssignmentRecord,
    OwnerAssignment
)
from qm_app.services.team_owner import get_team_owner_service
from qm_app.utils.logger import app_logger as logger


class DefectOwnerAssignmentService:
    """
    Service for automatically assigning defects to team owners using LLM.
    Analyzes defect content (summary, description, components) and matches
    to team members based on their feature responsibilities.
    """

    def __init__(self, config=None):
        """
        Initialize the assignment service.

        Args:
            config: Optional CustomerDefectConfig instance for cache TTL settings
        """
        self.llm_service = LLMService()
        self.prompt_service = PromptTemplateService()
        self.team_owner_service = get_team_owner_service()
        self.logger = logger

        # Cache configuration
        if config:
            self.assignment_cache_ttl = getattr(config, 'assignment_cache_ttl', 3600)  # 1 hour
            self.owner_context_cache_ttl = getattr(config, 'owner_context_cache_ttl', 86400)  # 24 hours
            self.enable_cache = getattr(config, 'enable_cache', True)
            self.use_jinja2_prompts = getattr(config, 'use_jinja2_prompts', True)
        else:
            self.assignment_cache_ttl = 3600  # 1 hour
            self.owner_context_cache_ttl = 86400  # 24 hours
            self.enable_cache = True
            self.use_jinja2_prompts = True  # Default to Jinja2 templates

    def _generate_content_hash(self, jira_issue: JiraIssue) -> str:
        """
        Generate hash from defect content for cache key.

        Args:
            jira_issue: JiraIssue object

        Returns:
            MD5 hash of content
        """
        content = (
            f"{jira_issue.summary}|"
            f"{jira_issue.description or ''}|"
            f"{','.join(jira_issue.labels)}|"
            f"{','.join(jira_issue.components)}"
        )
        return hashlib.md5(content.encode()).hexdigest()

    def _extract_qa_name_from_labels(self, labels: List[str]) -> Optional[str]:
        """
        Extract QA name from Jira issue labels.
        Looks for patterns like 'qa-john-doe', 'QA:John', etc.

        Args:
            labels: List of label strings

        Returns:
            QA name if found, None otherwise
        """
        if not labels:
            return None

        # Common patterns: qa-name, QA:name, qa_name
        qa_patterns = [
            r'^qa[-_:](.+)$',  # qa-john-doe, qa:john, qa_john
            r'^QA[-_:](.+)$',  # QA-John-Doe, QA:John
        ]

        for label in labels:
            label_lower = label.lower()
            for pattern in qa_patterns:
                match = re.match(pattern, label_lower)
                if match:
                    # Convert to proper name format: john-doe -> John Doe
                    qa_name = match.group(1).replace('-', ' ').replace('_', ' ')
                    return qa_name.title()

        return None

    def _build_defect_context(self, jira_issue: JiraIssue, qa_name_from_label: Optional[str] = None) -> str:
        """
        Build formatted context about the defect for LLM prompt.

        Args:
            jira_issue: JiraIssue object
            qa_name_from_label: Optional QA name extracted from labels

        Returns:
            Formatted string with defect information
        """
        defect_context = f"Issue Key: {jira_issue.key}\n"
        defect_context += f"Summary: {jira_issue.summary}\n"
        if jira_issue.description:
            defect_context += f"Description: {jira_issue.description}\n"
        if jira_issue.project:
            defect_context += f"Project: {jira_issue.project}\n"
        if jira_issue.components:
            defect_context += f"Components: {', '.join(jira_issue.components)}\n"
        if jira_issue.labels:
            defect_context += f"Labels: {', '.join(jira_issue.labels)}\n"
        return defect_context

    def _render_prompt_with_jinja2(
        self,
        defect_context: str,
        qa_name_from_label: Optional[str] = None
    ) -> str:
        """
        Render the complete prompt using Jinja2 template with TeamOwnerService.

        This method uses the Jinja2PromptTemplateService to render the prompt
        with dynamic team owner context, including OOO handling.

        Args:
            defect_context: Formatted defect information string
            qa_name_from_label: Optional QA name from labels

        Returns:
            Rendered prompt string
        """
        from qm_app.services.prompt_templates.jinja2_template_service import Jinja2PromptTemplateService

        # Get team owners from YAML via TeamOwnerService
        available_owners = self.team_owner_service.get_available_owners()
        ooo_owners = self.team_owner_service.get_out_of_office_owners()
        manager = self.team_owner_service.get_manager()

        if not available_owners:
            self.logger.warning("No available team owners found in YAML config")

        # Prepare context for Jinja2 template
        context = {
            'team_owners': [owner.to_dict() for owner in available_owners],
            'ooo_owners': [owner.to_dict() for owner in ooo_owners] if ooo_owners else [],
            'manager': manager.to_dict() if manager else None,
            'defect_context': defect_context,
            'qa_name_from_label': qa_name_from_label
        }

        # Render using Jinja2PromptTemplateService
        rendered_prompt = Jinja2PromptTemplateService.load_jinja2_template(
            prompt_file='customer_defect_assignment_jinja2.yaml',
            template_name='defect-owner-assignment-jinja2',
            context=context
        )

        return rendered_prompt

    async def _render_prompt_legacy(
        self,
        defect_context: str,
        qa_name_from_label: Optional[str] = None
    ) -> str:
        """
        Legacy method: Render prompt using database-based owners and YAML template.

        This method is kept for backward compatibility and can be removed
        after full migration to Jinja2 templates.

        Args:
            defect_context: Formatted defect information string
            qa_name_from_label: Optional QA name from labels

        Returns:
            Rendered prompt string
        """
        from django.db import connection, OperationalError
        import time

        max_retries = 3
        retry_delay = 1
        owners = None

        for attempt in range(max_retries):
            try:
                from qm_app.models import TeamOwner
                owners = TeamOwner.objects.filter(is_active=True)

                if not owners.exists():
                    self.logger.warning("No active team owners found in database")
                    break

                break

            except OperationalError as db_error:
                self.logger.error(f"Database connection error (attempt {attempt + 1}/{max_retries}): {db_error}")
                connection.close()

                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                else:
                    self.logger.error(f"Failed to connect to database after {max_retries} attempts")
                    return ""

        if owners is None:
            self.logger.error("Could not load team owners from database")
            return ""

        # Build owner context
        owner_context = await self._get_owner_context_cached(owners)

        # Load prompt template
        prompt_template = self.prompt_service.load_prompt_template(
            prompt_file='customer_defect_assignment.yaml',
            template_name='defect-owner-assignment'
        )

        # Include QA name in defect context if present
        full_defect_context = defect_context
        if qa_name_from_label:
            full_defect_context += f"QA Name (from labels): {qa_name_from_label} [HIGH PRIORITY MATCH]\n"

        # Generate prompt
        prompt = prompt_template.format(
            defect_context=full_defect_context,
            owner_context=owner_context
        )

        return prompt

    async def assign_owner_async(
        self,
        jira_issue: JiraIssue,
        use_cache: bool = True,
        store_in_issue: bool = True
    ) -> Optional[OwnerAssignment]:
        """
        Use LLM to analyze defect content and assign to appropriate owner.

        Args:
            jira_issue: JiraIssue object containing defect information
            use_cache: Whether to use cached assignment (default: True)
            store_in_issue: Whether to store owner_assignment in the JiraIssue object (default: True)

        Returns:
            OwnerAssignment object with owner_name, confidence, and reason, or None if failed
        """
        from django.db import connection

        try:
            # Check cache first
            if self.enable_cache and use_cache:
                content_hash = self._generate_content_hash(jira_issue)
                cache_key = f"customer_defect:assignment:{jira_issue.key}:{content_hash}"

                cached_assignment = safe_cache_get(cache_key)
                if cached_assignment:
                    self.logger.info(f"Cache hit for assignment of {jira_issue.key}")
                    return OwnerAssignment.from_dict(cached_assignment)

            # Extract QA name from labels
            qa_name_from_label = self._extract_qa_name_from_labels(jira_issue.labels)

            # Prepare defect context
            defect_context = self._build_defect_context(jira_issue, qa_name_from_label)

            # Generate prompt using Jinja2 or legacy method
            if self.use_jinja2_prompts:
                prompt = self._render_prompt_with_jinja2(defect_context, qa_name_from_label)
            else:
                # Legacy: use database-based owners and YAML template
                prompt = await self._render_prompt_legacy(defect_context, qa_name_from_label)

            # Call LLM
            llm = self.llm_service.get_llm()
            response = await llm.ainvoke(prompt)

            # Parse LLM response (JSON format)
            assignment = self._parse_llm_response_json(response.content)

            # Cache the assignment result
            if self.enable_cache and use_cache and assignment:
                content_hash = self._generate_content_hash(jira_issue)
                cache_key = f"customer_defect:assignment:{jira_issue.key}:{content_hash}"
                if safe_cache_set(cache_key, assignment.to_dict(), timeout=self.assignment_cache_ttl):
                    self.logger.info(f"Cached assignment for {jira_issue.key} (TTL: {self.assignment_cache_ttl}s)")

            self.logger.info(
                f"Assigned defect {jira_issue.key} to {assignment.owner_name or 'Unknown'} "
                f"with confidence {assignment.confidence}"
            )

            # Store assignment in the JiraIssue object if requested
            if store_in_issue and assignment:
                jira_issue.owner_assignment = assignment
                # Also update proposed_owner for backward compatibility
                if assignment.owner_name:
                    jira_issue.proposed_owner = assignment.owner_name

            return assignment

        except Exception as e:
            self.logger.error(f"Error assigning owner for {jira_issue.key}: {e}", exc_info=True)
            # Close any stale connections
            try:
                connection.close()
            except Exception:
                pass
            return None

    async def _get_owner_context_cached(self, owners) -> str:
        """
        Get owner context with caching support.
        Cache key: "customer_defect:owners:context"
        TTL: 24 hours

        Args:
            owners: QuerySet of TeamOwner objects

        Returns:
            Formatted owner context string
        """
        if not self.enable_cache:
            return self._build_owner_context(owners)

        cache_key = "customer_defect:owners:context"

        # Try to get from cache
        cached_context = safe_cache_get(cache_key)
        if cached_context:
            self.logger.info("Cache hit for owner context")
            return cached_context

        # Build context if not cached
        context = self._build_owner_context(owners)

        # Cache the context
        if safe_cache_set(cache_key, context, timeout=self.owner_context_cache_ttl):
            self.logger.info(f"Cached owner context (TTL: {self.owner_context_cache_ttl}s)")

        return context

    def _build_owner_context(self, owners) -> str:
        """
        Build formatted context about team owners for LLM.

        Args:
            owners: QuerySet of TeamOwner objects

        Returns:
            Formatted string with owner information
        """
        context_lines = []
        for owner in owners:
            features_str = ", ".join(owner.features) if owner.features else "General"
            context_lines.append(
                f"- {owner.name} ({owner.email}): "
                f"Team/PO: {owner.team_po}, "
                f"Features: {features_str}"
            )
        return "\n".join(context_lines)

    def _parse_llm_response_json(self, response_text: str) -> OwnerAssignment:
        """
        Parse LLM response in JSON format to extract owner assignment.

        Expected JSON format:
        {
            "owner_name": "string",
            "confidence": float (0-1),
            "reason": "string"
        }

        Args:
            response_text: LLM response text (should be JSON)

        Returns:
            OwnerAssignment object with owner_name, confidence, and reason
        """
        try:
            # Try to extract JSON from response (handle markdown code blocks)
            json_match = re.search(r'```json\s*\n(.*?)\n```', response_text, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                # Try to find JSON object directly
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0)
                else:
                    json_str = response_text

            assignment_data = json.loads(json_str)
            return OwnerAssignment.from_dict(assignment_data)

        except (json.JSONDecodeError, ValueError) as e:
            self.logger.warning(f"Failed to parse JSON response: {e}. Falling back to text parsing.")
            # Fallback to text parsing
            return self._parse_llm_response_text(response_text)

    def _parse_llm_response_text(self, response_text: str) -> OwnerAssignment:
        """
        Fallback parser for non-JSON LLM responses.

        Expected format:
        Owner: <name>
        Confidence: <0-1>
        Reason: <explanation>

        Args:
            response_text: LLM response text

        Returns:
            OwnerAssignment object with owner_name, confidence, and reason
        """
        owner_match = re.search(r'Owner:\s*(.+?)(?:\n|$)', response_text)
        confidence_match = re.search(r'Confidence:\s*([0-9.]+)', response_text)
        reason_match = re.search(r'Reason:\s*(.+?)(?:\n\n|$)', response_text, re.DOTALL)

        return OwnerAssignment(
            owner_name=owner_match.group(1).strip() if owner_match else None,
            confidence=float(confidence_match.group(1)) if confidence_match else 0.5,
            reason=reason_match.group(1).strip() if reason_match else "Auto-assigned by LLM"
        )

    async def _process_batch(
        self,
        batch_issues: List[JiraIssue],
        use_cache: bool = True
    ) -> JiraAssignmentStats:
        """
        Process a single batch of Jira issues for owner assignment.

        Args:
            batch_issues: List of JiraIssue objects to process in this batch
            use_cache: Whether to use cached assignments

        Returns:
            JiraAssignmentStats: Statistics for this batch
        """
        from datetime import datetime
        import asyncio

        # Initialize stats for this batch
        stats = JiraAssignmentStats(total=len(batch_issues))

        async def process_single_issue(jira_issue: JiraIssue) -> Dict[str, Any]:
            """Process a single Jira issue assignment."""
            # Skip if already has proposed_owner
            if jira_issue.proposed_owner:
                self.logger.debug(f"Skipping {jira_issue.key} - already has proposed owner")
                return {'status': 'skipped', 'issue': jira_issue}

            try:
                assignment = await self.assign_owner_async(
                    jira_issue=jira_issue,
                    use_cache=use_cache
                )

                if assignment and assignment.owner_name:
                    # Update JiraIssue with proposed_owner
                    jira_issue.proposed_owner = assignment.owner_name
                    self.logger.info(
                        f"Assigned {jira_issue.key} to {assignment.owner_name} "
                        f"(confidence: {assignment.confidence:.2f})"
                    )
                    return {
                        'status': 'assigned',
                        'issue': jira_issue,
                        'assignment': assignment
                    }
                else:
                    self.logger.warning(f"Failed to assign owner for {jira_issue.key}")
                    return {'status': 'failed', 'issue': jira_issue, 'error': 'No owner assigned'}

            except Exception as e:
                self.logger.error(f"Error processing {jira_issue.key}: {e}", exc_info=True)
                return {'status': 'failed', 'issue': jira_issue, 'error': str(e)}

        # Process all issues in this batch concurrently
        results = await asyncio.gather(*[process_single_issue(issue) for issue in batch_issues])

        # Aggregate results using the data model
        for result in results:
            issue_key = result['issue'].key
            timestamp = datetime.now().isoformat()

            if result['status'] == 'assigned':
                assignment: OwnerAssignment = result['assignment']
                record = JiraAssignmentRecord(
                    issue_key=issue_key,
                    assigned_to=assignment.owner_name,
                    status='success',
                    timestamp=timestamp
                )
                stats.add_assignment(record)
            elif result['status'] == 'failed':
                record = JiraAssignmentRecord(
                    issue_key=issue_key,
                    status='failed',
                    error_message=result.get('error'),
                    timestamp=timestamp
                )
                stats.add_assignment(record)
            elif result['status'] == 'skipped':
                record = JiraAssignmentRecord(
                    issue_key=issue_key,
                    status='skipped',
                    timestamp=timestamp
                )
                stats.add_assignment(record)

        return stats

    async def batch_assign_owners_async(
        self,
        jira_issues: List[JiraIssue],
        use_cache: bool = True,
        batch_size: int = 50,
        save_to_db: bool = False,
        job_id: Optional[str] = None,
        category: Optional[str] = None
    ) -> List[JiraIssue]:
        """
        Assign owners to multiple defects in batch and return updated JiraIssue list.
        Processes issues in batches to avoid overwhelming the system.

        Args:
            jira_issues: List of JiraIssue objects to assign owners to
            use_cache: Whether to use cached assignments
            batch_size: Number of issues to process in each batch (default: 50)
            save_to_db: Whether to save results to database (default: False)
            job_id: Job ID for database tracking (required if save_to_db=True)
            category: Category name for database tracking (required if save_to_db=True)

        Returns:
            List[JiraIssue]: Updated JiraIssue objects with proposed_owner and owner_assignment fields set
        """
        total_issues = len(jira_issues)
        self.logger.info(f"Starting batch assignment for {total_issues} issues with batch size {batch_size}")

        # Initialize overall stats
        overall_stats = JiraAssignmentStats(total=total_issues)

        # Process issues batch by batch
        for batch_start in range(0, total_issues, batch_size):
            batch_end = min(batch_start + batch_size, total_issues)
            batch_issues = jira_issues[batch_start:batch_end]

            batch_num = (batch_start // batch_size) + 1
            total_batches = (total_issues + batch_size - 1) // batch_size

            self.logger.info(
                f"Processing batch {batch_num}/{total_batches} "
                f"(issues {batch_start + 1}-{batch_end} of {total_issues})"
            )

            # Process this batch
            batch_stats = await self._process_batch(batch_issues, use_cache)

            # Merge batch stats into overall stats
            overall_stats.merge(batch_stats)

            # Log batch summary
            self.logger.info(
                f"Batch {batch_num}/{total_batches} completed: "
                f"{batch_stats.get_summary()}"
            )

        # Log overall summary
        self.logger.info(f"All batches completed. {overall_stats.get_summary()}")

        # Log assignment details as JSON for monitoring
        self.logger.info(f"Assignment details: {json.dumps(overall_stats.to_dict(), indent=2)}")

        # Save to database if requested
        if save_to_db:
            if not job_id or not category:
                self.logger.error("save_to_db=True but job_id or category not provided")
            else:
                self.logger.info(f"Saving {len(jira_issues)} issues to database for job_id={job_id}, category={category}")
                try:
                    from qm_app.services.jira_service.customer_defect_service.customer_defect_db_service import CustomerDefectDBService
                    db_service = CustomerDefectDBService()
                    save_result = await db_service.save_defect_details_batch_async(
                        job_id=job_id,
                        category=category,
                        jira_issues=jira_issues
                    )
                    self.logger.info(f"Database save completed: {save_result}")
                except Exception as e:
                    self.logger.error(f"Failed to save to database: {str(e)}")

        # Close database connection to return it to the pool
        from django.db import connection
        try:
            connection.close()
            self.logger.debug("Closed database connection after batch assignment")
        except Exception as e:
            self.logger.warning(f"Error closing database connection: {e}")

        return jira_issues

    def clear_assignment_cache(self, defect_key: str = None):
        """
        Clear assignment cache for specific defect or all defects.

        Args:
            defect_key: Specific defect to clear cache for, or None for all

        Note: Pattern-based deletion is not fully supported by the safe cache utilities.
        This method logs a warning. For full pattern-based deletion, consider extending
        cache_utils with Redis-specific pattern matching capabilities.
        """
        if defect_key:
            pattern = f"customer_defect:assignment:{defect_key}:*"
            self.logger.warning(f"Pattern-based cache deletion not fully implemented for: {pattern}")
        else:
            self.logger.warning("Pattern-based cache deletion for all assignments not fully implemented")

    def invalidate_owner_context_cache(self):
        """
        Invalidate owner context cache (call when team owners are updated).
        """
        cache_key = "customer_defect:owners:context"
        if safe_cache_delete(cache_key):
            self.logger.info("Invalidated owner context cache")
        else:
            self.logger.warning("Failed to invalidate owner context cache")

    def get_assignment_results_json(self, jira_issues: List[JiraIssue]) -> str:
        """
        Get assignment results in JSON format.

        Args:
            jira_issues: List of JiraIssue objects with proposed_owner set

        Returns:
            JSON string with assignment results
        """
        results = []
        for issue in jira_issues:
            results.append({
                'issue_key': issue.key,
                'summary': issue.summary,
                'project': issue.project,
                'components': issue.components,
                'labels': issue.labels,
                'proposed_owner': issue.proposed_owner,
                'url': issue.url
            })

        return json.dumps(results, indent=2, ensure_ascii=False)

    async def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics for monitoring.

        Returns:
            Dictionary with cache statistics
        """
        return {
            'cache_enabled': self.enable_cache,
            'assignment_cache_ttl': self.assignment_cache_ttl,
            'owner_context_cache_ttl': self.owner_context_cache_ttl,
            'cache_keys': {
                'assignment_pattern': 'customer_defect:assignment:{defect_key}:{content_hash}',
                'owner_context': 'customer_defect:owners:context'
            }
        }

    def close(self):
        """Close Redis connection (no-op when using Django cache)."""
        # No need to close connection when using Django's cache framework
        # Connection management is handled by Django
        self.logger.debug("Using Django cache - no explicit connection close needed")
