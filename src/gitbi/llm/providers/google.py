from __future__ import annotations

import os
from typing import Any

from gitbi.llm.providers.base import ToolCallResult, Usage

_TYPE_MAP = {
    "string": "STRING", "number": "NUMBER", "integer": "INTEGER",
    "boolean": "BOOLEAN", "array": "ARRAY", "object": "OBJECT", "null": "NULL",
}


def _to_gemini_schema(node: Any) -> Any:
    """Convert JSON-Schema-ish dicts into Gemini's OpenAPI 3.0 schema subset.

    - type: ["X", "null"] → type: "X_UPPER", nullable: True
    - type: "x" → type: "X_UPPER"
    - recurses into properties and items
    """
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {}
    for k, v in node.items():
        if k == "type":
            if isinstance(v, list):
                non_null = [t for t in v if t != "null"]
                has_null = "null" in v
                primary = non_null[0] if non_null else "null"
                out["type"] = _TYPE_MAP.get(primary, primary.upper())
                if has_null and non_null:
                    out["nullable"] = True
            else:
                out["type"] = _TYPE_MAP.get(v, v.upper() if isinstance(v, str) else v)
        elif k == "properties" and isinstance(v, dict):
            out["properties"] = {pk: _to_gemini_schema(pv) for pk, pv in v.items()}
        elif k == "items":
            out["items"] = _to_gemini_schema(v)
        else:
            out[k] = v
    return out


class GoogleProvider:
    """Gemini provider via google-genai.

    Gemini supports function calling for structured output. We declare a single
    function with the caller's JSON schema and force the model to call it.

    Prompt caching: Gemini has implicit context caching automatically; we don't
    inject cache_control headers. The `cache_system` arg is accepted and ignored.
    """

    name = "google"

    def __init__(self, client: Any | None = None):
        if client is None:
            from google import genai
            api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "GEMINI_API_KEY or GOOGLE_API_KEY must be set for GoogleProvider"
                )
            client = genai.Client(api_key=api_key)
        self._client = client

    def call_tool(self, *, model, system, messages, tool_name, tool_schema,
                  cache_system, max_tokens) -> ToolCallResult:
        # Build function declaration from tool schema.
        # Gemini's FunctionDeclaration accepts a parameters schema.
        from google.genai import types

        fn_decl = types.FunctionDeclaration(
            name=tool_name,
            description="Structured output",
            parameters=_to_gemini_schema(tool_schema),
        )
        tool = types.Tool(function_declarations=[fn_decl])

        # Combine messages into a single contents list; prepend system as the first
        # user turn (Gemini doesn't have a dedicated "system" role in the same way;
        # system_instruction in config handles it).
        contents = []
        for m in messages:
            role = "user" if m["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))

        cfg = types.GenerateContentConfig(
            system_instruction=system,
            tools=[tool],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode="ANY", allowed_function_names=[tool_name],
                )
            ),
            max_output_tokens=max_tokens,
        )

        resp = self._client.models.generate_content(
            model=model, contents=contents, config=cfg,
        )

        # Extract function call from the response
        finish_reasons: list[str] = []
        text_fragments: list[str] = []
        for cand in resp.candidates or []:
            fr = getattr(cand, "finish_reason", None)
            if fr is not None:
                finish_reasons.append(str(fr))
            parts = getattr(cand.content, "parts", None) or []
            for part in parts:
                fc = getattr(part, "function_call", None)
                if fc and fc.name == tool_name:
                    args = dict(fc.args) if fc.args else {}
                    usage_md = getattr(resp, "usage_metadata", None)
                    return ToolCallResult(
                        arguments=args,
                        usage=Usage(
                            input_tokens=getattr(usage_md, "prompt_token_count", 0) or 0,
                            output_tokens=getattr(usage_md, "candidates_token_count", 0) or 0,
                            cache_creation_input_tokens=0,
                            cache_read_input_tokens=(
                                getattr(usage_md, "cached_content_token_count", 0) or 0
                            ),
                        ),
                        model=model,
                    )
                text = getattr(part, "text", None)
                if text:
                    text_fragments.append(text)

        usage_md = getattr(resp, "usage_metadata", None)
        out_tokens = getattr(usage_md, "candidates_token_count", 0) or 0
        detail = (
            f"finish_reason={finish_reasons or '?'}, "
            f"output_tokens={out_tokens}/{max_tokens}"
        )
        if text_fragments:
            preview = " ".join(text_fragments)[:200]
            detail += f", text_preview={preview!r}"
        raise RuntimeError(
            f"google model did not call the required tool ({detail}). "
            "If finish_reason is MAX_TOKENS, raise max_tokens or shorten the prompt."
        )
