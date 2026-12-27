from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from backend.deps import get_current_user
from backend.schemas import (
    CompanyOut,
    CompanyRatios,
    ConceptMapping,
    FactOut,
    PeerRow,
    QualityCheckOut,
    RatioDefinition,
    RatioHistoryRow,
)
from backend.services import ratios_service

router = APIRouter(tags=["analytics"], dependencies=[Depends(get_current_user)])


def parse_ciks(ciks: str | None) -> list[int] | None:
    if not ciks:
        return None
    try:
        return [int(c) for c in ciks.split(",") if c.strip()]
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "ciks must be comma-separated numbers")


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
    return ratios_service.compare_peers(parse_ciks(ciks))


@router.get("/data-quality", response_model=list[QualityCheckOut])
def data_quality():
    return ratios_service.latest_quality_checks()


@router.get("/companies/{cik}/facts", response_model=list[FactOut])
def company_facts(cik: int):
    """Yearly SEC facts behind the ratios, with the source tag and filing of each value."""
    return ratios_service.get_company_facts(cik)


@router.get("/ratios", response_model=list[RatioHistoryRow])
def ratio_history():
    """All ratio years of all companies."""
    return ratios_service.ratio_history()


@router.get("/ratios/definitions", response_model=list[RatioDefinition])
def ratio_definitions():
    return ratios_service.RATIO_DEFINITIONS


@router.get(
    "/ratios/export",
    response_class=Response,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}, "description": "CSV file"}},
)
def export_ratios(ciks: str | None = Query(None, description="Comma-separated CIKs")):
    """All ratio years as a CSV download."""
    return Response(
        ratios_service.ratios_csv(parse_ciks(ciks)),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="filingiq_ratios.csv"'},
    )


@router.get("/concepts/mapping", response_model=list[ConceptMapping])
def concept_mapping():
    return ratios_service.concept_mapping()
