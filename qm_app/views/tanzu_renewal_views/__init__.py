"""
Tanzu Auto-Renewal Views.
"""
import json
import logging

from django.http import JsonResponse
from django.views import View
from django.views.generic import TemplateView
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from asgiref.sync import sync_to_async, async_to_sync

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from pydantic import ValidationError

from qm_app.models import TanzuRegistration, TanzuRenewalHistory
from qm_app.services.github_service.tanzu_auto_renewal_service import (
    TanzuAutoRenewalService
)
from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    TanzuHelperRenewNotificationService,
    get_tanzu_helper_notification_service,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuNotifyRequest,
)
from .serializers import (
    TanzuRegistrationSerializer,
    TanzuRegistrationCreateSerializer,
    TanzuRenewalTriggerSerializer,
    TanzuRenewalHistorySerializer,
)

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRegistrationListCreateView(View):
    """List and create Tanzu registrations."""

    async def get(self, request):
        """List all registrations."""
        registrations = await sync_to_async(list)(
            TanzuRegistration.objects.all()
        )
        serializer = TanzuRegistrationSerializer(registrations, many=True)
        return JsonResponse({'registrations': serializer.data})

    async def post(self, request):
        """Register environments for auto-renewal."""
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

        serializer = TanzuRegistrationCreateSerializer(data=data)
        if not serializer.is_valid():
            return JsonResponse(serializer.errors, status=400)

        service = TanzuAutoRenewalService()
        client_ip = request.META.get('REMOTE_ADDR')
        result = await service.register_environments(
            serializer.validated_data['environment_ids'],
            registered_by_ip=client_ip,
        )

        return JsonResponse({
            'success': True,
            **result
        })


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRegistrationDetailView(View):
    """Get or deactivate a single registration."""

    async def get(self, request, pk):
        """Get registration detail."""
        try:
            registration = await sync_to_async(
                TanzuRegistration.objects.get
            )(pk=pk)
            serializer = TanzuRegistrationSerializer(registration)
            return JsonResponse(serializer.data)
        except TanzuRegistration.DoesNotExist:
            return JsonResponse({'error': 'Not found'}, status=404)

    async def delete(self, request, pk):
        """Deactivate registration."""
        try:
            registration = await sync_to_async(
                TanzuRegistration.objects.get
            )(pk=pk)
            await sync_to_async(registration.deactivate)()
            return JsonResponse({'success': True})
        except TanzuRegistration.DoesNotExist:
            return JsonResponse({'error': 'Not found'}, status=404)


@method_decorator(csrf_exempt, name='dispatch')
class TanzuRenewalTriggerView(View):
    """Jenkins trigger endpoint for renewal checks."""

    async def post(self, request):
        """Trigger renewal check."""
        try:
            data = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            data = {}

        serializer = TanzuRenewalTriggerSerializer(data=data)
        if not serializer.is_valid():
            return JsonResponse(serializer.errors, status=400)

        service = TanzuAutoRenewalService()

        # 1. Sync status of existing pending renewals
        sync_results = await service.sync_pending_renewals()

        # 2. Trigger new renewals for eligible environments
        renewal_results = await service.trigger_renewals(
            dry_run=serializer.validated_data.get('dry_run', False),
            environment_filter=serializer.validated_data.get('environment_filter'),
        )

        renewals_triggered = sum(1 for r in renewal_results if r.success and not r.skipped)

        return JsonResponse({
            'success': True,
            'triggered_at': timezone.now().isoformat(),
            'sync_summary': sync_results,
            'environments_checked': len(renewal_results),
            'renewals_triggered': renewals_triggered,
            'details': [r.to_dict() for r in renewal_results],
        })


class TanzuWhitelistEnvironmentsView(View):
    """Query whitelist environments."""

    async def get(self, request):
        """Get all environments from whitelist."""
        service = TanzuAutoRenewalService()
        environments = await service.fetch_whitelist_async()
        return JsonResponse({
            'environments': [
                {
                    'environment_name': e.environment_name,
                    'owner': e.owner,
                    'email': e.email,
                    'owner_team': e.owner_team,
                    'expires': e.expires,
                    'description': e.description,
                }
                for e in environments
            ]
        })


class TanzuRenewalHistoryView(View):
    """View renewal history."""

    async def get(self, request):
        """Get renewal history."""
        limit = int(request.GET.get('limit', 50))
        history = await sync_to_async(list)(
            TanzuRenewalHistory.objects.select_related('registration')[:limit]
        )
        serializer = TanzuRenewalHistorySerializer(history, many=True)
        return JsonResponse({'history': serializer.data})


class TanzuRenewalDashboardView(TemplateView):
    """Dashboard view for Tanzu Auto-Renewal management UI."""

    template_name = 'tanzu_renewal/dashboard.html'

    def get_context_data(self, **kwargs):
        """Add context data for the template."""
        context = super().get_context_data(**kwargs)
        context['current_section'] = 'tanzu_renewal'
        return context


class TanzuRenewalNotifyView(APIView):
    """
    API endpoint to send Tanzu renewal notifications to Teams.

    POST /api/tanzu-renewal/notify

    Accepts the response from /api/tanzu-renewal/trigger and sends
    appropriate notifications to Teams channels.
    """

    # Service-to-service endpoint (called by Jenkins), no auth required
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """
        Send Tanzu renewal notification to Teams.

        Request Body:
            {
                "trigger_response": { ... response from /trigger ... },
                "force_send": false  // optional, for testing
            }

        Response:
            {
                "success": true,
                "success_cards_sent": 1,
                "failure_cards_sent": 0,
                "prs_notified": 2,
                "message": "Sent 1 success card with 2 PRs"
            }
        """
        try:
            notify_request = TanzuNotifyRequest.model_validate(request.data)
        except ValidationError as e:
            logger.warning(
                "Invalid Tanzu notify request",
                extra={"errors": str(e.errors())},
            )
            return Response(
                {"success": False, "error": "Invalid request", "details": e.errors()},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            logger.exception("Unexpected error parsing Tanzu notify request")
            return Response(
                {"success": False, "error": f"Failed to parse request: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            service = get_tanzu_helper_notification_service()
            result = async_to_sync(service.send_renewal_notification)(
                trigger_response=notify_request.trigger_response,
                force_send=notify_request.force_send,
            )
        except Exception as e:
            logger.exception("Error sending Tanzu renewal notification")
            return Response(
                {"success": False, "error": f"Notification failed: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({
            "success": result.success,
            "success_cards_sent": result.success_cards_sent,
            "failure_cards_sent": result.failure_cards_sent,
            "prs_notified": result.prs_notified,
            "failures_notified": result.failures_notified,
            "message": result.message,
            "skipped_dry_run": result.skipped_dry_run,
            "errors": result.errors,
        })
