from gitbi.llm.client import LLMClient, ToolCallResult
from tests.fixtures.fake_anthropic import FakeAnthropic

def test_tool_call_returns_parsed_args():
    fake = FakeAnthropic(tool_responses=[{"facts": [], "subsystem_updates": [], "rolling_summary_delta": ""}])
    client = LLMClient(anthropic=fake, model="claude-sonnet-4-6")
    res = client.call_tool(
        system="sys",
        messages=[{"role": "user", "content": "hi"}],
        tool_name="extract_facts",
        tool_schema={"type": "object"},
        cache_system=True,
    )
    assert isinstance(res, ToolCallResult)
    assert res.arguments == {"facts": [], "subsystem_updates": [], "rolling_summary_delta": ""}
    assert res.usage.input_tokens >= 0
    assert fake.last_call["system"][0]["cache_control"] == {"type": "ephemeral"}
