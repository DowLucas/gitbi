from __future__ import annotations
from enum import Enum
from pydantic import BaseModel, Field, field_validator

class FactKind(str, Enum):
    CAPABILITY_ADDED = "capability_added"
    CAPABILITY_CHANGED = "capability_changed"
    CAPABILITY_REMOVED = "capability_removed"
    ARCHITECTURAL_DECISION = "architectural_decision"
    DATA_MODEL_CHANGE = "data_model_change"
    EXTERNAL_INTEGRATION = "external_integration"
    BUGFIX = "bugfix"
    REFACTOR = "refactor"
    OPS = "ops"

class ExtractedFact(BaseModel):
    kind: FactKind
    subsystem: str | None = None
    summary: str = Field(min_length=1, max_length=400)
    detail: str | None = None
    evidence_quote: str | None = None
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)

class SubsystemUpdate(BaseModel):
    name: str = Field(min_length=1)
    description: str

class ExtractResponse(BaseModel):
    facts: list[ExtractedFact] = Field(default_factory=list)
    subsystem_updates: list[SubsystemUpdate] = Field(default_factory=list)
    rolling_summary_delta: str = ""

class CommitMeta(BaseModel):
    sha: str
    parent_sha: str | None
    author: str
    ts: int
    message: str
    files: list[str]

class RollupKind:
    STATIC = {"capabilities", "architecture", "changelog"}

    @classmethod
    def validate_label(cls, label: str) -> str:
        if label in cls.STATIC:
            return label
        if label.startswith("subsystem:") and len(label) > len("subsystem:"):
            return label
        raise ValueError(f"Invalid rollup kind: {label}")
