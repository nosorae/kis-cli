"""Shared pytest fixtures."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from click.testing import CliRunner

from kis_cli.config import KisConfig

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def config(tmp_path: Path) -> KisConfig:
    return KisConfig(
        app_key="test-app-key",
        app_secret="test-app-secret",
        account_number="12345678",
        account_product_code="01",
        hts_id="test-hts-id",
        data_dir=tmp_path / "data",
    )


@pytest.fixture
def mock_auth() -> MagicMock:
    auth = MagicMock()
    auth.get_token.return_value = "test-access-token"
    return auth
