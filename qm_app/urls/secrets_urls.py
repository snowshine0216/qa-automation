from django.urls import path
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from qm_app.services.security import get_secure_jfrog_credentials, CredentialSecurityService


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_jfrog_credentials_secure(request):
    """
    SECURE API endpoint to retrieve JFROG credentials with multiple security options.

    Query Parameters:
        method: Security method ('jwt', 'encrypt', 'base64', 'session')
                Default: 'jwt' (most secure)

    Returns:
        JsonResponse: Dictionary containing secured credentials
    """
    try:
        security_method = request.GET.get('method', 'jwt')
        user_id = str(request.user.id) if request.user.is_authenticated else None

        if security_method not in ['jwt', 'encrypt', 'base64', 'session']:
            return Response({
                'status': 'error',
                'message': f'Invalid security method. Use: jwt, encrypt, base64, or session'
            }, status=400)

        secured_credentials = get_secure_jfrog_credentials(
            security_method=security_method,
            user_id=user_id
        )

        return Response(secured_credentials)

    except AttributeError as e:
        return Response({
            'status': 'error',
            'message': f'JFROG credentials not configured: {str(e)}'
        }, status=500)
    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=400)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to retrieve JFROG credentials: {str(e)}'
        }, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def decode_jwt_token(request):
    """
    Decode JWT wrapped credentials.

    POST Body:
        {
            "token": "jwt_token_string"
        }
    """
    try:
        token = request.data.get('token')
        if not token:
            return Response({
                'status': 'error',
                'message': 'Token is required'
            }, status=400)

        service = CredentialSecurityService()
        credentials = service.decode_jwt_credentials(token)

        return Response({
            'status': 'success',
            'credentials': credentials
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=400)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to decode token: {str(e)}'
        }, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def decrypt_credentials(request):
    """
    Decrypt AES encrypted credentials.

    POST Body:
        {
            "encrypted_data": "encrypted_string"
        }
    """
    try:
        encrypted_data = request.data.get('encrypted_data')
        if not encrypted_data:
            return Response({
                'status': 'error',
                'message': 'Encrypted data is required'
            }, status=400)

        service = CredentialSecurityService()
        credentials = service.decrypt_credentials(encrypted_data)

        return Response({
            'status': 'success',
            'credentials': credentials
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=400)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to decrypt data: {str(e)}'
        }, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def decode_base64_credentials(request):
    """
    Decode base64 obfuscated credentials.

    POST Body:
        {
            "encoded_data": "base64_string"
        }
    """
    try:
        encoded_data = request.data.get('encoded_data')
        if not encoded_data:
            return Response({
                'status': 'error',
                'message': 'Encoded data is required'
            }, status=400)

        service = CredentialSecurityService()
        credentials = service.decode_credentials_base64(encoded_data)

        return Response({
            'status': 'success',
            'credentials': credentials,
            'warning': 'Base64 is obfuscation only, not encryption. Use JWT or AES for security.'
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=400)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to decode data: {str(e)}'
        }, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def get_session_credentials(request):
    """
    Get credentials using Redis session token.

    POST Body:
        {
            "session_token": "session_token_string"
        }
    """
    try:
        session_token = request.data.get('session_token')
        if not session_token:
            return Response({
                'status': 'error',
                'message': 'Session token is required'
            }, status=400)

        user_id = str(request.user.id)
        service = CredentialSecurityService()
        credentials = service.get_credentials_by_session(session_token, user_id)

        return Response({
            'status': 'success',
            'credentials': credentials
        })

    except ValueError as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=400)
    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to retrieve session credentials: {str(e)}'
        }, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def invalidate_session(request):
    """
    Invalidate a Redis session token.

    POST Body:
        {
            "session_token": "session_token_string"
        }
    """
    try:
        session_token = request.data.get('session_token')
        if not session_token:
            return Response({
                'status': 'error',
                'message': 'Session token is required'
            }, status=400)

        service = CredentialSecurityService()
        success = service.invalidate_session(session_token)

        return Response({
            'status': 'success',
            'invalidated': success
        })

    except Exception as e:
        return Response({
            'status': 'error',
            'message': f'Failed to invalidate session: {str(e)}'
        }, status=500)


# DEPRECATED: Use get_jfrog_credentials_secure instead
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_jfrog_credentials(request):
    """
    DEPRECATED: Direct credential exposure - use get_jfrog_credentials_secure instead.

    This endpoint is kept for backward compatibility but should not be used.
    It directly exposes sensitive credentials in the response.
    """
    return Response({
        'status': 'error',
        'message': 'This endpoint is deprecated due to security concerns. Use /api/secrets/jfrog/secure/ instead',
        'deprecated': True,
        'alternative_endpoint': '/api/secrets/jfrog/secure/',
        'security_methods': ['jwt', 'encrypt', 'base64', 'session']
    }, status=410)


# Secrets API URL patterns
secrets_urlpatterns = [
    # SECURE JFROG API endpoints
    path('api/secrets/jfrog/secure/', get_jfrog_credentials_secure, name='get_jfrog_credentials_secure'),

    # Credential decoding endpoints
    path('api/secrets/decode/jwt/', decode_jwt_token, name='decode_jwt_token'),
    path('api/secrets/decrypt/aes/', decrypt_credentials, name='decrypt_credentials'),
    path('api/secrets/decode/base64/', decode_base64_credentials, name='decode_base64_credentials'),

    # Session-based credential endpoints
    path('api/secrets/session/get/', get_session_credentials, name='get_session_credentials'),
    path('api/secrets/session/invalidate/', invalidate_session, name='invalidate_session'),

    # DEPRECATED endpoint (kept for backward compatibility)
    path('api/secrets/jfrog/credentials/', get_jfrog_credentials, name='get_jfrog_credentials_deprecated'),
]
