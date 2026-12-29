from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    username: str
    role: str


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1)


class ErrorOut(BaseModel):
    """Every error of this API has this shape."""

    error: str = Field(description="Short code, for example not_found")
    message: str = Field(description="Text for the user")
    request_id: str = Field(description="Find the matching log lines with this ID")
    details: list[str] = Field(default_factory=list, description="One entry per invalid field")


class MessageOut(BaseModel):
    message: str


class HealthOut(BaseModel):
    status: str


class DbHealthOut(BaseModel):
    database: str


class NoteOut(BaseModel):
    id: int
    title: str
    body: str
    status: str
    created_by: int
    author: str
    by_agent: bool
    created_at: datetime


class NotePage(BaseModel):
    items: list[NoteOut]
    total: int
    limit: int
    offset: int


class AuditOut(BaseModel):
    action: str
    username: str
    old_status: str | None
    new_status: str | None
    created_at: datetime


class CompanyOut(BaseModel):
    cik: int
    ticker: str | None
    name: str | None


class RatioOut(BaseModel):
    fy: int
    net_margin: float | None
    debt_to_equity: float | None
    revenue_growth: float | None


class CompanyRatios(CompanyOut):
    ratios: list[RatioOut]


class RatioHistoryRow(RatioOut):
    cik: int


class PeerRow(CompanyOut):
    fy: int
    net_margin: float | None
    debt_to_equity: float | None
    revenue_growth: float | None
    net_margin_rank: int
    growth_rank: int
    leverage_rank: int


class QualityCheckOut(BaseModel):
    check_name: str
    passed: bool
    details: str | None
    run_at: datetime


class RatioDefinition(BaseModel):
    key: str
    name: str
    formula: str
    meaning: str
    better: Literal["higher", "lower"]


class ConceptMapping(BaseModel):
    concept: str
    source_tag: str
    derived: bool
    companies: list[str]
    facts: int


class FactOut(BaseModel):
    concept: str
    fy: int
    value: float
    unit: str
    source_tag: str | None
    accession_number: str | None


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    ciks: list[int] | None = None
    sections: list[Literal["1A", "7"]] | None = None
    top_k: int = Field(3, ge=1, le=10)


class Citation(BaseModel):
    source_id: int
    ticker: str
    cik: int
    fiscal_year: int
    section: str
    accession_number: str
    chunk_index: int
    score: float
    url: str
    snippet: str
    passage: str


class Quote(BaseModel):
    source_id: int
    text: str


class ChatResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[Citation]
    quotes: list[Quote] = []  # best matching lines of the filings, word for word
    mode: Literal["llm", "search"] = "llm"


class PeerNoteRequest(BaseModel):
    ciks: list[int] = Field(min_length=2, max_length=10, description="Companies to compare")
    focus: str = Field(min_length=3, max_length=300, description="What the note should be about")
    years: int = Field(3, ge=1, le=5)

    @field_validator("ciks")
    @classmethod
    def different_companies(cls, ciks: list[int]) -> list[int]:
        if len(set(ciks)) != len(ciks):
            raise ValueError("Choose each company only once")
        return ciks


class TraceStep(BaseModel):
    step: int
    tool: str
    input: dict[str, Any]
    output: str
    status: Literal["ok", "error"]
    chosen_by: Literal["model", "fallback"] | None = None
    reason: str | None = None
    duration_ms: float


class PeerNoteResponse(BaseModel):
    note: NoteOut
    trace: list[TraceStep]


class FailedRunOut(BaseModel):
    run_id: int
    trace: list[TraceStep]
    created_at: datetime


class AgentRunOut(BaseModel):
    note_id: int
    trace: list[TraceStep]
    created_at: datetime
