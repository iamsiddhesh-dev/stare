"""Request bodies, as frontend/src/api/types.ts declares them."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FACTS_LIMIT = 16_000
Pack = Literal["echr", "in-bns"]
Status = Literal["Intake", "Drafting application", "Filed", "Awaiting judgment"]


class Body(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class AnalyzeRequest(Body):
    facts: str = Field(min_length=1, max_length=FACTS_LIMIT)
    date: date
    pack: Pack = "echr"
    mode: Literal["full", "graph_only"] = "full"


class VerifyRequest(Body):
    provision_id: str = Field(min_length=1, max_length=8)
    decision: Literal["verified", "kept", "removed"]
    reason: str | None = Field(default=None, max_length=1000)
    by: str = Field(min_length=1, max_length=80)


class NewMatter(Body):
    title: str = Field(min_length=1, max_length=200)
    facts: str = Field(min_length=1, max_length=FACTS_LIMIT)
    relevant_date: date
    pack: Pack = "echr"
    run_id: str | None = Field(default=None, max_length=64)


class MatterPatch(Body):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: Status | None = None
    assignee: str | None = Field(default=None, min_length=1, max_length=80)
    next_hearing: date | None = None


class NewNote(Body):
    by: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=4000)
