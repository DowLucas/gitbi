from gitbi.llm.providers.anthropic import AnthropicProvider
from tests.fixtures.fake_anthropic import FakeAnthropic

def test_anthropic_provider_parses_tool_use():
    fake = FakeAnthropic(tool_responses=[{"facts": []}])
    prov = AnthropicProvider(client=fake)
    res = prov.call_tool(
        model="claude-sonnet-4-6", system="sys",
        messages=[{"role": "user", "content": "hi"}],
        tool_name="extract_facts", tool_schema={"type": "object"},
        cache_system=True, max_tokens=2000,
    )
    assert res.arguments == {"facts": []}
    assert fake.last_call["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert fake.last_call["tool_choice"] == {"type": "tool", "name": "extract_facts"}
