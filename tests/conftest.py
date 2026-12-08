from pathlib import Path

import pytest

from safe_mcp_opcua.policy import Policy

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def policy() -> Policy:
    return Policy.load(ROOT / "policies" / "default.yaml")
