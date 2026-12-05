import json
from pathlib import Path

from app.a2a_messages import a2a_message

ROOT = Path(__file__).resolve().parents[2]


def test_models_match_the_contract() -> None:
    contract = json.loads((ROOT / "contracts" / "a2a.schema.json").read_text(encoding="utf-8"))
    assert a2a_message.json_schema() == contract, "Regenerate: cd agent2 && UPDATE_CONTRACTS=1 uv run pytest"


def test_both_services_use_the_same_messages() -> None:
    ours = (ROOT / "backend" / "app" / "a2a_messages.py").read_bytes()
    assert ours == (ROOT / "agent2" / "app" / "a2a_messages.py").read_bytes(), "Copy one a2a_messages.py to the other"
