from __future__ import annotations
from gitbi.llm.client import LLMClient, Usage
from gitbi.llm.prompts import EXTRACT_SYSTEM
from gitbi.models import CommitMeta, ExtractResponse

_TOOL_SCHEMA = {
    "type": "object",
    "properties": {
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string"},
                    "subsystem": {"type": ["string", "null"]},
                    "summary": {"type": "string"},
                    "detail": {"type": ["string", "null"]},
                    "evidence_quote": {"type": ["string", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["kind", "summary"],
            },
        },
        "subsystem_updates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                },
                "required": ["name", "description"],
            },
        },
        "rolling_summary_delta": {"type": "string"},
    },
    "required": ["facts", "subsystem_updates", "rolling_summary_delta"],
}

class Extractor:
    def __init__(self, client: LLMClient, known_subsystems: list[dict], rolling_summary: str):
        self.client = client
        self.known_subsystems = known_subsystems
        self.rolling_summary = rolling_summary

    def _system(self) -> str:
        subs = "\n".join(f"- {s['name']}: {s['description']}" for s in self.known_subsystems)
        if not subs:
            subs = "(none yet)"
        return f"{EXTRACT_SYSTEM}\n\nKnown subsystems:\n{subs}"

    def extract(self, commit: CommitMeta, diff: str) -> tuple[ExtractResponse, Usage]:
        user = (
            f"COMMIT {commit.sha}\n"
            f"Author: {commit.author}\n"
            f"Message: {commit.message}\n"
            f"Files: {', '.join(commit.files) or '(none)'}\n\n"
            f"ROLLING SUMMARY SO FAR:\n{self.rolling_summary or '(empty)'}\n\n"
            f"DIFF:\n{diff}"
        )
        result = self.client.call_tool(
            system=self._system(),
            messages=[{"role": "user", "content": user}],
            tool_name="extract_facts",
            tool_schema=_TOOL_SCHEMA,
            cache_system=True,
        )
        return ExtractResponse.model_validate(result.arguments), result.usage
