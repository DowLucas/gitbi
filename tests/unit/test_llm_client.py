import pytest
from gitbi.llm.client import LLMClient, ToolCallResult
from tests.fixtures.fake_provider import FakeProvider

def test_calltool_delegates_and_returns_parsed():
    fp = FakeProvider(tool_responses=[{"hello": "world"}])
    client = LLMClient(provider=fp, model="m", backoff_base=0)
    res = client.call_tool(system="sys", messages=[{"role":"user","content":"hi"}],
                           tool_name="t", tool_schema={"type":"object"},
                           cache_system=True)
    assert isinstance(res, ToolCallResult)
    assert res.arguments == {"hello": "world"}
    assert fp.last_call["cache_system"] is True

def test_calltool_retries_then_raises():
    class Boom:
        name = "boom"
        calls = 0
        def call_tool(self, **_):
            Boom.calls += 1
            raise RuntimeError("nope")
    c = LLMClient(provider=Boom(), model="m", max_retries=3, backoff_base=0)
    with pytest.raises(RuntimeError):
        c.call_tool(system="s", messages=[], tool_name="t", tool_schema={}, cache_system=False)
    assert Boom.calls == 3
