from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from qm_app.services.aba_v2.aba_etl.etl_table_generator import (
    ABAAnalysisTableGenerator,
)

# No other imports needed - all are unused


async def refresh_jenkins_data(request, server_type=None):
    """API endpoint to get Jenkins data from cache/database without refreshing from Jenkins API"""

    return JsonResponse({
        'status': 'retired',
        'message': 'Jenkins functionality has been retired.',
        'data': {}
    })


async def jenkins_stats(request, server_type=None):
    """
    API endpoint to get Jenkins statistics from cache or database.
    Only retrieves data from cache/database, never directly from Jenkins API.
    """

    return JsonResponse({
        'status': 'retired',
        'message': 'Jenkins functionality has been retired.',
        'data': {}
    })


async def jenkins_jobs(request, server_type):
    """API endpoint to get Jenkins jobs data from cache or database"""

    return JsonResponse({
        'status': 'retired',
        'message': 'Jenkins functionality has been retired.',
        'data': {}
    })


@csrf_exempt
async def aba_generate_analysis_table(request):
    """
    Generate the ABA ETL analysis table.

    Method: POST (idempotent over writes; existing table is dropped and recreated)
    Auth: Not required
    """
    if request.method not in ("POST", "PUT"):
        return JsonResponse({
            'success': False,
            'message': 'Method not allowed. Use POST.'
        }, status=405)

    generator = ABAAnalysisTableGenerator()
    result = generator.generate_analysis_table()
    status_code = 200 if result.get('success') else 500
    return JsonResponse(result, status=status_code, safe=False)


@csrf_exempt
async def aba_get_table_statistics(request):
    """
    Get statistics for the ABA ETL analysis table.

    Method: GET
    Auth: Not required
    """
    if request.method != "GET":
        return JsonResponse({
            'success': False,
            'message': 'Method not allowed. Use GET.'
        }, status=405)

    generator = ABAAnalysisTableGenerator()
    stats = generator.get_table_statistics()
    return JsonResponse({
        'success': True,
        'table_name': getattr(generator, 'etl_table_name', 'qm_app_aba_etl_table'),
        'statistics': stats,
    }, status=200)
