"""
Secure credential service for handling sensitive data.

This service provides multiple security layers for protecting sensitive credentials:
1. JWT token wrapping with expiration
2. AES encryption with Django SECRET_KEY
3. Base64 encoding with timestamp (basic obfuscation)
4. Redis cache-based session tokens
"""

import jwt
import base64
import json
import time
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


class CredentialSecurityService:
    """
    Service for securely handling credentials with multiple encoding/encryption options.
    """

    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.jwt_expiry_minutes = getattr(settings, 'JWT_CREDENTIAL_EXPIRY_MINUTES', 15)
        self.cache_expiry_seconds = getattr(settings, 'CREDENTIAL_CACHE_EXPIRY_SECONDS', 900)  # 15 minutes

    def _generate_encryption_key(self, salt: bytes = None) -> Fernet:
        """Generate encryption key from Django SECRET_KEY."""
        if salt is None:
            salt = b'credential_service_salt_2024'

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(self.secret_key.encode()))
        return Fernet(key)

    def create_jwt_wrapped_credentials(self, credentials: Dict[str, Any]) -> str:
        """
        Wrap credentials in a JWT token with expiration.

        Most secure option - industry standard with built-in expiration.
        """
        payload = {
            'credentials': credentials,
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(minutes=self.jwt_expiry_minutes),
            'purpose': 'credential_access'
        }

        token = jwt.encode(payload, self.secret_key, algorithm='HS256')
        return token

    def decode_jwt_credentials(self, token: str) -> Dict[str, Any]:
        """Decode and validate JWT wrapped credentials."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=['HS256'])
            return payload.get('credentials', {})
        except jwt.ExpiredSignatureError:
            raise ValueError("Credential token has expired")
        except jwt.InvalidTokenError:
            raise ValueError("Invalid credential token")

    def encrypt_credentials(self, credentials: Dict[str, Any]) -> str:
        """
        Encrypt credentials using AES encryption.

        Strong encryption option using Django SECRET_KEY as key derivation source.
        """
        fernet = self._generate_encryption_key()
        credentials_json = json.dumps(credentials)
        encrypted_data = fernet.encrypt(credentials_json.encode())
        return base64.urlsafe_b64encode(encrypted_data).decode()

    def decrypt_credentials(self, encrypted_data: str) -> Dict[str, Any]:
        """Decrypt AES encrypted credentials."""
        try:
            fernet = self._generate_encryption_key()
            decoded_data = base64.urlsafe_b64decode(encrypted_data.encode())
            decrypted_json = fernet.decrypt(decoded_data).decode()
            return json.loads(decrypted_json)
        except Exception as e:
            raise ValueError(f"Failed to decrypt credentials: {str(e)}")

    def encode_credentials_base64(self, credentials: Dict[str, Any]) -> str:
        """
        Simple base64 encoding with timestamp (basic obfuscation only).

        Note: This is NOT encryption, just obfuscation. Use for non-critical environments only.
        """
        data = {
            'credentials': credentials,
            'timestamp': int(time.time()),
            'expires_at': int(time.time()) + self.cache_expiry_seconds
        }
        json_data = json.dumps(data)
        encoded = base64.urlsafe_b64encode(json_data.encode()).decode()
        return encoded

    def decode_credentials_base64(self, encoded_data: str) -> Dict[str, Any]:
        """Decode base64 encoded credentials with expiration check."""
        try:
            json_data = base64.urlsafe_b64decode(encoded_data.encode()).decode()
            data = json.loads(json_data)

            if int(time.time()) > data.get('expires_at', 0):
                raise ValueError("Credential data has expired")

            return data.get('credentials', {})
        except Exception as e:
            raise ValueError(f"Failed to decode credentials: {str(e)}")

    def create_session_token(self, credentials: Dict[str, Any], user_id: str) -> str:
        """
        Store credentials in Redis cache and return session token.

        Most secure for internal networks - credentials never leave the server.
        """
        session_id = hashlib.sha256(
            f"{user_id}_{int(time.time())}_{self.secret_key}".encode()
        ).hexdigest()[:32]

        cache_key = f"credential_session:{session_id}"

        session_data = {
            'credentials': credentials,
            'user_id': user_id,
            'created_at': timezone.now().isoformat(),
            'expires_at': (timezone.now() + timedelta(seconds=self.cache_expiry_seconds)).isoformat()
        }

        cache.set(cache_key, session_data, self.cache_expiry_seconds)
        return session_id

    def get_credentials_by_session(self, session_token: str, user_id: str) -> Dict[str, Any]:
        """Retrieve credentials from Redis using session token."""
        cache_key = f"credential_session:{session_token}"
        session_data = cache.get(cache_key)

        if not session_data:
            raise ValueError("Session token not found or expired")

        if session_data.get('user_id') != user_id:
            raise ValueError("Session token does not belong to user")

        return session_data.get('credentials', {})

    def invalidate_session(self, session_token: str) -> bool:
        """Invalidate a session token."""
        cache_key = f"credential_session:{session_token}"
        cache.delete(cache_key)
        return True


def get_secure_jfrog_credentials(security_method: str = 'jwt', user_id: str = None) -> Dict[str, Any]:
    """
    Get JFROG credentials using specified security method.

    Args:
        security_method: 'jwt', 'encrypt', 'base64', or 'session'
        user_id: Required for session method

    Returns:
        Dictionary with secured credentials
    """
    service = CredentialSecurityService()

    # Get raw credentials
    raw_credentials = {
        'jfrog_user': settings.JFROG_USER,
        'jfrog_token': settings.JFROG_TOKEN,
    }

    if security_method == 'jwt':
        secured_data = service.create_jwt_wrapped_credentials(raw_credentials)
        return {
            'status': 'success',
            'method': 'jwt',
            'token': secured_data,
            'expires_in_minutes': service.jwt_expiry_minutes,
            'note': 'Use decode_jwt_token endpoint to extract credentials'
        }

    elif security_method == 'encrypt':
        secured_data = service.encrypt_credentials(raw_credentials)
        return {
            'status': 'success',
            'method': 'aes_encryption',
            'encrypted_data': secured_data,
            'note': 'Use decrypt_credentials endpoint to extract credentials'
        }

    elif security_method == 'base64':
        secured_data = service.encode_credentials_base64(raw_credentials)
        return {
            'status': 'success',
            'method': 'base64_obfuscation',
            'encoded_data': secured_data,
            'expires_in_seconds': service.cache_expiry_seconds,
            'note': 'Use decode_base64_credentials endpoint to extract credentials. WARNING: This is obfuscation, not encryption!'
        }

    elif security_method == 'session':
        if not user_id:
            raise ValueError("user_id is required for session method")

        session_token = service.create_session_token(raw_credentials, user_id)
        return {
            'status': 'success',
            'method': 'redis_session',
            'session_token': session_token,
            'expires_in_seconds': service.cache_expiry_seconds,
            'note': 'Use get_session_credentials endpoint with this token to extract credentials'
        }

    else:
        raise ValueError(f"Invalid security method: {security_method}")
