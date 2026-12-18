"""Versioned case observations; recording a source never verifies its truth."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class FactSource(str, Enum):
    USER_REPORTED = "user_reported"
    DOCUMENT_OBSERVED = "document_observed"
    AUTHORITY_REPORTED = "authority_reported"
    FORMAL_RECORD = "formal_record"
    INFERENCE = "inference"


class FactObservation(BaseModel):
    """One attributed statement, not an adjudicated fact or verified claim."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1, max_length=4000)
    source: FactSource
    locator: str = Field(min_length=1, max_length=1000)
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    supersedes: tuple[int, ...] = ()
    correction_reason: str = Field(default="", max_length=1000)

    @field_validator("key", "value", "locator")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("observation fields cannot be blank")
        return value.strip()

    @model_validator(mode="after")
    def validate_correction(self) -> "FactObservation":
        if self.supersedes and not self.correction_reason.strip():
            raise ValueError("explicit corrections require a reason")
        if len(set(self.supersedes)) != len(self.supersedes):
            raise ValueError("duplicate superseded revision")
        return self


class CaseFactState(BaseModel):
    """Append-only observation history. Revisions are one-based event indexes.

    Conflicting active values remain visible until explicitly corrected. No
    source label, agreement, correction or recency upgrades a claim to VERIFIED.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    observations: tuple[FactObservation, ...] = ()

    @property
    def revision(self) -> int:
        return len(self.observations)

    def active(self) -> dict[int, FactObservation]:
        result: dict[int, FactObservation] = {}
        for revision, observation in enumerate(self.observations, 1):
            for old in observation.supersedes:
                if old not in result or result[old].key != observation.key:
                    raise ValueError("correction must reference an active revision of the same fact")
                del result[old]
            result[revision] = observation
        return result

    @model_validator(mode="after")
    def validate_history(self) -> "CaseFactState":
        self.active()
        return self

    def append(self, observation: FactObservation) -> "CaseFactState":
        return CaseFactState(observations=(*self.observations, observation))

    def conflicts(self) -> tuple[str, ...]:
        values: dict[str, set[str]] = {}
        for observation in self.active().values():
            values.setdefault(observation.key, set()).add(observation.value)
        return tuple(sorted(key for key, alternatives in values.items() if len(alternatives) > 1))


__all__ = ["CaseFactState", "FactObservation", "FactSource"]
