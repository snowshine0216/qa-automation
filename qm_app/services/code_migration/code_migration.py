import asyncio
import sys
from typing import List, Tuple
import django
import os
from pathlib import Path
from langchain_core.output_parsers import StrOutputParser
from asgiref.sync import sync_to_async


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.services.prompt_templates.migration_file_service import MigrationFileService
from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.code_migration.parse_ast import load_model_json
from qm_app.services.llm.llm_service import LLMService
from qm_app.services.prompt_templates.prompt_template_service import PromptTemplateService
from qm_app.utils.helper import hash_content


class CodeMigration:
    def __init__(self, code_mappings_content: str = None, example_spec_content: str = None, debug: bool = False):
        self.debug = debug
        logger.info(f"Initializing CodeMigration with debug={debug}")

        self.code_mappings_content = code_mappings_content or MigrationFileService().load_migration_file(None, 'json')
        self.example_spec_content = example_spec_content or MigrationFileService().load_migration_file(None, 'js')
        self.safe_cache_get = sync_to_async(safe_cache_get)
        self.safe_cache_set = sync_to_async(safe_cache_set)
        self.cache_prefix = 'code_migration_v1'
        self.cache_ttl = 60 * 60

        if not self.debug:
            logger.info("Cache enabled for CodeMigration")
        else:
            logger.info("Cache disabled for CodeMigration (debug mode)")
        self.cache_ttl = 60 * 60

    async def process_scenario(self, scenario, feature_name, feature_description,
                               example_spec_file_content, migration_chain, code_mappings):
        """Process individual scenario by splitting steps into batches of 10"""
        scenario_id = scenario.id
        scenario_name = scenario.name
        scenario_steps = scenario.steps
        BATCH_SIZE = 10

        logger.info("Processing scenario: %s - %s", scenario_id, scenario_name)

        # Check cache if debug is False
        cache_data = {
            'scenario_id': scenario_id,
            'scenario_steps': [step.model_dump() if hasattr(step, 'model_dump') else step.__dict__ for step in scenario_steps],
            'feature_name': feature_name,
            'feature_description': feature_description,
            'code_mappings': code_mappings
        }
        cache_key = f"{self.cache_prefix}_scenario_{hash_content(cache_data)}"

        if not self.debug:

            try:
                # Add timeout to cache operations to prevent hanging
                cached_result = await asyncio.wait_for(
                    self.safe_cache_get(cache_key),
                    timeout=10.0
                )
                if cached_result:
                    logger.info(f"Using cached result for scenario: {scenario_name}")
                    return cached_result
            except asyncio.TimeoutError:
                logger.warning(f"Cache get operation timed out for scenario: {scenario_name}, proceeding without cache")
            except Exception as e:
                logger.warning(f"Cache get operation failed for scenario: {scenario_name}: {str(e)}, proceeding without cache")

        # Split steps into batches of 10
        step_batches = [scenario_steps[i:i + BATCH_SIZE]
                        for i in range(0, len(scenario_steps), BATCH_SIZE)]

        logger.info(
            f"Split {len(scenario_steps)} steps into {len(step_batches)} batches")

        async def async_invoke(chain, **kwargs):
            return chain.invoke(kwargs)

        # Create and execute batch tasks in parallel
        batch_tasks = []
        for batch_idx, step_batch in enumerate(step_batches):
            # Create task immediately to start execution
            task = asyncio.create_task(async_invoke(migration_chain,
                                                    steps=step_batch,
                                                    code_mappings=code_mappings
                                                    ))
            batch_tasks.append((batch_idx, task))

        # Execute all batch tasks in parallel
        batch_results = []

        # Use asyncio.gather to run all tasks concurrently with timeout
        try:
            # Add timeout to batch processing to prevent hanging
            results = await asyncio.wait_for(
                asyncio.gather(*(task for _, task in batch_tasks)),
                timeout=600.0  # 10 minutes timeout for batch processing
            )
            # Store results with their batch indices
            for batch_idx, result in enumerate(results):
                batch_results.append(
                    (batch_idx, result.strip('```javascript').strip('\n```')))
        except asyncio.TimeoutError:
            logger.error(f"Batch processing timed out for scenario: {scenario_name}")
            # Cancel remaining tasks
            for _, task in batch_tasks:
                if not task.done():
                    task.cancel()
            # Return empty result or raise exception
            raise Exception(f"Batch processing timed out for scenario: {scenario_name}")
        except Exception as e:
            logger.error(f"Error processing batches: {e}")
            # Cancel remaining tasks
            for _, task in batch_tasks:
                if not task.done():
                    task.cancel()
            raise

        # Sort results by batch index and extract just the code
        ordered_results = [code for _, code in sorted(
            batch_results, key=lambda x: x[0])]
        logger.info(f"Ordered results: {len(ordered_results)}")

        # Merge the batch results using steps_merge_chain
        steps_merge_prompt = PromptTemplateService().load_prompt_template(
            prompt_file='migrate_cucumber_codes.yaml',
            template_name='merge-spec-codes-by-steps'
        )
        llm = LLMService().get_llm()
        steps_merge_chain = steps_merge_prompt | llm | StrOutputParser()

        logger.info(f"Start merging codes with len {len(ordered_results)}")
        all_results = "\n".join(
            [result.strip('```javascript').strip('\n```') for result in ordered_results])

        try:
            # Add timeout to steps merge operation to prevent hanging
            merged_result = await asyncio.wait_for(
                asyncio.to_thread(steps_merge_chain.invoke, {
                    "codes": all_results,
                    "feature_name": feature_name,
                    "scenario_name": scenario_name,
                    "example_spec_file": example_spec_file_content,
                    "feature_description": feature_description,
                    "scenario_id": scenario_id
                }),
                timeout=300.0  # 5 minutes timeout for merge operation
            )
        except asyncio.TimeoutError:
            logger.error(f"Steps merge operation timed out for scenario: {scenario_name}")
            # Fallback to using all_results directly
            merged_result = all_results
            logger.info("Used fallback all_results due to timeout")
        except Exception as e:
            logger.error(f"Steps merge operation failed for scenario: {scenario_name}: {str(e)}")
            # Fallback to using all_results directly
            merged_result = all_results
            logger.info("Used fallback all_results due to error")

        logger.info(f"Finished processing scenario: {scenario_name}")
        result = (all_results, merged_result.split('```javascript')[1].split('```')[0])

        # Cache result if debug is False and cache_key exists
        if cache_key and result:
            try:
                # Add timeout to cache set operation to prevent hanging
                await asyncio.wait_for(
                    self.safe_cache_set(cache_key, result, timeout=self.cache_ttl),
                    timeout=10.0
                )
                logger.info(f"Cached result for scenario: {scenario_name}")
            except asyncio.TimeoutError:
                logger.warning(f"Cache set operation timed out for scenario: {scenario_name}, continuing without caching")
            except Exception as e:
                logger.warning(f"Cache set operation failed for scenario: {scenario_name}: {str(e)}, continuing without caching")

        return result

    async def code_generation(self, ast_file_path: Path | List[Path] = None) -> List[Tuple[str, str]]:
        """
        Generate code from AST files.
        Note: Results are not cached due to large size, but will check for existing cache.

        :param ast_file_path: Single path or list of paths to AST files
        :return: List of tuples containing (file_name, generated_code)
        """
        if not ast_file_path:
            raise ValueError(
                "ast_file_path must be provided")

        logger.info(f"Starting code generation for AST files: {ast_file_path}")

        migration_prompt = PromptTemplateService().load_prompt_template(
            prompt_file='migrate_cucumber_codes.yaml',
            template_name='migrate-cucumber-codes-v4'
        )
        merge_spec_prompt = PromptTemplateService().load_prompt_template(
            prompt_file='migrate_cucumber_codes.yaml',
            template_name='merge-wdio-codes-spec'
        )
        example_spec_file_content = self.example_spec_content
        code_mappings = self.code_mappings_content
        llm = LLMService().get_llm()
        migration_chain = migration_prompt | llm | StrOutputParser()
        merge_chain = merge_spec_prompt | llm | StrOutputParser()

        async def process_single_ast(ast_path: Path):
            logger.info(f"Loading model JSON from {ast_path}")

            try:
                content = load_model_json(ast_path)
                logger.info("Model JSON loaded successfully")

                feature_name = content.name
                feature_description = content.description
                logger.info(
                    f"Feature Name: {feature_name}, Feature Description: {feature_description}")

                scenarios = content.scenarios
                logger.info(
                    f"Processing {len(scenarios)} scenarios for {feature_name}")
            except Exception as e:
                logger.error(f"Error loading AST file {ast_path}: {e}")
                raise

            tasks = [
                self.process_scenario(
                    scenario,
                    feature_name,
                    feature_description,
                    example_spec_file_content,
                    migration_chain,
                    code_mappings
                ) for scenario in scenarios
            ]

            scenario_results = []
            for task in asyncio.as_completed(tasks):
                try:
                    result = await task
                    scenario_results.append(result)
                except Exception as e:
                    logger.error(f"Error processing scenario: {e}")

            all_results = []
            merged_results = []
            for scenario_result in scenario_results:
                all_results.append(scenario_result[0])
                merged_results.append(scenario_result[1])
            merged_code = await self.merge_code(merged_results, merge_chain)
            # Extract filename from path and clean it
            file_name = Path(ast_path).stem

            logger.info(f"Completed processing AST file: {file_name}")

            # Create distinctive file names for different outputs
            merged_file_name = f"{file_name}_merged_codes.js"
            all_file_name = f"{file_name}_all_codes.js"

            result = [(merged_file_name, merged_code.strip('```javascript').strip('\n```')),
                      (all_file_name, "\n".join([result.strip('```javascript').strip('\n```') for result in all_results]))]

            return result

        # if file_path:
        #     # Convert feature file to AST first
        #     logger.info(f"Converting feature file to AST: {file_path}")
        #     result = await process_single_ast(file_path)
        #     return [result]
        # else:
            # Handle single AST file or list of AST files
        ast_files = [ast_file_path] if isinstance(
            ast_file_path, Path) else ast_file_path

        # Process all AST files in parallel
        tasks = [process_single_ast(ast_path) for ast_path in ast_files]
        results = []
        for task in asyncio.as_completed(tasks):
            try:
                result = await task
                results.append(result)
            except Exception as e:
                logger.error(f"Error processing AST file: {e}")

        logger.info(f"Completed code generation for {len(results)} files")

        # Note: Caching disabled for code generation results due to large sizes
        # Code generation results are typically too large to cache effectively
        logger.info("Skipping cache for code generation results (large data size)")

        logger.info(f"Returning {len(results)} code generation results")
        return results

    async def merge_code(self, codes: list, merge_chain):
        """
        Merge the codes and return the final code.
        Note: Caching disabled for merge operations due to large result sizes.

        :param codes: The codes to merge.
        :param merge_chain: The LLM chain for merging codes.
        :return: The final merged code.
        """
        logger.info(f"Start merging codes with len {len(codes)}")

        if len(codes) <= 1:
            logger.info("Only one code, no need to merge")
            result = codes[0] if codes else ""
            logger.info(f"Single code result: {len(result) if result else 0} characters")
        else:
            logger.info(f"Merging {len(codes)} code segments")
            try:
                # Add timeout to LLM merge operation to prevent hanging
                result = await asyncio.wait_for(
                    asyncio.to_thread(merge_chain.invoke, {"codes": codes}),
                    timeout=300.0  # 5 minutes timeout for merge operation
                )
                logger.info("Finish merging codes")
            except asyncio.TimeoutError:
                logger.error("LLM merge operation timed out")
                # Fallback to simple concatenation
                result = "\n".join(codes)
                logger.info("Used fallback concatenation due to timeout")
            except Exception as e:
                logger.error(f"LLM merge operation failed: {str(e)}")
                # Fallback to simple concatenation
                result = "\n".join(codes)
                logger.info("Used fallback concatenation due to error")

        logger.info(f"Return merge result: len {len(result) if result else 0}")
        return result


if __name__ == "__main__":
    async def main():
        # uploads file path is in the root / uploads
        # need to update docker file to mkdir / uploads
        # and update compose file to mount /uploads
        root_path = Path(__file__).parent.parent.parent.parent
        uploads_file_path = root_path / 'uploads'
        ast_file_path = uploads_file_path / 'featureModel_FormatPanel_Grid_1.json'
        code_migration = CodeMigration(
            debug=True
        )
        results = await code_migration.code_generation(
            ast_file_path=ast_file_path
        )
        print(results)

    asyncio.run(main())
