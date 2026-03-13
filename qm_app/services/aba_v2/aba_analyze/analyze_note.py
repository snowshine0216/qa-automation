import json
import os
from pathlib import Path
import sys
import time
import traceback
from typing import Any, Dict, List, Tuple
from asgiref.sync import sync_to_async
import django
import hashlib
import asyncio


sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.models.aba_models import ABALUAnalysis
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.utils.logger import app_logger as aba_logger
from qm_app.services.llm.llm_service import LLMService
from langchain_core.output_parsers import JsonOutputParser
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.db_service.db_operation import save_note_analysis_results


class AnalyzeNote():
    """
    Categorize the result of a build
    we need to:
    1. get the test results of the build from testanalysis table
    2. analyze the failure type of each test result and store to db
    2. send  test result by batch(10 each) to LLM to get the category
    4. count the number of test results in each category
    5. return the result


    Args:
        build_number: the build number to categorize
    Returns:
        None
    """

    def __init__(self, use_existing_analysis=False, cache_key_prefix='aba_categorize_note_v1'):
        self.use_existing_analysis = use_existing_analysis
        self.cache_key_prefix = cache_key_prefix
        self.batch_size = 10
        self.cache_ttl = 7200

    @sync_to_async
    def _get_notes_to_analyze(self) -> List[Tuple[str, str]]:
        """
        Get notes to analyze from lu_analysis table
        """
        if self.use_existing_analysis:
            return list(ABALUAnalysis.objects.filter(
                note_title__isnull=False,
                category_id__isnull=True
            ).values_list('note_id', 'note_title'))
        else:
            return list(ABALUAnalysis.objects.filter(
                note_title__isnull=False
            ).values_list('note_id', 'note_title'))

    async def _categorize_notes(self, notes: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
        """
        Categorize the test results into Product Defect, Automation Defect, and Others (1, 2, 3)
        Process failures by batch(10 each) and in parallel

        Returns:
            [{
                "note_id": "string",
                "note_title": "string",
                "category_id": "int",
                "reason": "string"
            }]
        """
        try:
            aba_logger.info(f"Starting categorization for {len(notes)} notes")
            start_time = time.time()

            # Initialize LLM service and prompt template
            llm = LLMService().get_llm()

            # Get the prompt template properly
            try:
                prompt_service = PromptTemplateService()
                prompt_template = prompt_service.load_prompt_template(
                    prompt_file='aba_result_analysis.yaml',
                    template_name='note-analysis'
                )
                aba_logger.info("Successfully loaded prompt template")
            except Exception as e:
                aba_logger.error(f"Error loading prompt template: {str(e)}")
                aba_logger.debug(traceback.format_exc())
                raise

            # Create a processing function that can handle both failure types
            async def process_notes(notes: List[Dict[str, Any]]):
                if not notes:
                    aba_logger.info("No failures to process")
                    return []

                # Generate cache key based on failures content
                notes_json = json.dumps(notes, sort_keys=True)
                failures_hash = hashlib.md5(
                    notes_json.encode('utf-8')
                ).hexdigest()
                cache_key = f"{self.cache_key_prefix}_{failures_hash}"

                # Try to get cached result
                cached_result = await sync_to_async(safe_cache_get)(cache_key)
                if cached_result is not None:
                    aba_logger.info(f"Cache hit for {len(notes)} failures")
                    return cached_result

                aba_logger.info(f"Cache miss - Processing {len(notes)} failures")
                try:
                    # Make sure we're using a proper JSON string for failures
                    # failures_json = json.dumps(notes)

                    # Create the chain with proper input format
                    chain = prompt_template | llm | JsonOutputParser()

                    # Format the input correctly
                    result = await chain.ainvoke({
                        "notes": notes_json
                    })

                    # Cache the result for 1 hour (3600 seconds)
                    await sync_to_async(safe_cache_set)(
                        cache_key,
                        result,
                        timeout=self.cache_ttl
                    )

                    aba_logger.info(f"Successfully processed and cached {len(notes)} failures")
                    return result

                except Exception as e:
                    aba_logger.error(f"Error processing failures: {str(e)}")
                    aba_logger.debug(traceback.format_exc())
                    # Return a default structure if parsing fails
                    return []

            # Process in batch
            # test_results_batch = [test_results[i:i + self.batch_size] for i in range(0, len(test_results), self.batch_size)]
            # batch by test_name
            # construct List(dict) fiirstly:
            notes_list = []
            for note in notes:
                notes_list.append({
                    "note_id": note[0],
                    "note_title": note[1]
                })
            test_results_batch = [notes_list[i:i + self.batch_size] for i in range(0, len(notes_list), self.batch_size)]
            tasks = [process_notes(batch) for batch in test_results_batch]

            # Wait for both tasks to complete
            results = await asyncio.gather(
                *tasks,
                return_exceptions=True
            )

            # Check for exceptions
            if isinstance(results, Exception):
                aba_logger.error(f"Exception in new failures analysis: {str(results)}")
                results = []

            elapsed_time = time.time() - start_time
            aba_logger.info(f"Completed test result categorization in {elapsed_time:.2f} seconds")

            return sum(results, [])

        except Exception as e:
            aba_logger.error(f"Error in test result categorization: {str(e)}")
            aba_logger.debug(traceback.format_exc())
            return []

    # @sync_to_async
    # def _save_categorization_result(self, results: List[Dict[str, Any]]):
    #     """
    #     Save the categorization result to the ABALUAnalysis table using bulk operations
    #     """
    #     if not results:
    #         return

    #     # Extract note_ids for batch fetching
    #     note_ids = [result['note_id'] for result in results]

    #     # Fetch all existing records in one query
    #     existing_records = ABALUAnalysis.objects.filter(
    #         note_id__in=note_ids
    #     )

    #     # Create a mapping for quick lookup
    #     records_dict = {record.note_id: record for record in existing_records}

    #     # Update the records in memory
    #     records_to_update = []
    #     for result in results:
    #         note_id = result.get('note_id')
    #         if note_id in records_dict:
    #             record = records_dict[note_id]
    #             record.category_id = int(result.get('category_id', 0))
    #             record.reason = result.get('reason', '')
    #             records_to_update.append(record)

    #     # Perform bulk update in a single query
    #     if records_to_update:
    #         ABALUAnalysis.objects.bulk_update(
    #             records_to_update,
    #             ['category_id', 'reason']
    #         )
    #         aba_logger.info(f"Bulk updated {len(records_to_update)} notes in ABALUAnalysis table")

    async def categorize(self):
        """
        Categorize the notes from lu_analysis table
        """
        aba_logger.info("Starting analyze notes")
        notes = await self._get_notes_to_analyze()
        aba_logger.info(f"Successfully fetched {len(notes)} notes to analyze")
        results = await self._categorize_notes(notes)
        aba_logger.info(f"Successfully categorized {len(results)} notes")
        created, updated = await save_note_analysis_results(results)
        aba_logger.info(f"Successfully saved {created} created, {updated} updated notes")
        return created, updated


if __name__ == "__main__":
    async def main():
        categorizer = AnalyzeNote(use_existing_analysis=True)
        await categorizer.categorize()

    asyncio.run(main())
