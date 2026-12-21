"""Password hashing, signed bearer tokens, and authenticated route helpers."""

import logging
from functools import wraps
import re
from typing import Any, Callable
from uuid import uuid4

from flask import g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import AuthConfig
from backend.services.errors import ApiError

LOGGER = logging.getLogger(__name__)


EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 12
DUMMY_PASSWORD_HASH = generate_password_hash("doontime-invalid-login-placeholder")


def validate_email(email: Any) -> str:
    if not isinstance(email, str):
        raise ApiError(400, "invalid_email", "email must be a string.")
    normalized = email.strip().lower()
    if len(normalized) > 254 or not EMAIL_PATTERN.fullmatch(normalized):
        raise ApiError(400, "invalid_email", "A valid email address is required.")
    return normalized


def validate_password(password: Any) -> str:
    if not isinstance(password, str):
        raise ApiError(400, "invalid_password", "password must be a string.")
    if not MIN_PASSWORD_LENGTH <= len(password) <= 1024:
        raise ApiError(
            400,
            "invalid_password",
            f"password must contain between {MIN_PASSWORD_LENGTH} and 1024 characters.",
        )
    return password


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": user["user_id"],
        "email": user["email"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
    }


def create_user(
    repository,
    email: Any,
    password: Any,
    role: str = "operator",
) -> dict[str, Any]:
    normalized_email = validate_email(email)
    validated_password = validate_password(password)
    if role not in {"admin", "operator"}:
        raise ApiError(400, "invalid_role", "role must be 'admin' or 'operator'.")
    user = {
        "user_id": str(uuid4()),
        "email": normalized_email,
        "password_hash": generate_password_hash(validated_password),
        "role": role,
        "is_active": True,
    }
    if not repository.add_user(user):
        raise ApiError(409, "user_exists", "A user with this email already exists.")
    return public_user(user)


class AuthManager:
    def __init__(self, config: AuthConfig) -> None:
        self._serializer = URLSafeTimedSerializer(
            config.secret_key,
            salt="doontime-api-bearer-v1",
        )
        self._token_ttl_seconds = config.token_ttl_seconds

    @property
    def token_ttl_seconds(self) -> int:
        return self._token_ttl_seconds

    def issue_token(self, user: dict[str, Any]) -> str:
        return self._serializer.dumps({"sub": user["user_id"]})

    def authenticate(
        self,
        repository,
        email: Any,
        password: Any,
    ) -> tuple[dict[str, Any], str]:
        normalized_email = validate_email(email)
        if not isinstance(password, str) or not password or len(password) > 1024:
            raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
        user = repository.get_user_by_email(normalized_email)
        password_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
        password_matches = check_password_hash(password_hash, password)
        if not user or not user["is_active"] or not password_matches:
            LOGGER.warning("Authentication failed for email=%s", normalized_email)
            raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
        token = self.issue_token(user)
        return public_user(user), token

    def user_from_token(self, repository, token: str) -> dict[str, Any]:
        try:
            claims = self._serializer.loads(
                token,
                max_age=self._token_ttl_seconds,
            )
        except (BadSignature, SignatureExpired) as error:
            raise ApiError(401, "invalid_token", "Bearer token is invalid or expired.") from error
        user_id = claims.get("sub") if isinstance(claims, dict) else None
        user = repository.get_user_by_id(user_id) if isinstance(user_id, str) else None
        if not user or not user["is_active"]:
            raise ApiError(401, "invalid_token", "Bearer token is invalid or expired.")
        return public_user(user)


def require_auth(auth_manager: AuthManager, repository):
    def decorator(function: Callable):
        @wraps(function)
        def wrapped(*args, **kwargs):
            authorization = request.headers.get("Authorization", "")
            scheme, separator, token = authorization.partition(" ")
            if scheme.lower() != "bearer" or not separator or not token.strip():
                error = ApiError(
                    401,
                    "authentication_required",
                    "A valid Bearer token is required.",
                )
                return jsonify({"error": {"code": error.code, "message": error.message}}), 401
            try:
                g.current_user = auth_manager.user_from_token(repository, token.strip())
            except ApiError as error:
                return jsonify(
                    {"error": {"code": error.code, "message": error.message}}
                ), error.status_code
            return function(*args, **kwargs)

        return wrapped

    return decorator


def require_admin(function: Callable):
    @wraps(function)
    def wrapped(*args, **kwargs):
        user = getattr(g, "current_user", None)
        if user is None or user["role"] != "admin":
            error = ApiError(
                403,
                "admin_required",
                "Administrator permissions are required.",
            )
            return jsonify({"error": {"code": error.code, "message": error.message}}), 403
        return function(*args, **kwargs)

    return wrapped
