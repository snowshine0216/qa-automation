from django.conf import settings
import json
import asyncio
import os
from typing import List
from pyral import Rally
import django
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()

from qm_app.models.rally_models import TestCaseInfo, DefectInfo, DefectSuitesInfo, StepsInfo
from qm_app.services.rally.db_utils import store_defect, store_test_case, store_defect_suite
from qm_app.utils.helper import extract_text_from_html, trampoline
from qm_app.utils.logger import LoggerManager

# Logs directory
# Base directory is the project root
# BASE_DIR = Path(__file__).resolve().parent.parent.parent
RALLY_ANALYSIS_DATA_DIR = settings.BASE_DIR / 'data' / 'rally_analysis'

# Create logs directory if it doesn't exist
if not RALLY_ANALYSIS_DATA_DIR.exists():
    RALLY_ANALYSIS_DATA_DIR.mkdir(exist_ok=True, parents=True)
    print(f"Created data directory at {RALLY_ANALYSIS_DATA_DIR}")

rally_logger = LoggerManager.get_logger("rally_service")


class RallyAPI:
    def __init__(self):
        self.rally = Rally(settings.RALLY_SERVER, apikey=settings.RALLY_API_KEY,
                           workspace=settings.RALLY_WORKSPACE, project=settings.RALLY_PROJECT)
        self.fields = [
            'ObjectID', 'Name', 'Description', 'Discussion', 'CreationDate',
            'Tags', 'Project', 'FormattedID', 'State', 'Severity', 'Priority',
            'Owner', 'DefectSuites', 'Resolution', 'c_Regression', 'SubmittedBy',
            'TestCases', 'c_CustomerEscalation', 'c_IssueCategory', 'c_ProductionRelease',
            'c_FindingSource', 'c_QATestPlan', 'c_SEDesign', 'c_QAOwner', 'c_SEOwner',
            'c_SalesforceCase', 'c_ServiceNowCase', 'c_IsDuplicate'
        ]

    def get_rally_item(self, rally_id: str):
        query = 'FormattedID = "{}"'.format(rally_id)
        if rally_id.startswith('US'):
            response = self.rally.get(
                'UserStory', fetch=True, query=query, projectScopeDown=True)
        elif rally_id.startswith('DE'):
            response = self.rally.get(
                'Defect', fetch=True, query=query, projectScopeDown=True)
        elif rally_id.startswith('TC'):
            response = self.rally.get(
                'TestCase', fetch=True, query=query, projectScopeDown=True)
        elif rally_id.startswith('F'):
            response = self.rally.get(
                'Feature', fetch=True, query=query, projectScopeDown=True)
        elif rally_id.startswith('TF'):
            response = self.rally.get(
                'TestFolder', fetch=True, query=query, projectScopeDown=True)
        elif rally_id.startswith('TS'):
            response = self.rally.get(
                'TestSet', fetch=True, query=query, projectScopeDown=True)
        else:
            raise ValueError('Invalid Rally ID')
        try:
            rally_item = response.next()
            return rally_item
        except StopIteration:
            rally_logger.warning(f"StopIteration encountered in get_rally_item for rally_id: {rally_id}")
            return None
        except Exception as e:
            rally_logger.error(f"Error in get_rally_item for rally_id: {rally_id}: {str(e)}")
            return None

    def get_feature_description(self, feature_id: str):
        if feature_id.startswith('F'):
            return self.get_rally_item(feature_id).Description
        if feature_id.startswith('US'):
            userstory = self.get_rally_item(feature_id)
            feature_id = userstory.Feature.FormattedID
            return self.get_rally_item(feature_id).Description
        else:
            raise ValueError('Invalid Rally ID')

    def get_active_test_cases_in_folder(self, folder_id: str) -> List[TestCaseInfo]:
        test_folder = self.get_rally_item(folder_id)

        test_cases = test_folder.TestCases
        rally_logger.info(
            f"Start to get test cases in folder {folder_id}, total test cases: {len(test_cases)}")
        result = []

        for test_case in test_cases:
            # filter inactive test cases
            if not test_case.c_TestCaseStatus == 'Active':
                continue
            test_case_info = TestCaseInfo(
                id=test_case.FormattedID,
                owner=test_case.Owner.DisplayName if test_case.Owner else 'Unassigned',
                method=test_case.Method,
                title=test_case.Name,
                link=f"https://{settings.RALLY_SERVER}/#/detail/testcase/{test_case.oid}",
            )
            result.append(test_case_info)
        rally_logger.info(
            f"Finish getting test cases in folder {folder_id}, total active test cases: {len(result)}")

        return result

    def get_test_case_by_id(self, case_id) -> TestCaseInfo:
        test_case = self.get_rally_item(case_id)
        test_case_info = TestCaseInfo(
            id=test_case.FormattedID,
            owner=test_case.Owner.DisplayName if test_case.Owner else 'Unassigned',
            method=test_case.Method,
            title=test_case.Name,
            link=f"https://{settings.RALLY_SERVER}/#/detail/testcase/{test_case.oid}",
        )
        return test_case_info

    async def get_defects_by_name_search(self, name: List[str]) -> List[DefectInfo]:
        # Construct query according to Rally API syntax requirements

        def construct_or_query(name: List[str]) -> str:
            """Construct a query for OR conditions
            Rally syntax requires OR like below:
            ((Name contains "foo") OR (Notes contains "bar")) OR (Description contains "baz"))
            """
            if not name:
                return ''
            elif len(name) == 1:
                return (f'(Name contains "{name[0]}")')
            else:
                # return (f'((Name contains "{name[0]}") OR {construct_or_query(name[1:])})')
                return lambda: (f'((Name contains "{name[0]}") OR {construct_or_query(name[1:])})')

        query = trampoline(construct_or_query, name)

        order = 'CreationDate DESC'
        rally_logger.info(
            f"Start to get defects by name search: {','.join(name)}")

        try:
            response = self.rally.get(
                'Defect',
                fetch=self.fields,
                query=query,
                projectScopeDown=True,
                order=order
            )
            # Check for errors in the response
            if hasattr(response, 'errors') and response.errors:
                error_msg = f"Rally API error: {response.errors}"
                rally_logger.error(error_msg)
                raise Exception(error_msg)
            rally_logger.info(
                f"End to get defects by name search: {','.join(name)}")

            defects = await asyncio.gather(
                *(self.process_defect(result) for result in response.content['QueryResult']['Results']))

            # Store defects in database
            # for defect in defects:
            #     await store_defect(defect)
            await asyncio.gather(
                *(store_defect(defect) for defect in defects)
            )

            # Save to json with dynamic filename
            output_file = RALLY_ANALYSIS_DATA_DIR / \
                f"defects_{'_'.join(name)}.json"
            with open(output_file, 'w') as f:
                try:
                    json.dump([defect.to_dict() for defect in defects], f, indent=4)
                except Exception as e:
                    rally_logger.error(f"Error dumping defects to json: {str(e)}")
                    raise

            return defects

        except Exception as e:
            rally_logger.error(f"Error retrieving defects by name {name}: {str(e)}")
            raise

    async def process_defect(self, result):
        rally_logger.info(f"Start to process defect: {result['FormattedID']}")
        description = extract_text_from_html(result['Description'])
        qa_testplan = extract_text_from_html(
            result['c_QATestPlan']) if result['c_QATestPlan'] else None
        se_design = extract_text_from_html(
            result['c_SEDesign']) if result['c_SEDesign'] else None

        discussion_content = await self.get_discussion_by_url(result['Discussion']['_ref']) if result['Discussion'][
            'Count'] > 0 else None
        defect_suites = await self.get_defect_suites_by_url(result['DefectSuites']['_ref']) if result['DefectSuites'][
            'Count'] > 0 else None
        test_cases = await self.get_test_cases_by_url(result['TestCases']['_ref']) if result['TestCases'][
            'Count'] > 0 else None
        rally_logger.info(f"End to process defect: {result['FormattedID']}")

        defect_info = DefectInfo(
            ref=result['_ref'],
            object_id=result['ObjectID'],
            rally_id=result['FormattedID'],
            name=result['Name'],
            description=description,
            owner=result['Owner']['_refObjectName'],
            project=result['Project']['_refObjectName'],
            regression=result['c_Regression'] if result['c_Regression'] else False,
            creation_date=result['CreationDate'],
            priority=result['Priority'],
            severity=result['Severity'],
            resolution=result['Resolution'],
            state=result['State'],
            submitted_by=result.get('SubmittedBy').get(
                '_refObjectName') if result.get('SubmittedBy') else None,
            issue_category=result['c_IssueCategory'],
            customer_escalation=result['c_CustomerEscalation'],
            production_release=result['c_ProductionRelease'],
            qa_testplan=qa_testplan,
            se_design=se_design,
            qa_owner=result['c_QAOwner']['_refObjectName'] if result['c_QAOwner'] else None,
            se_owner=result['c_SEOwner']['_refObjectName'] if result['c_SEOwner'] else None,
            salesforce_case=result['c_SalesforceCase'],
            servicenow_case=result['c_ServiceNowCase'],
            duplicate=result['c_IsDuplicate'],
            finding_source=result['c_FindingSource'],
            tags=','.join([tag['Name'] for tag in result['Tags']['_tagsNameArray']]
                          ) if result['Tags']['_tagsNameArray'] else None,
            discussion=discussion_content if result['Discussion']['Count'] > 0 else None,
        )

        # Store the related objects as attributes for later use
        defect_info._defect_suites = defect_suites
        defect_info._test_cases = test_cases

        return defect_info

    async def get_discussion_by_url(self, url: str) -> str:
        rally_logger.info(f"Start to get discussion by url: {url}")
        results = await self.get(url)
        discussions = [extract_text_from_html(
            result.get('Text')) for result in results]
        rally_logger.info(f"End to get discussion by url: {url}")
        return '\n'.join(discussions)

    async def get_defect_suites_by_url(self, url: str) -> list[DefectSuitesInfo]:
        rally_logger.info(f"Start to get defect suites by url: {url}")
        results = await self.get(url)
        defect_suites = []
        for result in results:
            defect_suite_info = DefectSuitesInfo(
                rally_id=result['FormattedID'],
                creation_date=result['CreationDate'],
                object_id=result['ObjectID'],
                name=result['Name'],
                ref=result['_ref'],
            )
            defect_suites.append(defect_suite_info)
            # Store defect suite in database
            await store_defect_suite(defect_suite_info)
        rally_logger.info(f"End to get defect suites by url: {url}")
        return defect_suites

    async def get_test_cases_by_url(self, url: str) -> List[TestCaseInfo]:
        rally_logger.info(f"Start to get test cases by url: {url}")
        results = await self.get(url)
        testcase_list = []
        for result in results:
            test_case_info = TestCaseInfo(
                rally_id=result['FormattedID'],
                creation_date=result['CreationDate'],
                object_id=result['ObjectID'],
                created_by=result['CreatedBy']['_refObjectName'],
                owner=result['Owner']['_refObjectName'],
                name=result['Name'],
                description=extract_text_from_html(result['Description']),
                project=result['Project']['_refObjectName'],
                method=result['Method'],
                type=result['Type'],
                status=result['c_TestCaseStatus'],
                automation_link=result['c_LinktoAutomationCode'],
                title=result['Name'],
                link=result['_ref'],
                test_folder_name=result['TestFolder']['_refObjectName'] if result['TestFolder'] else None,
                test_folder_ref=result['TestFolder']['_ref'] if result['TestFolder'] else None,
                work_product_name=result['WorkProduct']['_refObjectName'] if result['WorkProduct'] else None,
                work_product_ref=result['WorkProduct']['_ref'] if result['WorkProduct'] else None,
            )
            # Store steps as a temporary attribute
            if result['Steps']['Count'] > 0:
                test_case_info._steps = await self.get_test_steps_by_url(result['Steps']['_ref'])
            else:
                test_case_info._steps = None
            testcase_list.append(test_case_info)
            # Store test case in database
            await store_test_case(test_case_info)
        rally_logger.info(f"End to get test cases by url: {url}")
        return testcase_list

    async def get_test_steps_by_url(self, url: str) -> List[StepsInfo]:
        rally_logger.info(f"Start to get test steps by url: {url}")
        results = await self.get(url)
        steps = []
        for result in results:
            steps.append(StepsInfo(
                step_index=result['StepIndex'],
                input=extract_text_from_html(result['Input']),
                expected_result=extract_text_from_html(
                    result['ExpectedResult']),
            ))
        return steps

    async def get(self, url):
        try:
            response = self.rally.getCollection(url)
            return response.content['QueryResult']['Results']
        except Exception as e:
            raise e

    async def get_defects_by_id(self, defect_ids: List[str]) -> List[DefectInfo]:
        """Get defects by FormattedID."""
        # Construct query according to Rally API syntax requirements
        if not defect_ids:
            query = ''
        elif len(defect_ids) == 1:
            query = f'(FormattedID = "{defect_ids[0]}")'
        else:
            # Rally syntax requires OR without nested parentheses
            query_parts = [f'(FormattedID = "{defect_id}")' for defect_id in defect_ids]
            query = ' OR '.join(query_parts)

        order = 'CreationDate DESC'
        rally_logger.info(
            f"Start to get defects by ID: {','.join(defect_ids)}")

        try:
            response = self.rally.get(
                'Defect',
                fetch=self.fields,
                query=query,
                projectScopeDown=True,
                order=order
            )

            # Check for errors in the response
            if hasattr(response, 'errors') and response.errors:
                error_msg = f"Rally API error: {response.errors}"
                rally_logger.error(error_msg)
                raise Exception(error_msg)

            rally_logger.info(
                f"End to get defects by ID: {','.join(defect_ids)}")

            defects = await asyncio.gather(
                *(self.process_defect(result) for result in response.content['QueryResult']['Results']))

            # Store defects in database
            await asyncio.gather(
                *(store_defect(defect) for defect in defects)
            )

            # Save to json with dynamic filename
            output_file = RALLY_ANALYSIS_DATA_DIR / \
                f"defects_{'_'.join(defect_ids)}.json"
            with open(output_file, 'w') as f:
                json.dump([defect.to_dict() for defect in defects], f, indent=4)

            return defects

        except Exception as e:
            rally_logger.error(f"Error retrieving defects by ID {defect_ids}: {str(e)}")
            raise


if __name__ == '__main__':
    rh = RallyAPI()
    # print(rh.get_active_test_cases_in_folder('TF10132'))
    asyncio.run(rh.get_defects_by_name_search(['undo', 'redo']))
    # discussion = rh.get_discussion_content('https://rally1.rallydev.com/slm/webservice/v2.0/Defect/819662608767/Discussion')
    # print(discussion)
    # rh.get_defect_suites_content('https://rally1.rallydev.com/slm/webservice/v2.0/Defect/812418570513/DefectSuites')
    # rh.get_test_cases_by_url("https://rally1.rallydev.com/slm/webservice/v2.0/Defect/668037507375/TestCases")
    # asyncio.run(rh.get_test_steps_by_url("https://rally1.rallydev.com/slm/webservice/v2.0/TestCase/698719566377/Steps"))
