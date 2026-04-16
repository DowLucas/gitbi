import pytest
from pydantic import ValidationError
from gitbi.models import (
    FactKind, ExtractedFact, SubsystemUpdate,
    ExtractResponse, RollupKind,
)

def test_factkind_values():
    assert "capability_added" in {k.value for k in FactKind}

def test_extractedfact_requires_summary():
    with pytest.raises(ValidationError):
        ExtractedFact(kind=FactKind.BUGFIX, summary="")

def test_extractresponse_roundtrip():
    payload = {
        "facts": [
            {"kind": "capability_added", "subsystem": "auth",
             "summary": "Add OAuth login", "confidence": 0.9}
        ],
        "subsystem_updates": [
            {"name": "auth", "description": "User authentication"}
        ],
        "rolling_summary_delta": "OAuth added to auth.",
    }
    resp = ExtractResponse.model_validate(payload)
    assert resp.facts[0].kind is FactKind.CAPABILITY_ADDED
    assert resp.subsystem_updates[0].name == "auth"

def test_rollupkind_subsystem_format():
    assert RollupKind.validate_label("subsystem:auth") == "subsystem:auth"
    with pytest.raises(ValueError):
        RollupKind.validate_label("nonsense")
