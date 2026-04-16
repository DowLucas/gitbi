from dataclasses import dataclass, field

from gitbi.llm.providers.google import GoogleProvider, _to_gemini_schema


def test_to_gemini_schema_converts_nullable_union():
    src = {
        "type": "object",
        "properties": {
            "subsystem": {"type": ["string", "null"]},
            "confidence": {"type": "number"},
            "facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"detail": {"type": ["string", "null"]}},
                },
            },
        },
        "required": ["facts"],
    }
    out = _to_gemini_schema(src)
    assert out["type"] == "OBJECT"
    assert out["properties"]["subsystem"] == {"type": "STRING", "nullable": True}
    assert out["properties"]["confidence"] == {"type": "NUMBER"}
    assert out["properties"]["facts"]["type"] == "ARRAY"
    assert out["properties"]["facts"]["items"]["properties"]["detail"] == {
        "type": "STRING", "nullable": True,
    }
    assert out["required"] == ["facts"]


@dataclass
class _FakeFn:
    name: str = ""
    args: dict = field(default_factory=dict)


@dataclass
class _FakePart:
    function_call: _FakeFn | None = None


@dataclass
class _FakeContent:
    parts: list = field(default_factory=list)


@dataclass
class _FakeCand:
    content: _FakeContent = field(default_factory=_FakeContent)


@dataclass
class _FakeUsage:
    prompt_token_count: int = 120
    candidates_token_count: int = 40
    cached_content_token_count: int = 0


@dataclass
class _FakeResp:
    candidates: list = field(default_factory=list)
    usage_metadata: _FakeUsage = field(default_factory=_FakeUsage)


class _FakeModels:
    def __init__(self, outer):
        self.outer = outer

    def generate_content(self, *, model, contents, config):
        self.outer.last_call = {"model": model, "contents": contents, "config": config}
        args = self.outer.response_args
        return _FakeResp(candidates=[
            _FakeCand(content=_FakeContent(parts=[
                _FakePart(function_call=_FakeFn(name=self.outer.tool_name, args=args))
            ]))
        ])


class _FakeClient:
    def __init__(self, tool_name: str, response_args: dict):
        self.tool_name = tool_name
        self.response_args = response_args
        self.last_call = None
        self.models = _FakeModels(self)


def test_google_provider_parses_function_call():
    fake = _FakeClient(
        tool_name="extract_facts",
        response_args={"facts": [{"kind": "bugfix", "summary": "x"}]},
    )
    prov = GoogleProvider(client=fake)
    res = prov.call_tool(
        model="gemini-2.5-flash",
        system="sys",
        messages=[{"role": "user", "content": "hi"}],
        tool_name="extract_facts",
        tool_schema={"type": "object"},
        cache_system=True,
        max_tokens=1000,
    )
    assert res.arguments == {"facts": [{"kind": "bugfix", "summary": "x"}]}
    assert res.model == "gemini-2.5-flash"
    assert res.usage.input_tokens == 120
    assert res.usage.output_tokens == 40
    assert res.usage.cache_read_input_tokens == 0
