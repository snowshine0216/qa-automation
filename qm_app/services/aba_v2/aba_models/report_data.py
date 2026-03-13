import json
from pathlib import Path
from typing import Any, Dict, List
from collections import defaultdict
from functools import reduce
import sys
import os
import django


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABATestAnalysis
from qm_app.utils.helper import get_attr


class ReportData:
    LEVEL_ID_REGRESSION = [8, 67]
    LEVEL_ID_ACCEPTANCE = [3, 66]
    FAILURE_TYPE_MAP = {
        1: 'new_failures',
        3: 'recurring_failures',
        4: 'recurring_similar_failures',
    }

    def __init__(self, results: List[ABATestAnalysis]):
        """ data structure is
         {
            level_id: {
                failure_type: {
                    test_name: {
                        {
                            "test_name": "..."
                        },
                        {
                            "test_name": "...",
                        }
                    }

                }
            }

        """
        self._groups = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(dict))))
        self.construct_report_data(results)

    def categorize_results_by_level_id(self, results: List[ABATestAnalysis]) -> None:
        """
        Categorize the results by level_id using functional programming
        """
        def get_level_id(result):
            level_id = int(get_attr(result, 'level_id', 0))
            if level_id == 0:
                raise ValueError(f"Level id is not found for build {self.build_number} and consolidate_status {self.consolidate_status}")
            if level_id in self.LEVEL_ID_REGRESSION:
                return min(self.LEVEL_ID_REGRESSION)
            elif level_id in self.LEVEL_ID_ACCEPTANCE:
                return min(self.LEVEL_ID_ACCEPTANCE)
            return level_id

        # Group results by level_id using reduce
        level_id_results = reduce(
            lambda acc, result: acc[get_level_id(result)].append(result) or acc,
            results,
            defaultdict(list)
        )
        return level_id_results

    def categorize_results_by_failure_type(self, level_id: int, results: List[ABATestAnalysis]) -> None:
        """
        Add a test result to the report data by level_id
        """
        # updated_results = self.merge_results_for_same_failure(results)
        updated_results = results
        # First categorize by test name
        test_name_results = self.categorize_results_by_test_name(updated_results)
        # Then categorize by main failure type
        failure_type_results = self.categorize_by_main_failure_type(test_name_results)

        # for failure_type, test_results in failure_type_results.items():
        #     for test_name, test_data in test_results.items():
        #         self._groups[level_id][failure_type][test_name] = {
        #             "extra_info": defaultdict(str),
        #             "failed_tests": test_data
        #         }
        return failure_type_results

    def categorize_results_by_failure_category(self, level_id: int, failure_type_results: Dict[int, Dict[str, List[ABATestAnalysis]]]) -> None:
        """
        Categorize the results by failure_category
        update self._groups to be correct type of data structure
        Transform from: level_id -> raw_datafailure_type -> test_name -> data
        To: level_id -> failure_type -> failure_category -> test_name -> data
        """
        updated_groups = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(dict))))

        for failure_type, test_results in failure_type_results.items():
            for test_name, test_data in test_results.items():
                # Extract the failed_tests list and extra_info from the current structure
                # existing_extra_info = test_data.get("extra_info", {})
                if test_name == 'T5018.GTA_AutoModel':
                    print(test_data)

                    # Group results by failure_category and test_name
                category_groups = defaultdict(lambda: defaultdict(lambda: {'failed_tests': []}))
                for result in test_data:
                    failure_category = get_attr(result, 'lu_category_id', 4) or 4
                    category_groups[failure_category][test_name]['failed_tests'].append(result)

                # Create the new structure with failure_category as an additional level
                for failure_category, category_results in category_groups.items():
                    updated_groups[level_id][failure_type][failure_category].update(category_results)

        self._groups = updated_groups

    def merge_results_for_same_failure(self, results: List[ABATestAnalysis]) -> List[ABATestAnalysis]:
        """
        Merge automation failure results (lu_category_id == 2) by test_name, keeping the latest by note_build_number
        """
        updated_results = []
        to_be_merged_results = defaultdict(list)

        for result in results:
            if get_attr(result, 'lu_category_id', 4) == 2:
                test_name = get_attr(result, 'test_name', '')
                to_be_merged_results[test_name].append(result)
            else:
                updated_results.append(result)

        for test_name, test_results in to_be_merged_results.items():
            # Sort by note_build_number to get the latest
            sorted_results = sorted(test_results, key=lambda x: get_attr(x, 'note_build_number', 0), reverse=True)
            if len(sorted_results) > 1:
                # For automation failures, we keep the latest result but merge scenario names
                merged_scenarios = set()
                merged_scenarios = reduce(
                    lambda acc, result: acc.update(
                        json.loads(scenario) if (scenario := get_attr(result, 'scenario', '[]')) and scenario != 'null'
                        else []
                    ) or acc,
                    sorted_results,
                    set()
                )

                # Create a copy of the latest result and add merged scenarios info
                latest_result = sorted_results[0]
                latest_result['scenario'] = merged_scenarios
                # Note: We can't modify the Django model instance directly, so we'll store this info separately
                # The merged scenarios info should be handled at the application level if needed
                updated_results.append(latest_result)
            else:
                updated_results.append(sorted_results[0])

        return updated_results

    def construct_report_data(self, results: List[ABATestAnalysis]) -> None:
        """
        Construct the report data
        """
        level_id_results = self.categorize_results_by_level_id(results)
        for level_id, level_results in level_id_results.items():
            failure_type_results = self.categorize_results_by_failure_type(level_id, level_results)
            self._groups[level_id] = failure_type_results
            # self.categorize_results_by_failure_category(level_id, failure_type_results)

    # def add_extra_info(self, level_id: int, main_failure_type: int, failure_category: int, test_name: str, extra_info: dict) -> None:
    #     """
    #     Add extra info to the report data by level_id, main_failure_type, and failure_category
    #     """
    #     self._groups[level_id][main_failure_type][failure_category][test_name]["extra_info"] = extra_info

    def categorize_results_by_test_name(self, results: List[ABATestAnalysis]) -> Dict[str, List[ABATestAnalysis]]:
        """
        Categorize the results by test_name using functional programming
        """
        # return reduce(
        #     lambda acc, result: acc[result.test_name].append(result) or acc,
        #     results,
        #     defaultdict(list)
        # )
        results_by_test_name = defaultdict(lambda: defaultdict(list))
        for result in results:
            test_name = get_attr(result, 'test_name', '')
            results_by_test_name[test_name]['failed_tests'].append(result)
        return results_by_test_name

    def _extract_failure_types(self, results: List[ABATestAnalysis]) -> List[int]:
        """Extract all non-empty failure types from results using filter."""
        return list(filter(
            lambda x: x != '',
            map(lambda result: get_attr(result, 'failure_type', ''), results)
        ))

    def _calculate_main_failure_type(self, failure_types: List[int]) -> int:
        """Calculate main failure type based on priority rules."""
        if not failure_types:
            return None

        if 1 in failure_types:
            return 1
        elif 3 in failure_types:
            return 3
        elif 2 in failure_types:
            return 2
        elif len(set(failure_types)) == 1:
            return failure_types[0]
        else:
            return failure_types[0]

    def categorize_by_main_failure_type(self, results: Dict[str, List[ABATestAnalysis]]) -> Dict[int, Dict[str, List[ABATestAnalysis]]]:
        """
        Calculate the main failure type by the results using functional programming
        """
        def process_test_results(test_name_results):
            test_name, test_results = test_name_results
            test_results = get_attr(test_results, 'failed_tests', [])
            failure_types = self._extract_failure_types(test_results)
            main_failure_type = self._calculate_main_failure_type(failure_types)
            return main_failure_type, test_name, test_results

        # Use map to process each test result and create the failure type results
        failure_type_results = defaultdict(lambda: defaultdict(list))
        for main_failure_type, test_name, test_results in map(process_test_results, results.items()):
            failure_type_results[main_failure_type][test_name] = test_results

        return failure_type_results

    def calculate_failure_nums_by_failure_type(self, level_id: int, failure_type: int) -> int:
        """
        Calculate the failure numbers by category using len
        """
        return len(self._groups[level_id][failure_type])
        # for _, test_results in self._groups[level_id][failure_type].items():
        #     cnt += len(test_results)
        # return cnt

    def calculate_failure_nums_by_category(self, level_id: int, failure_type: int, failure_category: int) -> None:
        """
        Calculate the failure numbers by failure_type using len
        """
        cnt = 0
        for _, test_results in self._groups[level_id][failure_type].items():
            for _, test_data in test_results.items():
                for result in test_data['failed_tests']:
                    if get_attr(result, 'lu_category_id', 4) == failure_category:
                        cnt += 1
        return cnt

    def calculate_failure_nums_by_level_id(self, level_id: int) -> None:
        """
        Calculate the failure numbers by level_id using len
        """
        return len(self._groups[level_id])

    def get_report_data(self) -> Dict[int, Dict[int, Dict[int, Dict[str, Dict[str, Any]]]]]:
        """
        Get the report data
        """
        return self._groups

    def get_report_data_by_level_id(self, level_id: int) -> Dict[int, Dict[int, Dict[str, Dict[str, Any]]]]:
        """
        Get the report data by level_id
        """
        return self._groups[level_id]

    def get_report_data_by_failure_type(self, level_id: int, failure_type: int) -> Dict[int, Dict[str, Dict[str, Any]]]:
        """
        Get the report data by failure_type
        """
        return self._groups[level_id][failure_type]

    def get_report_data_by_failure_category(self, level_id: int, failure_type: int, failure_category: int) -> Dict[str, Dict[str, Any]]:
        """
        Get the report data by failure_category
        """
        return self._groups[level_id][failure_type][failure_category]

    def get_report_data_by_test_name(self, level_id: int, failure_type: int, failure_category: int, test_name: str) -> Dict[str, Any]:
        """
        Get the report data by test_name
        """
        return self._groups[level_id][failure_type][failure_category][test_name]

    def get_report_data_by_extra_info(self, level_id: int, failure_type: int, failure_category: int, test_name: str, extra_info_key: str) -> Any:
        """
        Get the report data by extra_info_key
        """
        return self._groups[level_id][failure_type][failure_category][test_name]["extra_info"][extra_info_key]

    def get_report_data_by_failed_tests(self, level_id: int, failure_type: int, failure_category: int, test_name: str) -> List[ABATestAnalysis]:
        """
        Get the report data by failed_tests
        """
        return self._groups[level_id][failure_type][failure_category][test_name]["failed_tests"]
