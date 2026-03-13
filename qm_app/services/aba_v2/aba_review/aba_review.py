"""
Enhanced ABA Review Analysis System

This module provides comprehensive analysis of ABA (Automated Business Analysis) test results,
comparing predicted note IDs with actual note IDs and performing similarity analysis.

Key Features:
- Smart caching: Automatically reuses existing analysis data
- Parallel similarity processing for optimal performance
- Comprehensive logging and accuracy metrics
- Multiple usage modes (smart, existing-only, force-refresh)
- Database persistence with automatic upsert operations

Usage Examples:
    # Smart analysis (recommended)
    review = ABAReview("11.5.0800.0068")
    summary = await review.run_review_analysis()
    # Quick factory method
    review = await ABAReview.create_and_analyze("11.5.0800.0068")

    # Force refresh
    summary = await review.refresh_analysis()

    # Get existing only
    summary, details = await review.get_existing_analysis()
"""

import copy
import sys
import os
import asyncio
from typing import Callable, List, Tuple, Union
import django
from pathlib import Path
from asgiref.sync import sync_to_async


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.services.aba_v2.aba_review.db_utils import get_test_analysis_review_data_async
from qm_app.services.aba_v2.aba_review.models import TestAnalysisReviewData, TestAnalysisReviewSummary
from qm_app.models.aba_review_models import ABAReviewSummary, ABAReviewDetail
from qm_app.services.db_service.db_operation import bulk_update_or_create
from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.aba_review.db_utils import get_review_summary_data_by_build_number, get_review_detail_data_by_build_number


class ABAReview:
    """
    ABA Review Analysis System

    This class provides comprehensive analysis of ABA (Automated Business Analysis) test results
    by comparing predicted note IDs with actual note IDs, performing similarity analysis,
    and generating accuracy metrics.

    Features:
    - Smart caching: Reuses existing analysis if available
    - Parallel similarity checking for performance
    - Comprehensive logging and metrics
    - Database persistence of results

    Usage:
        review = ABAReview("11.5.0800.0068")
        summary = await review.run_review_analysis()  # Smart analysis

        # Or force refresh:
        summary = await review.refresh_analysis()

        # Or get existing only:
        summary, details = await review.get_existing_analysis()
    """

    def __init__(self, build_number: str):
        self.build_number = build_number
        self.review_data: List[TestAnalysisReviewData] = []
        self.review_summary: TestAnalysisReviewSummary = TestAnalysisReviewSummary(build_number=build_number)
        self.review_detail: List[TestAnalysisReviewData] = []
        logger.info(f"Initialized ABAReview for build: {build_number}")

    async def analysis_exists(self) -> bool:
        """
        Check if analysis already exists for this build number.

        Returns:
            bool: True if analysis exists in database, False otherwise
        """
        try:
            review_summary_data = await get_review_summary_data_by_build_number(self.build_number)
            exists = (len(review_summary_data) > 0 and review_summary_data[0].match_tp_cnt > 0 and review_summary_data[0].match_fp_cnt > 0 and review_summary_data[0].match_fn_cnt > 0 and review_summary_data[0].match_tn_cnt > 0)
            logger.debug(f"Analysis exists check for build {self.build_number}: {exists}")
            return exists
        except Exception as e:
            logger.error(f"Error checking if analysis exists for build {self.build_number}: {str(e)}")
            return False

    async def _get_review_data_from_source(self) -> List[TestAnalysisReviewData]:
        """
        Get review data from database by extracting the data from different tables for further analysis.

        Returns:
            List[TestAnalysisReviewData]: List of TestAnalysisReviewData objects
        """
        logger.info(f"Starting review data retrieval for build: {self.build_number}")
        self.review_data = await get_test_analysis_review_data_async(self.build_number)
        logger.info(f"Retrieved {len(self.review_data)} review data records")
        return self.review_data

    def _get_no_review_cnt(self) -> int:
        no_review_data = filter(lambda x: x.actual_note_id is None, self.review_data)
        count = len(list(no_review_data))
        logger.debug(f"Found {count} records with no review data (analysis_note_id is None)")
        return count

    def _get_statistics(self, compare_fn: Callable[[TestAnalysisReviewData], bool]) -> Tuple[int, int, int]:
        """
        Get the number of true positive records. (expected is prod defect and actual is prod defect)
        true positive: actual_category_id = 1 and expected_category_id = 1 and actual_note_id = expected_note_id
        """
        # reviewed_data = filter(lambda x: x.actual_note_id is not None, self.review_data)
        data = filter(compare_fn, self.review_data)
        data_copy = copy.deepcopy(data)
        match_data = filter(lambda x: x.failure_type == 2, data_copy)
        count = len(list(data))
        count_match = len(list(match_data))
        count_similar = count - count_match
        return count, count_match, count_similar

    def _get_tp_cnt(self) -> Tuple[int, int, int]:
        """
        Get the number of true positive records. (expected is prod defect and actual is prod defect)
        true positive: actual_category_id = 1 and expected_category_id = 1 and actual_note_id = expected_note_id
        """
        return self._get_statistics(lambda x: x.actual_category_id == 1 and x.expected_category_id == 1)

    def _get_tn_cnt(self) -> Tuple[int, int, int]:
        """
        Get the number of true negative records. (expected is automation or others and actual is automation or others)
        true negative: actual_category_id != 1 and expected_category_id != 1
        """
        return self._get_statistics(lambda x: x.actual_category_id is not None and x.actual_category_id != 1 and x.expected_category_id != 1)

    def _get_fp_cnt(self) -> Tuple[int, int, int]:
        """
        Get the number of false positive records.(expected is automation or others but actual is prod defect)
        false positive: actual_category_id = 1 and expected_category_id != 1
        """
        return self._get_statistics(lambda x: x.actual_category_id == 1 and x.expected_category_id != 1)

    def _get_fn_cnt(self) -> Tuple[int, int, int]:
        """
        Get the number of false negative records.(expected is prod defect but actual is automation or others)
        false negative: actual_category_id != 1 and expected_category_id = 1
        """
        return self._get_statistics(lambda x: x.actual_category_id is not None and x.actual_category_id != 1 and x.expected_category_id == 1)

    # def _get_note_id_not_match_data(self) -> List[TestAnalysisReviewData]:
    #     note_id_not_match_data = filter(lambda x: x.analysis_note_id is not None and x.analysis_note_id != x.concatenated_notes, self.review_data)
    #     result = list(note_id_not_match_data)
    #     logger.debug(f"Found {len(result)} records where note_id does not match")
    #     return result

    # def _get_note_id_match_data(self) -> List[TestAnalysisReviewData]:
    #     note_id_match_data = filter(lambda x: x.analysis_note_id is not None and x.analysis_note_id == x.concatenated_notes, self.review_data)
    #     result = list(note_id_match_data)
    #     logger.debug(f"Found {len(result)} records where note_id matches exactly")
    #     return result

    # async def _get_title_similar_data(self) -> Tuple[List[TestAnalysisReviewData], List[TestAnalysisReviewData]]:
    #     """Get title similarity data by running similarity checks in parallel."""
    #     title_similar_data = []
    #     note_not_match_data = []
    #     note_id_not_match_data = self._get_note_id_not_match_data()

    #     logger.info(f"Starting similarity analysis for {len(note_id_not_match_data)} note mismatched records")

    #     if not note_id_not_match_data:
    #         logger.info("No note ID mismatched data found, skipping similarity analysis")
    #         return title_similar_data, note_not_match_data

    #     # Create async wrapper for the synchronous similarity API
    #     similarity_api = SimilarityAPI()
    #     get_similarity_async = sync_to_async(similarity_api.get_similarity)

    #     # Create tasks for parallel execution
    #     async def check_similarity(data: TestAnalysisReviewData) -> Tuple[TestAnalysisReviewData, dict]:
    #         similarity_result = await get_similarity_async(
    #             baseline=data.lu_analysis_note_title,
    #             output=data.analysis_note_title,
    #             threshold=0.85
    #         )
    #         return data, similarity_result

    #     # Run all similarity checks in parallel
    #     logger.info(f"Running {len(note_id_not_match_data)} similarity checks in parallel")
    #     tasks = [check_similarity(data) for data in note_id_not_match_data]
    #     results = await asyncio.gather(*tasks)

    #     # Process results
    #     for data, similarity_data in results:
    #         if similarity_data['result'] == 'PASS':
    #             title_similar_data.append(data)
    #         else:
    #             note_not_match_data.append(data)

    #     logger.info(f"Similarity analysis completed: {len(title_similar_data)} similar, {len(note_not_match_data)} not similar")
    #     return title_similar_data, note_not_match_data

    # async def _get_correct_incorrect_data(self) -> Tuple[List[TestAnalysisReviewData], List[TestAnalysisReviewData]]:
    #     note_id_match_data = self._get_note_id_match_data()
    #     title_similar_data, note_not_match_data = await self._get_title_similar_data()
    #     return note_id_match_data + title_similar_data, note_not_match_data

    async def get_review_summary_data(self):
        """Get review summary data with proper null handling and async processing."""
        logger.info(f"Starting review summary analysis for {len(self.review_data)} total records")

        review_data = copy.deepcopy(self.review_data)

        self.review_summary.total_cnt = len(review_data)
        self.review_summary.no_review_cnt = self._get_no_review_cnt()

        logger.info(f"Analysis breakdown - Total: {self.review_summary.total_cnt}, No review: {self.review_summary.no_review_cnt}")

        tp_cnt, tp_match_cnt, tp_similar_cnt = self._get_tp_cnt()
        tn_cnt, tn_match_cnt, tn_similar_cnt = self._get_tn_cnt()
        fp_cnt, fp_match_cnt, fp_similar_cnt = self._get_fp_cnt()
        fn_cnt, fn_match_cnt, fn_similar_cnt = self._get_fn_cnt()

        logger.info(f"Correctness analysis - Correct: {tp_match_cnt}, Incorrect: {fp_match_cnt}, Similar: {tp_similar_cnt}, Incorrect: {fp_similar_cnt}")

        self.review_summary.tp_cnt = tp_cnt
        self.review_summary.tn_cnt = tn_cnt
        self.review_summary.fp_cnt = fp_cnt
        self.review_summary.fn_cnt = fn_cnt
        self.review_summary.match_tp_cnt = tp_match_cnt
        self.review_summary.match_fp_cnt = fp_match_cnt
        self.review_summary.match_fn_cnt = fn_match_cnt
        self.review_summary.match_tn_cnt = tn_match_cnt
        self.review_summary.similar_tp_cnt = tp_similar_cnt
        self.review_summary.similar_fp_cnt = fp_similar_cnt
        self.review_summary.similar_fn_cnt = fn_similar_cnt
        self.review_summary.similar_tn_cnt = tn_similar_cnt

        logger.info(f"Summary statistics - Match correct: {self.review_summary.match_tp_cnt}, "
                    f"Match incorrect: {self.review_summary.match_fp_cnt}, "
                    f"Similar correct: {self.review_summary.similar_tp_cnt}, "
                    f"Similar incorrect: {self.review_summary.similar_fp_cnt}")

        # needs to update here
        # we only save incorrect review details into db
        review_data_to_save = list(filter(
            lambda x: x.actual_category_id is not None and (
                (x.actual_category_id == 1 and x.expected_category_id != 1) or
                (x.actual_category_id != 1 and x.expected_category_id == 1)
            ),
            review_data
        ))

        # Save to database
        logger.info("Saving review summary and detail data to database")
        await self._save_review_summary()
        await self._save_review_detail(review_data_to_save)
        logger.info("Review analysis completed and saved to database")

        return self.review_summary

    async def _save_review_summary(self) -> Tuple[int, int]:
        """
        Save review summary to database using bulk_update_or_create.

        Returns:
            tuple[int, int]: (created_count, updated_count)
        """
        if not self.review_summary:
            logger.warning("No review summary data to save")
            return 0, 0

        logger.info(f"Saving review summary for build: {self.review_summary.build_number}")

        # Prepare data for bulk_update_or_create
        key_dict = {
            'build_number': self.review_summary.build_number
        }

        update_dict = {
            'total_cnt': self.review_summary.total_cnt,
            'no_review_cnt': self.review_summary.no_review_cnt,
            'tp_cnt': self.review_summary.tp_cnt,
            'tn_cnt': self.review_summary.tn_cnt,
            'fp_cnt': self.review_summary.fp_cnt,
            'fn_cnt': self.review_summary.fn_cnt,
            'match_tp_cnt': self.review_summary.match_tp_cnt,
            'match_fp_cnt': self.review_summary.match_fp_cnt,
            'match_fn_cnt': self.review_summary.match_fn_cnt,
            'match_tn_cnt': self.review_summary.match_tn_cnt,
            'similar_tp_cnt': self.review_summary.similar_tp_cnt,
            'similar_fp_cnt': self.review_summary.similar_fp_cnt,
            'similar_fn_cnt': self.review_summary.similar_fn_cnt,
            'similar_tn_cnt': self.review_summary.similar_tn_cnt,
        }

        objects_data = [(key_dict, update_dict)]

        try:
            # Use sync_to_async wrapper for the synchronous bulk_update_or_create
            created_count, updated_count = await sync_to_async(bulk_update_or_create)(
                ABAReviewSummary,
                objects_data,
                id_field='build_number'
            )

            logger.info(f"Review summary saved successfully - Created: {created_count}, Updated: {updated_count}")
            return created_count, updated_count

        except Exception as e:
            logger.error(f"Error saving review summary: {str(e)}")
            raise

    async def _save_review_detail(self, review_data_to_save: List[TestAnalysisReviewData]) -> Tuple[int, int]:
        """
        Save review detail data to database using bulk_update_or_create.

        Returns:
            tuple[int, int]: (created_count, updated_count)
        """
        if not review_data_to_save:
            logger.info("No review detail data to save (all predictions were correct)")
            return 0, 0

        logger.info(f"Saving {len(review_data_to_save)} review detail records")

        # Prepare data for bulk_update_or_create
        objects_data = []
        for detail_item in review_data_to_save:
            key_dict = {
                'build_number': detail_item.build_number or self.build_number,
                'test_result_id': detail_item.test_result_id,
                # Use analysis_note_id as a secondary key for uniqueness
                'actual_note_id': detail_item.actual_note_id,
            }

            update_dict = {
                'level_id': detail_item.level_id,
                'test_id': detail_item.test_id,
                'test_name': detail_item.test_name,
                'note_source': detail_item.note_source,
                'expected_note_id': detail_item.expected_note_id,
                'actual_category_id': detail_item.actual_category_id,
                'expected_category_id': detail_item.expected_category_id,
                'failure_type': detail_item.failure_type
            }

            objects_data.append((key_dict, update_dict))

        try:
            # Use sync_to_async wrapper for the synchronous bulk_update_or_create
            created_count, updated_count = await sync_to_async(bulk_update_or_create)(
                ABAReviewDetail,
                objects_data,
                id_field=['build_number', 'test_result_id', 'actual_note_id']
            )

            logger.info(f"Review detail saved successfully - Created: {created_count}, Updated: {updated_count}")
            return created_count, updated_count

        except Exception as e:
            logger.error(f"Error saving review detail: {str(e)}")
            raise

    def calculate_accuracy(self) -> Tuple[float, float, float, float]:
        """
        Calculate the accuracy, precision, recall of the review analysis.
        """
        total_reviewed = self.review_summary.total_cnt - self.review_summary.no_review_cnt
        if total_reviewed > 0:
            accuracy = ((self.review_summary.tn_cnt + self.review_summary.tp_cnt) / total_reviewed) * 100
            precision = (self.review_summary.tp_cnt / (self.review_summary.tp_cnt + self.review_summary.fp_cnt)) * 100 if (self.review_summary.tp_cnt + self.review_summary.fp_cnt) > 0 else 0
            recall = (self.review_summary.tp_cnt / (self.review_summary.tp_cnt + self.review_summary.fn_cnt)) * 100 if (self.review_summary.tp_cnt + self.review_summary.fn_cnt) > 0 else 0
            f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            return accuracy, precision, recall, f1_score
        else:
            return 0.0, 0.0, 0.0, 0.0

    async def run_review_analysis(self) -> Tuple[TestAnalysisReviewSummary, List[TestAnalysisReviewData]]:
        """
        Run the complete review analysis workflow:
        1. Get review data from database
        2. Generate review summary
        3. Save both summary and detail to database

        Returns:
            TestAnalysisReviewSummary: The completed review summary
        """
        logger.info(f"Starting ABA review analysis for build: {self.build_number}")

        try:
            # Step 1: Check if analysis already exists
            logger.info("Checking for existing review analysis data")
            review_summary_data = await get_review_summary_data_by_build_number(self.build_number)
            review_detail_data = await get_review_detail_data_by_build_number(self.build_number)

            if self.analysis_exists() and len(review_detail_data) > 0:
                logger.info(f"Found existing review summary data for build {self.build_number}")
                summary = review_summary_data[0]
                self.review_summary = summary

                if review_detail_data:
                    logger.info(f"Found existing review detail data: {len(review_detail_data)} records")
                    self.review_detail = review_detail_data
                else:
                    logger.info("No existing review detail data found")
                    self.review_detail = []

                logger.info("Using existing analysis data, skipping re-analysis")
            else:
                logger.info("No existing review analysis found, performing fresh analysis")

                # Step 2: Get review data from source
                await self._get_review_data_from_source()

                # Step 3: Generate summary and save to database
                summary = await self.get_review_summary_data()

                logger.info("Fresh analysis completed and saved")

                # step 4: retrieve the detail data from the database
                self.review_detail = await get_review_detail_data_by_build_number(self.build_number)

            # Calculate accuracy metrics
            total_reviewed = summary.total_cnt - summary.no_review_cnt
            if total_reviewed > 0:
                accuracy, precision, recall, f1_score = self.calculate_accuracy()
                logger.info(f"Review analysis completed successfully - Accuracy: {accuracy:.2f}% "
                            f"Precision: {precision:.2f}% "
                            f"Recall: {recall:.2f}% "
                            f"F1 Score: {f1_score:.2f}")
            else:
                logger.info("Review analysis completed - No reviewed data available")

            return summary, self.review_detail
        except Exception as e:
            logger.error(f"Error during review analysis for build {self.build_number}: {str(e)}")
            raise

    async def refresh_analysis(self) -> TestAnalysisReviewSummary:
        """
        Force refresh of the analysis by performing fresh analysis regardless of existing data.

        Returns:
            TestAnalysisReviewSummary: The refreshed review summary
        """
        logger.info(f"Force refreshing ABA review analysis for build: {self.build_number}")

        try:
            # Step 1: Get fresh review data from source
            await self._get_review_data_from_source()

            # Step 2: Generate summary and save to database
            summary = await self.get_review_summary_data()

            logger.info("Force refresh analysis completed and saved")

            # Calculate accuracy metrics
            total_reviewed = summary.total_cnt - summary.no_review_cnt
            if total_reviewed > 0:
                accuracy, precision, recall, f1_score = self.calculate_accuracy()
                logger.info(f"Refresh analysis completed successfully - Accuracy: {accuracy:.2f}% "
                            f"Precision: {precision:.2f}% "
                            f"Recall: {recall:.2f}% "
                            f"F1 Score: {f1_score:.2f}")
            else:
                logger.info("Refresh analysis completed - No reviewed data available")

            return summary

        except Exception as e:
            logger.error(f"Error during refresh analysis for build {self.build_number}: {str(e)}")
            raise

    async def get_existing_analysis(self) -> Tuple[Union[TestAnalysisReviewSummary, None], List[TestAnalysisReviewData]]:
        """
        Get existing analysis data from database without performing new analysis.

        Returns:
            tuple: (summary, detail_data) - summary can be None if not found
        """
        logger.info(f"Retrieving existing analysis for build: {self.build_number}")

        try:
            review_summary_data = await get_review_summary_data_by_build_number(self.build_number)
            review_detail_data = await get_review_detail_data_by_build_number(self.build_number)

            summary = review_summary_data[0] if review_summary_data else None

            if summary:
                logger.info(f"Found existing summary with {len(review_detail_data)} detail records")
                self.review_summary = summary
                self.review_detail = review_detail_data
            else:
                logger.info("No existing analysis found")

            return summary, review_detail_data

        except Exception as e:
            logger.error(f"Error retrieving existing analysis for build {self.build_number}: {str(e)}")
            raise

    def get_current_state(self) -> dict:
        """
        Get current state of the analysis including data counts and summary.

        Returns:
            dict: Current state information
        """
        total_reviewed = self.review_summary.total_cnt - self.review_summary.no_review_cnt
        accuracy, precision, recall, f1_score = self.calculate_accuracy()

        state = {
            "build_number": self.build_number,
            "data_loaded": len(self.review_data) > 0,
            "analysis_completed": self.review_summary.total_cnt > 0,
            "summary": {
                "total_tests": self.review_summary.total_cnt,
                "no_review": self.review_summary.no_review_cnt,
                "total_reviewed": total_reviewed,
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score
            },
            "detail_records": len(self.review_detail)
        }

        logger.debug(f"Current state for build {self.build_number}: {state}")
        return state

    @classmethod
    async def create_and_analyze(cls, build_number: str, force_refresh: bool = False) -> 'ABAReview':
        """
        Factory method to create ABAReview instance and immediately run analysis.

        Args:
            build_number: The build number to analyze
            force_refresh: If True, forces fresh analysis even if existing data found

        Returns:
            ABAReview: Configured instance with analysis completed
        """
        review = cls(build_number)

        if force_refresh:
            logger.info(f"Creating ABAReview with force refresh for build: {build_number}")
            await review.refresh_analysis()
        else:
            logger.info(f"Creating ABAReview with smart analysis for build: {build_number}")
            await review.run_review_analysis()

        return review


# Example usage
async def main():
    """Example usage of ABAReview class demonstrating different modes"""
    build_number = "11.5.0800.0068"

    try:
        logger.info("Starting ABA review example")
        review = ABAReview(build_number)

        # # Mode 1: Smart analysis (uses existing if available, else creates new)
        # logger.info("=== Mode 1: Smart Analysis (Recommended) ===")
        # summary, _ = await review.run_review_analysis()
        # await _log_summary_results("Smart Analysis", summary)

        # # Mode 2: Get existing analysis only (no computation)
        # logger.info("=== Mode 2: Get Existing Analysis Only ===")
        # existing_summary, existing_details = await review.get_existing_analysis()
        # if existing_summary:
        #     await _log_summary_results("Existing Analysis", existing_summary)
        #     logger.info(f"Found {len(existing_details)} detail records")
        # else:
        #     logger.info("No existing analysis found")

        # # Mode 2.5: Check current state
        # logger.info("=== Current State Inspection ===")
        # current_state = review.get_current_state()
        # logger.info(f"Analysis state: {current_state}")
        # print(f"\nCurrent State: {current_state['summary']}")

        # # Mode 3: Factory method for quick setup
        # logger.info("=== Mode 3: Factory Method (Quick Setup) ===")
        # # This creates a new instance and runs analysis in one step
        # quick_review = await ABAReview.create_and_analyze(build_number, force_refresh=False)
        # await _log_summary_results("Factory Method", quick_review.review_summary)

        # Mode 4: Force refresh (always recomputes)
        # Uncomment to test force refresh
        logger.info("=== Mode 4: Force Refresh Analysis ===")
        refreshed_summary = await review.refresh_analysis()

    except Exception as e:
        logger.error(f"Error in main: {str(e)}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
