from datetime import datetime

import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.models.rally_models import TestCaseInfo, DefectInfo, DefectSuitesInfo, DefectTestCaseLink, DefectSuiteLink, StepsInfo
from qm_app.utils.logger import LoggerManager
rally_logger = LoggerManager.get_logger("rally_service")


async def store_test_case(test_case_info: TestCaseInfo) -> None:
    """Store test case information in the database."""
    try:
        test_case, created = await TestCaseInfo.objects.aupdate_or_create(
            rally_id=test_case_info.rally_id,
            defaults={
                'name': test_case_info.name,
                'description': test_case_info.description,
                'owner': test_case_info.owner,
                'method': test_case_info.method,
                'status': test_case_info.status,
                'automation_link': test_case_info.automation_link,
                'creation_date': datetime.fromisoformat(test_case_info.creation_date) if test_case_info.creation_date else None,
                'updated_at': datetime.now(),
            }
        )

        # Handle steps relationship
        if hasattr(test_case_info, '_steps') and test_case_info._steps:
            # Clear existing steps
            await StepsInfo.objects.filter(test_case=test_case).adelete()
            # Create new steps
            for step in test_case_info._steps:
                await StepsInfo.objects.acreate(
                    test_case=test_case,
                    step_index=step.step_index,
                    input=step.input,
                    expected_result=step.expected_result
                )

        if created:
            rally_logger.info(f"Created new test case: {test_case_info.rally_id}")
        else:
            rally_logger.info(f"Updated existing test case: {test_case_info.rally_id}")
    except Exception as e:
        rally_logger.error(f"Error storing test case {test_case_info.rally_id}: {str(e)}")


async def store_defect(defect_info: DefectInfo) -> None:
    """Store defect information in the database."""
    try:
        # Validate and clean JSON fields
        def clean_json_field(value):
            if not value:
                return None
            try:
                if isinstance(value, str):
                    # Try to parse string as JSON
                    import json
                    return json.loads(value)
                elif isinstance(value, dict):
                    return value
                else:
                    return None
            except (json.JSONDecodeError, TypeError):
                rally_logger.warning(f"Invalid JSON data: {value}")
                return None

        # First create or update the defect
        defect, created = await DefectInfo.objects.aupdate_or_create(
            rally_id=defect_info.rally_id,
            defaults={
                'name': defect_info.name,
                'description': defect_info.description,
                'owner': defect_info.owner,
                'project': defect_info.project,
                'regression': defect_info.regression,
                'creation_date': datetime.fromisoformat(defect_info.creation_date) if defect_info.creation_date else None,
                'priority': defect_info.priority,
                'severity': defect_info.severity,
                'resolution': defect_info.resolution,
                'state': defect_info.state,
                'submitted_by': defect_info.submitted_by,
                'issue_category': defect_info.issue_category,
                'customer_escalation': defect_info.customer_escalation,
                'production_release': defect_info.production_release,
                'qa_testplan': defect_info.qa_testplan,
                'se_design': defect_info.se_design,
                'qa_owner': defect_info.qa_owner,
                'se_owner': defect_info.se_owner,
                'salesforce_case': clean_json_field(defect_info.salesforce_case),
                'servicenow_case': clean_json_field(defect_info.servicenow_case),
                'duplicate': defect_info.duplicate,
                'finding_source': defect_info.finding_source,
                'tags': defect_info.tags,
                'discussion': defect_info.discussion,
            }
        )

        # Handle test cases relationship
        if hasattr(defect_info, '_test_cases') and defect_info._test_cases:
            # Clear existing test case links
            await DefectTestCaseLink.objects.filter(defect=defect).adelete()
            # Create new test case links
            for test_case in defect_info._test_cases:
                try:
                    test_case_obj = await TestCaseInfo.objects.aget(rally_id=test_case.rally_id)
                    await DefectTestCaseLink.objects.acreate(defect=defect, test_case=test_case_obj)
                except TestCaseInfo.DoesNotExist:
                    rally_logger.warning(f"Test case {test_case.rally_id} not found in database, skipping link creation")

        # Handle defect suites relationship
        if hasattr(defect_info, '_defect_suites') and defect_info._defect_suites:
            # Clear existing defect suite links
            await DefectSuiteLink.objects.filter(defect=defect).adelete()
            # Create new defect suite links
            for defect_suite in defect_info._defect_suites:
                try:
                    defect_suite_obj = await DefectSuitesInfo.objects.aget(rally_id=defect_suite.rally_id)
                    await DefectSuiteLink.objects.acreate(defect=defect, defect_suite=defect_suite_obj)
                except DefectSuitesInfo.DoesNotExist:
                    rally_logger.warning(f"Defect suite {defect_suite.rally_id} not found in database, skipping link creation")

        if created:
            rally_logger.info(f"Created new defect: {defect_info.rally_id}")
        else:
            rally_logger.info(f"Updated existing defect: {defect_info.rally_id}")
    except Exception as e:
        rally_logger.error(f"Error storing defect {defect_info.rally_id}: {str(e)}")


async def store_defect_suite(defect_suite_info: DefectSuitesInfo) -> None:
    """Store defect suite information in the database."""
    try:
        defect_suite, created = await DefectSuitesInfo.objects.aupdate_or_create(
            rally_id=defect_suite_info.rally_id,
            defaults={
                'name': defect_suite_info.name,
                'creation_date': datetime.fromisoformat(defect_suite_info.creation_date) if defect_suite_info.creation_date else None,
                'updated_at': datetime.now(),
            }
        )
        if created:
            rally_logger.info(f"Created new defect suite: {defect_suite_info.rally_id}")
        else:
            rally_logger.info(f"Updated existing defect suite: {defect_suite_info.rally_id}")
    except Exception as e:
        rally_logger.error(
            f"Error storing defect suite {defect_suite_info.rally_id}: {str(e)}")
