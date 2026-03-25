"""Configuration loading for the live-only KIS CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class ConfigurationError(ValueError):
    """Raised when required runtime configuration is missing or invalid."""


@dataclass(frozen=True)
class KisConfig:
    """Runtime configuration for KIS live trading."""

    app_key: str
    app_secret: str
    account_number: str
    account_product_code: str
    hts_id: str | None = None
    base_url: str = "https://openapi.koreainvestment.com:9443"
    ws_url: str = "ws://ops.koreainvestment.com:21000"
    is_paper: bool = False
    data_dir: Path = Path("data")
    timeout_seconds: float = 10.0

    @property
    def account_no(self) -> str:
        return f"{self.account_number}-{self.account_product_code}"


def _normalize_account_no(raw: str | None) -> tuple[str, str]:
    if raw is None or not raw.strip():
        raise ConfigurationError("KIS_ACCOUNT_NO is required")

    cleaned = raw.strip().replace("-", "")
    if len(cleaned) != 10 or not cleaned.isdigit():
        raise ConfigurationError(
            "KIS_ACCOUNT_NO must be 10 digits in the form 12345678-01 or 1234567801",
        )
    return cleaned[:8], cleaned[8:]


def _get_required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigurationError(
            f"missing required environment variable: {name}. "
            "Copy .env.example to .env and fill the live KIS values.",
        )
    return value


def load_config(env_path: Path | None = None) -> KisConfig:
    """Load live-trading configuration from `.env` and the environment."""

    if env_path is None:
        env_path = Path(".env")
    load_dotenv(env_path, override=False)

    is_virtual_raw = os.getenv("KIS_IS_VIRTUAL", "false").strip().lower()
    is_virtual = is_virtual_raw in {"1", "true", "yes", "on"}
    if is_virtual:
        raise ConfigurationError(
            "mock trading is out of scope. Set KIS_IS_VIRTUAL=false and use live credentials.",
        )

    account_number, account_product_code = _normalize_account_no(os.getenv("KIS_ACCOUNT_NO"))
    hts_id = os.getenv("KIS_HTS_ID", "").strip() or None

    return KisConfig(
        app_key=_get_required_env("KIS_APP_KEY"),
        app_secret=_get_required_env("KIS_APP_SECRET"),
        account_number=account_number,
        account_product_code=account_product_code,
        hts_id=hts_id,
        is_paper=False,
    )
