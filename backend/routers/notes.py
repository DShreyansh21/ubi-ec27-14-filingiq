from typing import Literal

from fastapi import APIRouter, Depends, Query, status

from backend.deps import get_current_user, require_role
from backend.schemas import AuditOut, NoteCreate, NoteOut, NotePage, UserOut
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
    note_status: Literal["draft", "pending_approval", "published", "rejected"] | None = Query(
        None, alias="status"
    ),
    q: str | None = Query(None, max_length=100, description="Text in the title or body"),
    author: str | None = Query(None, max_length=100, description="Username of the author"),
    source: Literal["agent", "person"] | None = Query(None, description="Who wrote the note"),
    user: UserOut = Depends(get_current_user),
):
    """Newest first. All filters can be combined."""
    return notes_service.list_notes(limit, offset, note_status, q, author, source)


@router.get("/{note_id}", response_model=NoteOut)
def get_note(note_id: int, user: UserOut = Depends(get_current_user)):
    return notes_service.get_note(note_id)


@router.put("/{note_id}", response_model=NoteOut)
def update_note(
    note_id: int,
    payload: NoteCreate,
    user: UserOut = Depends(require_role("analyst", "approver")),
):
    return notes_service.update_draft(note_id, payload.title, payload.body, user.id)


@router.get("/{note_id}/audit", response_model=list[AuditOut])
def get_note_audit(note_id: int, user: UserOut = Depends(get_current_user)):
    """Every status change of this note: who, what, when."""
    return notes_service.get_audit(note_id)
