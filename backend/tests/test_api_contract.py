import json
import os
from pathlib import Path

import pytest
from httpx import AsyncClient

from app.main import app

CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "openapi.json"


def test_the_api_matches_the_contract() -> None:
    """The frontend's types and mocks follow contracts/openapi.json; a changed endpoint must change it too."""
    spec = app.openapi()
    if os.environ.get("UPDATE_CONTRACTS") == "1":
        CONTRACT.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    assert json.loads(CONTRACT.read_text(encoding="utf-8")) == spec, (
        "API changed: regenerate with UPDATE_CONTRACTS=1 uv run pytest tests/test_api_contract.py"
    )


@pytest.mark.parametrize(
    ("method", "path"), [("POST", "/api/bookings/1/decline"), ("GET", "/api/slots?start=2026-12-07&end=2026-12-08")]
)
async def test_an_endpoint_not_built_yet_says_so(client: AsyncClient, method: str, path: str) -> None:
    response = await client.request(method, path)

    assert response.status_code == 501
    assert response.json()["detail"].startswith("Not built yet")
