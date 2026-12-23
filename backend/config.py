"""Environment-backed MySQL and authentication settings."""

from dataclasses import dataclass
import math
import os
from typing import Mapping, Optional


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    pool_size: int = 5

    @classmethod
    def from_env(
        cls,
        environ: Optional[Mapping[str, str]] = None,
    ) -> "DatabaseConfig":
        values = os.environ if environ is None else environ
        required = (
            "DOONTIME_DB_USER",
            "DOONTIME_DB_PASSWORD",
        )
        missing = [name for name in required if not values.get(name)]
        if missing:
            raise RuntimeError(
                "Missing required MySQL environment variables: "
                + ", ".join(missing)
            )
        try:
            port = int(values.get("DOONTIME_DB_PORT", "3306"))
            pool_size = int(values.get("DOONTIME_DB_POOL_SIZE", "5"))
        except ValueError as error:
            raise RuntimeError("MySQL port and pool size must be integers.") from error
        if not 1 <= port <= 65535:
            raise RuntimeError("DOONTIME_DB_PORT must be between 1 and 65535.")
        if not 1 <= pool_size <= 32:
            raise RuntimeError("DOONTIME_DB_POOL_SIZE must be between 1 and 32.")

        host = values.get("DOONTIME_DB_HOST", "127.0.0.1").strip()
        database = values.get("DOONTIME_DB_NAME", "doontime").strip()
        user = values["DOONTIME_DB_USER"].strip()
        password = values["DOONTIME_DB_PASSWORD"]
        if not host or not database or not user:
            raise RuntimeError(
                "DOONTIME_DB_HOST, DOONTIME_DB_NAME, and DOONTIME_DB_USER "
                "must not be empty."
            )
        return cls(host, port, user, password, database, pool_size)


@dataclass(frozen=True)
class AuthConfig:
    secret_key: str
    token_ttl_seconds: int = 3600

    @classmethod
    def from_env(
        cls,
        environ: Optional[Mapping[str, str]] = None,
    ) -> "AuthConfig":
        values = os.environ if environ is None else environ
        secret_key = values.get("DOONTIME_AUTH_SECRET", "")
        if len(secret_key.encode("utf-8")) < 32:
            raise RuntimeError(
                "DOONTIME_AUTH_SECRET must contain at least 32 bytes. "
                "Generate one with Python's secrets.token_urlsafe(48)."
            )
        try:
            ttl = int(values.get("DOONTIME_TOKEN_TTL_SECONDS", "3600"))
        except ValueError as error:
            raise RuntimeError("DOONTIME_TOKEN_TTL_SECONDS must be an integer.") from error
        if not 60 <= ttl <= 86400:
            raise RuntimeError(
                "DOONTIME_TOKEN_TTL_SECONDS must be between 60 and 86400."
            )
        return cls(secret_key, ttl)


@dataclass(frozen=True)
class MaintenanceConfig:
    work_order_threshold: float = 0.80

    @classmethod
    def from_env(
        cls,
        environ: Optional[Mapping[str, str]] = None,
    ) -> "MaintenanceConfig":
        values = os.environ if environ is None else environ
        try:
            threshold = float(values.get("DOONTIME_WORK_ORDER_THRESHOLD", "0.80"))
        except ValueError as error:
            raise RuntimeError(
                "DOONTIME_WORK_ORDER_THRESHOLD must be numeric."
            ) from error
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise RuntimeError(
                "DOONTIME_WORK_ORDER_THRESHOLD must be between 0 and 1."
            )
        return cls(threshold)
