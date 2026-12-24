from datetime import datetime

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