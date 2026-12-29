from fastapi import APIRouter, Depends, Query, status

from ai import agent_service
from backend.deps import get_current_user, require_role
from backend.schemas import AgentRunOut, FailedRunOut, PeerNoteRequest, PeerNoteResponse, UserOut

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/peer-note", response_model=PeerNoteResponse, status_code=status.HTTP_201_CREATED)
def create_peer_note(
    req: PeerNoteRequest,
    user: UserOut = Depends(require_role("analyst", "approver")),
):
    """Run the Peer Note Agent. The result is always a draft."""
    return agent_service.run_peer_note(req.ciks, req.focus, req.years, user.id)


@router.get("/failed-runs", response_model=list[FailedRunOut], dependencies=[Depends(get_current_user)])
def list_failed_runs(limit: int = Query(10, ge=1, le=50)):
    """Runs that ended without a note, with their steps. Newest first."""
    return agent_service.list_failed_runs(limit)


@router.get("/runs/{note_id}", response_model=AgentRunOut, dependencies=[Depends(get_current_user)])
def get_agent_run(note_id: int):
    """Step-by-step trace of the agent run that created this note."""
    return agent_service.get_trace(note_id)
