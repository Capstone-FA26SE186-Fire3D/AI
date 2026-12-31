"""Opt-in BE accounting and organization supplement v1. Reject unknown nested fields."""
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Positive = Annotated[int, Field(gt=0, le=100_000_000)]
Price = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]
Label = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00-\x1f\x7f]+$")]
One = Annotated[int, Field(ge=1, le=1)]
Cap = Annotated[int, Field(ge=1, le=500)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Accounting(Contract):
    version: One
    model: Label
    price_version: Label
    max_calls: int = Field(ge=1, le=128)
    max_output_tokens: Positive
    max_external_vnd: Price
    max_cost_vnd: int = Field(gt=0)
    input_rate: Price
    cached_rate: Price
    output_rate: Price

    @model_validator(mode="before")
    @classmethod
    def prices(cls, value):
        if not isinstance(value, dict):
            return value
        result = dict(value)
        for key in ("input_rate", "cached_rate", "output_rate", "max_external_vnd"):
            if type(result.get(key)) in (float, int):
                result[key] = Decimal(str(result[key]))
        return result


class Plan(Contract):
    audience: Literal["Evacuee", "Communications", "EvacuationGuide", "FirstResponse"] | None = None
    working_hours: Literal["InHours", "OffHours"] | None = Field(None, alias="workingHours")
    time: str | None = Field(None, alias="assumption.time", max_length=100)
    location: str | None = Field(None, alias="assumption.location", max_length=500)
    cause: str | None = Field(None, alias="assumption.cause", max_length=500)
    people: int | None = Field(None, alias="assumption.peoplePresent", ge=0, le=100_000)


class BuildingFacts(Contract):
    source: Literal["declared"]
    category: Label
    floors: Positive | None = None
    building_version: float
    draft_etag: str | None = Field(None, min_length=1, max_length=256)
    plan: Plan | None = None
    selected_changes: Plan | None = None
    revision_id: Label | None = None
    approved_version: Positive | None = None
    approved_item_count: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def check_changes(self):
        if self.selected_changes is None:
            return self
        values = self.selected_changes.model_dump(by_alias=True, exclude_unset=True)
        if self.plan is None or not self.draft_etag or not values or None in values.values():
            raise ValueError("Changes require a saved draft and explicit values")
        for field, value in values.items():
            if isinstance(value, str):
                limit = 100 if field == "assumption.time" else 500
                if (not value.strip() or len(value.encode("utf-16-le")) > 2 * limit
                        or re.search(r"[\x00-\x1f\x7f-\x9f]|<(?=\s*[a-zA-Z/!?])", value)):
                    raise ValueError("Selected text must be plain, non-empty and within the field limit")
        return self


class History(Contract):
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)


class Supplement(Contract):
    version: One
    max_generation_calls: One
    context: BuildingFacts | None = None
    history: History | None = None
    max_context_tokens: Cap | None = None
    max_history_tokens: Cap | None = None

    @model_validator(mode="after")
    def check_scope(self):
        if self.context is None and self.history is None:
            raise ValueError("Missing supplement data")
        if (self.context is None) != (self.max_context_tokens is None) or (
            (self.history is None) != (self.max_history_tokens is None)
        ):
            raise ValueError("Each part requires its own token cap")
        if self.context and self.context.selected_changes and self.history:
            raise ValueError("History cannot be used with overrides")
        return self


class Call(Contract):
    call_id: Label
    model: Label
    input_tokens: Positive
    output_tokens: int = Field(ge=0, le=100_000_000)
    cached_input_tokens: int = Field(ge=0, le=100_000_000)
    system_retry: Literal[False] = False
    external_vnd: Literal[0] = 0
