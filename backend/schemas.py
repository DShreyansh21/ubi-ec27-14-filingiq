from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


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


class NoteOut(BaseModel):
    id: int
    title: str
    body: str
    status: str
    created_by: int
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


class ChatResponse(BaseModel):
    answer: str
    grounded: bool
    citations: list[Citation]


class PeerNoteRequest(BaseModel):
    ciks: list[int] = Field(min_length=2, max_length=10, description="Companies to compare")
    focus: str = Field(min_length=3, max_length=300, description="Topic to look for in the filings")
    years: int = Field(3, ge=1, le=5)


class TraceStep(BaseModel):
    step: int
    tool: str
    input: dict[str, Any]
    output: str
    status: Literal["ok", "error"]
    duration_ms: float


class PeerNoteResponse(BaseModel):
    note: NoteOut
    trace: list[TraceStep]


class AgentRunOut(BaseModel):
    note_id: int
    trace: list[TraceStep]
    created_at: datetime
