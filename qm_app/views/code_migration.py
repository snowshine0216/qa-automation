import asyncio
import json
import os
from pathlib import Path
from typing import Optional

from django.conf import settings
from django.core.files.storage import default_storage
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from asgiref.sync import sync_to_async

from qm_app.services.code_migration.code_migration import CodeMigration
from qm_app.services.prompt_templates.migration_file_service import MigrationFileService
from qm_app.utils.logger import app_logger as logger


def code_migration_home(request):
    """Render the code migration home page"""
    context = {
        'current_section': 'code_migration'
    }
    return render(request, 'code_migration/code_migration.html', context)


@csrf_exempt
@require_http_methods(["POST"])
def upload_files(request):
    """Handle file uploads to the uploads folder"""
    try:
        uploaded_files = []

        if not request.FILES:
            return JsonResponse({
                'success': False,
                'error': 'No files uploaded'
            }, status=400)

        # Ensure uploads directory exists
        uploads_dir = Path(settings.BASE_DIR) / 'uploads'
        uploads_dir.mkdir(exist_ok=True)

        for field_name, uploaded_file in request.FILES.items():
            # Save file to uploads directory
            file_path = uploads_dir / uploaded_file.name

            with open(file_path, 'wb+') as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)

            uploaded_files.append({
                'field_name': field_name,
                'filename': uploaded_file.name,
                'path': file_path.as_posix(),
                'size': uploaded_file.size
            })

            logger.info(f"Uploaded file: {uploaded_file.name} to {file_path}")

        return JsonResponse({
            'success': True,
            'files': uploaded_files,
            'message': f'Successfully uploaded {len(uploaded_files)} file(s)'
        })

    except Exception as e:
        logger.error(f"Error uploading files: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def process_code_migration(request):
    """Process code migration with uploaded files or default configurations"""
    try:
        data = json.loads(request.body)

        # Extract parameters
        code_mappings_content = data.get('code_mappings_content', '')
        example_spec_content = data.get('example_spec_content', '')
        uploaded_file_paths = data.get('uploaded_file_paths', [])
        debug = data.get('debug', False)

        logger.info(f"Processing code migration with debug={debug}")

        # Run async code generation
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            result = loop.run_until_complete(
                _run_code_migration(
                    code_mappings_content,
                    example_spec_content,
                    uploaded_file_paths,
                    debug
                )
            )

            return JsonResponse({
                'success': True,
                'result': result,
                'message': 'Code migration completed successfully'
            })

        finally:
            loop.close()

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON data'
        }, status=400)
    except Exception as e:
        logger.error(f"Error processing code migration: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


async def _run_code_migration(
    code_mappings_content: Optional[str],
    example_spec_content: Optional[str],
    uploaded_file_paths: list,
    debug: bool = False
) -> dict:
    """Run the code migration process asynchronously"""

    # Initialize CodeMigration with provided content or defaults
    code_migration = CodeMigration(
        code_mappings_content=code_mappings_content,
        example_spec_content=example_spec_content,
        debug=debug
    )

    if not uploaded_file_paths:
        raise ValueError("No files provided for migration")

    # Convert string paths to Path objects
    ast_file_paths = [Path(path) for path in uploaded_file_paths]

    # Validate files exist
    for file_path in ast_file_paths:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        if not file_path.is_file():
            raise ValueError(f"Path is not a file: {file_path}")

    logger.info(f"Starting code migration for {len(ast_file_paths)} files")

    # Run code generation with timeout protection
    try:
        logger.info("Calling code_migration.code_generation...")
        results = await asyncio.wait_for(
            code_migration.code_generation(
                ast_file_path=ast_file_paths[0] if len(ast_file_paths) == 1 else ast_file_paths
            ),
            timeout=1800.0  # 30 minutes timeout for entire code generation
        )
        logger.info(f"Code generation completed, got {len(results) if results else 0} results")
    except asyncio.TimeoutError:
        logger.error("Code generation operation timed out")
        raise Exception("Code generation operation timed out after 30 minutes")
    except Exception as e:
        logger.error(f"Code generation failed: {str(e)}")
        raise

    # Process results to make them JSON serializable
    logger.info("Starting to process results for JSON serialization...")
    try:
        processed_results = []
        for i, result_group in enumerate(results):
            logger.info(f"Processing result group {i + 1}/{len(results)}")
            if isinstance(result_group, list):
                processed_group = []
                for j, item in enumerate(result_group):
                    if isinstance(item, tuple) and len(item) == 2:
                        processed_group.append({
                            'filename': item[0],
                            'code': item[1]
                        })
                        logger.info(f"Processed file: {item[0]} ({len(item[1]) if item[1] else 0} characters)")
                    else:
                        processed_group.append(str(item))
                        logger.info(f"Processed item as string: {type(item)}")
                processed_results.append(processed_group)
            else:
                processed_results.append(str(result_group))
                logger.info(f"Processed result_group as string: {type(result_group)}")

        logger.info("Completed processing results for JSON serialization")
    except Exception as e:
        logger.error(f"Error processing results: {str(e)}")
        raise

    logger.info("Returning final results")
    return {
        'files_processed': len(ast_file_paths),
        'results': processed_results,
        'debug_mode': debug
    }


@require_http_methods(["GET"])
def get_default_configs(request):
    """Get default code mappings and example spec content"""
    try:
        migration_service = MigrationFileService()

        # Load default configurations
        default_code_mappings = migration_service.load_migration_file(None, 'json')
        default_example_spec = migration_service.load_migration_file(None, 'js')

        return JsonResponse({
            'success': True,
            'code_mappings': default_code_mappings,
            'example_spec': default_example_spec
        })

    except Exception as e:
        logger.error(f"Error loading default configs: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def list_uploaded_files(request):
    """List files in the uploads directory"""
    try:
        uploads_dir = Path(settings.BASE_DIR) / 'uploads'

        if not uploads_dir.exists():
            return JsonResponse({
                'success': True,
                'files': [],
                'message': 'Uploads directory does not exist'
            })

        files = []
        for file_path in uploads_dir.iterdir():
            if file_path.is_file():
                files.append({
                    'name': file_path.name,
                    'path': str(file_path),
                    'size': file_path.stat().st_size,
                    'extension': file_path.suffix
                })

        return JsonResponse({
            'success': True,
            'files': files,
            'count': len(files)
        })

    except Exception as e:
        logger.error(f"Error listing uploaded files: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
