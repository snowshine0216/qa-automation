"""
Client Automation Views

This module provides API endpoints for client automation ETL operations.
No authentication is required for these endpoints as requested.
"""


from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status

from qm_app.services.client_automation.etl_service import ClientAutoETLService
from qm_app.utils.logger import app_logger as logger


@method_decorator(csrf_exempt, name='dispatch')
class ClientAutoETLView(APIView):
    """
    API endpoint to trigger ETL process for rebuilding temp_full_test_info table.
    No authentication required.
    """
    permission_classes = [AllowAny]  # No authentication required

    def post(self, request):
        """
        Trigger ETL process to rebuild temp_full_test_info table

        Returns:
            JSON response with ETL operation status and details
        """
        logger.info("API request received: Client Automation ETL - Rebuild temp_full_test_info")

        try:
            # Create ETL service instance
            etl_service = ClientAutoETLService()

            # Run the ETL process
            result = etl_service.rebuild_temp_full_test_info()

            if result['status'] == 'success':
                logger.info("ETL process completed successfully")
                return Response(result, status=status.HTTP_200_OK)
            else:
                logger.error(f"ETL process failed: {result.get('message', 'Unknown error')}")
                return Response(result, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        except Exception as e:
            error_msg = f"Unexpected error in ETL API: {str(e)}"
            logger.error(error_msg)
            return Response({
                'status': 'error',
                'message': error_msg,
                'timestamp': datetime.now().isoformat()
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get(self, request):
        """
        Get information about the ETL process

        Returns:
            JSON response with ETL process information
        """
        return Response({
            'status': 'info',
            'message': 'Client Automation ETL Service',
            'description': 'POST to this endpoint to trigger rebuilding of temp_full_test_info table',
            'endpoints': {
                'rebuild_table': 'POST /api/client-automation/etl/rebuild-temp-table/',
                'table_status': 'GET /api/client-automation/table-status/'
            },
            'timestamp': datetime.now().isoformat()
        }, status=status.HTTP_200_OK)


@method_decorator(csrf_exempt, name='dispatch')
class ClientAutoTableStatusView(APIView):
    """
    API endpoint to check the status of temp_full_test_info table.
    No authentication required.
    """
    permission_classes = [AllowAny]  # No authentication required

    def get(self, request):
        """
        Check the status of temp_full_test_info table

        Returns:
            JSON response with table status and statistics
        """
        logger.info("API request received: Client Automation - Check table status")

        try:
            # Create ETL service instance
            etl_service = ClientAutoETLService()

            # Check table status
            result = etl_service.check_table_exists()

            if result['status'] == 'success':
                logger.info("Table status check completed successfully")
                return Response(result, status=status.HTTP_200_OK)
            else:
                logger.error(f"Table status check failed: {result.get('message', 'Unknown error')}")
                return Response(result, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        except Exception as e:
            error_msg = f"Unexpected error in table status API: {str(e)}"
            logger.error(error_msg)
            return Response({
                'status': 'error',
                'message': error_msg,
                'timestamp': datetime.now().isoformat()
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Alternative function-based views for simpler access
@csrf_exempt
@require_http_methods(["POST"])
def rebuild_temp_table(request):
    """
    Function-based view to trigger ETL process
    Alternative endpoint that doesn't require DRF
    """
    logger.info("Function-based API request received: Rebuild temp_full_test_info")

    try:
        # Create ETL service instance
        etl_service = ClientAutoETLService()

        # Run the ETL process
        result = etl_service.rebuild_temp_full_test_info()

        if result['status'] == 'success':
            return JsonResponse(result, status=200)
        else:
            return JsonResponse(result, status=500)

    except Exception as e:
        error_msg = f"Unexpected error in ETL function API: {str(e)}"
        logger.error(error_msg)
        return JsonResponse({
            'status': 'error',
            'message': error_msg,
            'timestamp': datetime.now().isoformat()
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def check_table_status(request):
    """
    Function-based view to check table status
    Alternative endpoint that doesn't require DRF
    """
    logger.info("Function-based API request received: Check table status")

    try:
        # Create ETL service instance
        etl_service = ClientAutoETLService()

        # Check table status
        result = etl_service.check_table_exists()

        if result['status'] == 'success':
            return JsonResponse(result, status=200)
        else:
            return JsonResponse(result, status=500)

    except Exception as e:
        error_msg = f"Unexpected error in table status function API: {str(e)}"
        logger.error(error_msg)
        return JsonResponse({
            'status': 'error',
            'message': error_msg,
            'timestamp': datetime.now().isoformat()
        }, status=500)
