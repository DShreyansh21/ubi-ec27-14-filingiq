from fastapi import APIRouter, Depends, Query, status

from backend.deps import get_current_user, require_role
from backend.schemas import NoteCreate, NoteOut, NotePage, UserOut
from backend.services import notes_service

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("/draft", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_draft(
    payload: NoteCreate,
    user: UserOut = Depends(require_role("analyst", "approver")),
):
    return notes_service.create_draft(payload.title, payload.body, user.id)


@router.post("/{note_id}/submit", response_model=NoteOut)
def submit_note(
    note_id: int,
    user: UserOut = Depends(require_role("analyst", "approver")),
):
    return notes_service.change_status(note_id, user.id, "submit", "draft", "pending_approval")


@router.post("/{note_id}/publish", response_model=NoteOut)
def publish_note(note_id: int, user: UserOut = Depends(require_role("approver"))):
    return notes_service.change_status(note_id, user.id, "publish", "pending_approval", "published")


@router.post("/{note_id}/reject", response_model=NoteOut)
def reject_note(note_id: int, user: UserOut = Depends(require_role("approver"))):
    return notes_service.change_status(note_id, user.id, "reject", "pending_approval", "rejected")


@router.get("", response_model=NotePage)
def list_notes(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user: UserOut = Depends(get_current_user),
):
    return notes_service.list_notes(limit, offset)


@router.get("/{note_id}", response_model=NoteOut)
def get_note(note_id: int, user: UserOut = Depends(get_current_user)):
    return notes_service.get_note(note_id)