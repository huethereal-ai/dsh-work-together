"""Local, reproducible Phase 7 operations primitives.

These helpers validate operational configuration and copy SQLite databases.
They do not provision production TLS, monitoring, or deployment infrastructure.
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any, Mapping


class ConfigurationError(ValueError):
    """Raised when an operations configuration is invalid."""


def validate_production_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Validate TLS, Origin, rate and request-size settings."""
    required = ("tls_enabled", "allowed_origins", "rate_limit", "request_size_limit")
    missing = [key for key in required if key not in config]
    if missing:
        raise ConfigurationError("MISSING_CONFIG:" + ",".join(missing))
    if config["tls_enabled"] is not True:
        raise ConfigurationError("TLS_REQUIRED")
    origins = config["allowed_origins"]
    if isinstance(origins, str) or not isinstance(origins, (list, tuple, set)) or not origins:
        raise ConfigurationError("ORIGIN_ALLOWLIST_REQUIRED")
    if any(not isinstance(origin, str) or not origin.strip() for origin in origins):
        raise ConfigurationError("ORIGIN_ALLOWLIST_REQUIRED")
    for key in ("rate_limit", "request_size_limit"):
        value = config[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise ConfigurationError("LIMITS_MUST_BE_POSITIVE")
    return {"valid": True, "tls_enabled": True, "allowed_origins": list(origins)}


def validate_config(config: Mapping[str, Any]) -> Mapping[str, Any]:
    """Validate nested or flat local settings and return the original mapping."""
    if "tls_enabled" in config or "allowed_origins" in config:
        validate_production_config(config)
        return config
    tls = config.get("tls", {})
    origins = config.get("origin_allowlist", config.get("allowed_origins"))
    rate = config.get("rate_limit", {})
    limits = config.get("request_limits", {})
    if not isinstance(tls, Mapping) or not isinstance(rate, Mapping) or not isinstance(limits, Mapping):
        raise ConfigurationError("operational sections must be objects")
    tls_enabled = tls.get("enabled", config.get("tls_enabled", False))
    if not isinstance(tls_enabled, bool):
        raise ConfigurationError("tls.enabled must be a boolean")
    if tls_enabled and any(not isinstance(tls.get(k, config.get(k)), str) or not tls.get(k, config.get(k)).strip() for k in ("cert_file", "key_file")):
        raise ConfigurationError("TLS certificate and key are required")
    if origins is None or isinstance(origins, str) or not isinstance(origins, (list, tuple, set)) or not origins:
        raise ConfigurationError("origin_allowlist is required")
    rpm = rate.get("requests_per_minute", config.get("requests_per_minute"))
    body = limits.get("max_body_bytes", config.get("max_request_bytes"))
    timeout = limits.get("timeout_seconds", config.get("request_timeout_seconds"))
    if isinstance(rpm, bool) or not isinstance(rpm, int) or rpm < 1:
        raise ConfigurationError("rate limit must be positive")
    if isinstance(body, bool) or not isinstance(body, int) or body < 1:
        raise ConfigurationError("request size limit must be positive")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigurationError("request timeout must be positive")
    return config


def check_config(config: Mapping[str, Any]) -> bool:
    validate_config(config)
    return True


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_sqlite(source: str | Path, destination: str | Path) -> dict[str, Any]:
    source, destination = Path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(source)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_db = sqlite3.connect(str(source))
    target_db = sqlite3.connect(str(destination))
    try:
        source_db.backup(target_db)
        target_db.commit()
    finally:
        target_db.close()
        source_db.close()
    return {"path": str(destination), "sha256": sha256_file(destination), "size": destination.stat().st_size}


def restore_sqlite(backup: str | Path, destination: str | Path) -> dict[str, Any]:
    backup, destination = Path(backup), Path(destination)
    if not backup.is_file():
        raise FileNotFoundError(backup)
    if destination.exists():
        if destination.is_dir() or destination.stat().st_size > 0:
            raise FileExistsError(destination)
        destination.unlink()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_db = sqlite3.connect(str(backup))
    target_db = sqlite3.connect(str(destination))
    try:
        source_db.backup(target_db)
        target_db.commit()
    finally:
        target_db.close()
        source_db.close()
    return {"path": str(destination), "sha256": sha256_file(destination), "size": destination.stat().st_size}


backup_database = backup_sqlite
restore_database = restore_sqlite
file_sha256 = sha256_file
