from gitbi.llm.client import LLMClient
from gitbi.llm.extractor import Extractor
from gitbi.models import CommitMeta, FactKind
from tests.fixtures.fake_anthropic import FakeAnthropic

def test_extractor_parses_structured_response():
    fake = FakeAnthropic(tool_responses=[{
        "facts": [
            {"kind": "capability_added", "subsystem": "auth",
             "summary": "Adds OAuth login via Google",
             "evidence_quote": "def oauth_google", "confidence": 0.9},
        ],
        "subsystem_updates": [
            {"name": "auth", "description": "User authentication"},
        ],
        "rolling_summary_delta": "OAuth login available.",
    }])
    client = LLMClient(anthropic=fake, model="claude-sonnet-4-6", backoff_base=0)
    ex = Extractor(client=client, known_subsystems=[], rolling_summary="")
    c = CommitMeta(sha="a"*40, parent_sha=None, author="x", ts=1,
                   message="Add OAuth", files=["auth.py"])
    resp, usage = ex.extract(commit=c, diff="+def oauth_google(): pass")
    assert resp.facts[0].kind is FactKind.CAPABILITY_ADDED
    assert resp.rolling_summary_delta == "OAuth login available."
    assert usage.input_tokens >= 0
