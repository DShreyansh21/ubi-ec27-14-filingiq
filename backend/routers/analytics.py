from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.deps import get_current_user
from backend.schemas import CompanyOut, CompanyRatios, PeerRow, QualityCheckOut
from backend.services import ratios_service

router = APIRouter(tags=["analytics"], dependencies=[Depends(get_current_user)])


@router.get("/companies", response_model=list[CompanyOut])
def list_companies():
    return ratios_service.list_companies()


@router.get("/companies/{cik}/ratios", response_model=CompanyRatios)
def company_ratios(cik: int):
    return ratios_service.get_company_ratios(cik)


@router.get("/peers/compare", response_model=list[PeerRow])
def peers_compare(
    ciks: str | None = Query(None, description="Comma-separated CIKs, e.g. 320193,789019"),
):
    cik_list = None
    if ciks:
        try:
            cik_list = [int(c) for c in ciks.split(",") if c.strip()]
        except ValueError:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "ciks must be comma-separated numbers")
    return ratios_service.compare_peers(cik_list)


@router.get("/data-quality", response_model=list[QualityCheckOut])
def data_quality():
    return ratios_service.latest_quality_checks()