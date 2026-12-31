"""Pydantic models for the BE->AI FastAPI adapter contract v2.

Request/response bodies are snake_case; the pinned `bim` object keeps BE camelCase
(accepted via aliases as well as field names). Unknown fields are ignored.
"""
from __future__ import annotations

from typing import Any, Literal, NamedTuple

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, SerializeAsAny, model_validator


class _Model(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class SourcePin(_Model):
    kind: Literal["KnowledgeSource", "LibraryVersion", "LearnPost", "TrainingSnapshot", "SessionResult"]
    document_id: str
    document_version: str
    title: str | None = None
    version_label: str | None = None
    content_hash: str | None = None
    source_uri: str | None = None
    content: dict | None = None
    content_omitted: bool = False


class WarmRequest(_Model):
    sources: list[SourcePin] = Field(min_length=1, max_length=100)


class BimFloor(_Model):
    id: str
    name: str
    elevation_meters: float = Field(default=0.0, alias="elevationMeters")
    ifc_global_id: str | None = Field(default=None, alias="ifcGlobalId")


class BimAnchorPin(_Model):
    ifc_global_id: str = Field(alias="ifcGlobalId")
    node_id: str | None = Field(default=None, alias="nodeId")
    floor_id: str = Field(alias="floorId")
    semantic_type: str = Field(alias="semanticType")


class QualityFlag(_Model):
    code: str
    severity: str
    message: str | None = None
    ifc_global_id: str | None = Field(default=None, alias="ifcGlobalId")


class RuntimePin(_Model):
    runtime_version: str | None = Field(default=None, alias="runtimeVersion")
    capabilities: list[Any] = Field(default_factory=list)
    capability_contracts: dict = Field(default_factory=dict, alias="capabilityContracts")


class BimGeometry(_Model):
    artifact_id: str = Field(alias="artifactId")
    sha256_hash: str = Field(alias="sha256Hash")
    schema_version: str = Field(alias="schemaVersion")


class InfraCapability(_Model):
    id: str
    version: str | None = None


class InfraPlacement(_Model):
    floor_id: str = Field(alias="floorId")
    position: dict | None = None


class InfraItem(_Model):
    """One fixed item of an Approved fire infrastructure (exit, assembly point, fixed equipment, water source)."""

    id: str | None = None
    kind: str
    label: str | None = None
    anchor_id: str | None = Field(default=None, alias="anchorId")
    capability: InfraCapability | None = None
    placement: InfraPlacement | None = None


class BimInfrastructure(_Model):
    """The locked fire infrastructure a situation is authored on (BE#213, BE#231): its items are not scenario objects."""

    id: str
    version: int | str | None = None
    items: list[InfraItem] = Field(default_factory=list)


class BimPin(_Model):
    revision_id: str = Field(alias="revisionId")
    geometry: BimGeometry
    floors: list[BimFloor]
    anchors: list[BimAnchorPin]
    quality_flags: list[QualityFlag] = Field(default_factory=list, alias="qualityFlags")
    runtime: RuntimePin | None = None
    # Present when the draft is a situation on a locked infrastructure; absent keeps the pre-PC06 behaviour.
    infrastructure: BimInfrastructure | None = None


class Limits(_Model):
    quota_unit: str
    max_units: int = Field(ge=1)


class InputText(_Model):
    text: str = Field(min_length=1)


class _Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Accounting(_Contract):
    version: int = Field(ge=1, le=1)
    model: str = Field(min_length=1, max_length=120)
    price_version: str = Field(min_length=1)
    input_rate: Decimal = Field(strict=False, ge=0, le=10**9)
    cached_rate: Decimal = Field(strict=False, ge=0, le=10**9)
    output_rate: Decimal = Field(strict=False, ge=0, le=10**9)
    max_calls: int = Field(ge=1, le=128)
    max_output_tokens: int = Field(gt=0, le=100_000_000)
    max_external_vnd: int = Field(ge=0)
    max_cost_vnd: int = Field(ge=0)


class PreviousAnswer(_Contract):
    question: str = Field(min_length=1, max_length=16000)
    answer: str = Field(min_length=1, max_length=16000)


class Supplement(_Contract):
    version: int = Field(ge=1, le=1)
    context: dict[str, Any] | None = None
    history: PreviousAnswer | None = None
    max_context_tokens: int | None = Field(default=None, ge=1, le=500)
    max_history_tokens: int | None = Field(default=None, ge=1, le=500)
    max_generation_calls: int = Field(ge=1, le=1)

    @model_validator(mode="after")
    def validate_scope(self):
        if not (self.context or self.history):
            raise ValueError("Empty supplement")
        for section, cap in ((self.context, self.max_context_tokens), (self.history, self.max_history_tokens)):
            if (section is None) != (cap is None):
                raise ValueError("Supply one limit for each section")
        if self.context is not None:
            allowed = {"source", "category", "floors", "building_version", "draft_etag", "plan",
                       "selected_changes", "revision_id", "approved_version", "approved_item_count"}
            if not self.context or self.context.keys() - allowed:
                raise ValueError("Invalid building facts")
            if self.history and "selected_changes" in self.context:
                raise ValueError("Unsaved changes cannot use history")
            for key, value in self.context.items():
                if key in ("plan", "selected_changes"):
                    fields = {"audience", "workingHours", "assumption.time", "assumption.location",
                              "assumption.cause", "assumption.peoplePresent"}
                    if not isinstance(value, dict) or value.keys() - fields or any(
                        not isinstance(item, (str, int)) for item in value.values()
                    ):
                        raise ValueError("Invalid plan fields")
                elif not isinstance(value, (str, int, float)):
                    raise ValueError("Invalid field shape")
        return self


class AdapterRequest(_Model):
    accounting: Accounting | None = None
    supplement: Supplement | None = None

    @model_validator(mode="after")
    def validate_extension(self):
        if self.accounting and self.limits.quota_unit != "tokens":
            raise ValueError("Accounting requires tokens")
        if self.supplement and (not self.accounting or self.audience != "organization" or not self.organization_id):
            raise ValueError("Supplements require a metered organization request")
        return self

    request_id: str
    audience: Literal["organization", "trainee"]
    operation: Literal["Answer", "ScenarioDraft", "TraineeAnswer"]
    response_type: Literal["KnowledgeAnswer", "ScenarioDraft"]
    organization_id: str | None = None
    input: InputText
    input_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    sources: list[SourcePin] = Field(default_factory=list)
    bim: BimPin | None = None
    learn_context: dict | None = None
    context: dict | None = None
    limits: Limits
    attempt: int = 1


class Citation(_Model):
    document_id: str
    document_version: str
    chunk_id: str
    excerpt_locator: str
    relevance: float = Field(ge=0, le=1)


class BimAnchor(_Model):
    ifc_global_id: str
    entity_type: str
    revision_id: str


class RuleResult(_Model):
    rule_id: str
    outcome: Literal["flag", "pass", "not_evaluable"]
    reason: str


class Usage(_Model):
    provider_units: int = Field(ge=0)
    input_tokens: int
    output_tokens: int
    model_version: str


class ProviderCall(_Contract):
    call_id: str = Field(min_length=1, max_length=120)
    model: str
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int
    system_retry: bool = False
    external_vnd: int = 0


class MeteredUsage(Usage):
    accounting_version: Literal[1] = 1
    calls: list[ProviderCall]
    context_tokens: int
    history_tokens: int
    history_pairs: int


class ScenarioDraftOut(_Model):
    state: dict
    notes: str


class AdapterResponse(_Model):
    request_id: str
    response_type: Literal["KnowledgeAnswer", "ScenarioDraft"]
    status: Literal["Answered", "NeedsUserEdit", "InsufficientEvidence", "RejectedBySafetyGate"]
    recommendation: str
    scenario_draft: ScenarioDraftOut | None = None
    bim_anchors: list[BimAnchor] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    rule_results: list[RuleResult] = Field(default_factory=list)
    confidence: Literal["low", "medium", "high"]
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    usage: SerializeAsAny[Usage]


class RouteSpec(NamedTuple):
    audience: str
    operation: str
    response_type: str
    requires_bim: bool
    organization_id_null: bool


ROUTES: dict[str, RouteSpec] = {
    "organization/answer": RouteSpec("organization", "Answer", "KnowledgeAnswer", False, False),
    "organization/scenario-draft": RouteSpec("organization", "ScenarioDraft", "ScenarioDraft", True, False),
    "trainee/answer": RouteSpec("trainee", "TraineeAnswer", "KnowledgeAnswer", False, True),
}
