from django.urls import path
from qm_app.views.health import health_check, simple_health_check, readiness_check

# Health check URL patterns
health_urlpatterns = [
    # Comprehensive health check with component details
    path('health/', health_check, name='health_check'),

    # Simple health check for basic liveness probes
    path('health/live/', simple_health_check, name='simple_health_check'),

    # Readiness check for traffic readiness
    path('health/ready/', readiness_check, name='readiness_check'),

    # Alternative paths for compatibility
    path('healthz/', health_check, name='healthz'),  # Kubernetes-style
    path('ping/', simple_health_check, name='ping'),  # Simple ping endpoint
]
