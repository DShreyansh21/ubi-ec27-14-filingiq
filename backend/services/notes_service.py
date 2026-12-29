from fastapi import HTTPException, status
from psycopg.rows import dict_row

from backend.db import get_connection

DISCLAIMER = "This note is for informational purposes only and is not investment advice."

SELECT_NOTE = """
    SELECT n.id, n.title, n.body, n.status, n.created_by, u.username AS author, n.created_at,
           EXISTS (SELECT 1 FROM agent_runs a WHERE a.note_id = n.id) AS by_agent
    FROM notes n JOIN users u ON u.id = n.created_by
"""


def _read(cur, note_id: int) -> dict:
    cur.execute(f"{SELECT_NOTE} WHERE n.id = %s", (note_id,))
    note = cur.fetchone()
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
    return note


def has_disclaimer(body: str) -> bool:
    return "not investment advice" in " ".join(body.lower().split())


def with_disclaimer(body: str) -> str:
    """Every note must say that it is not investment advice. Add the sentence when it is missing."""
    return body if has_disclaimer(body) else f"{body.rstrip()}\n\n_{DISCLAIMER}_"


def _write_audit(cur, note_id, user_id, action, old_status, new_status):
    cur.execute(
        """
        INSERT INTO audit_log (note_id, user_id, action, old_status, new_status)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (note_id, user_id, action, old_status, new_status),
    )


def create_draft(title: str, body: str, user_id: int, agent_run_id: int | None = None) -> dict:
    """Save a draft. With `agent_run_id`, note and agent run are linked in the same transaction."""
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "INSERT INTO notes (title, body, status, created_by) VALUES (%s, %s, 'draft', %s) RETURNING id",
            (title, with_disclaimer(body), user_id),
        )
        note_id = cur.fetchone()["id"]
        _write_audit(cur, note_id, user_id, "create", None, "draft")
        if agent_run_id is not None:
            cur.execute("UPDATE agent_runs SET note_id = %s WHERE id = %s", (note_id, agent_run_id))
        return _read(cur, note_id)


def change_status(note_id, user_id, action, from_status, to_status) -> dict:
    """Move a note to the next status. The note and its audit row change in one transaction.

    Two people are always involved: only the author submits, and somebody else publishes.
    """
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        note = _read(cur, note_id)
        is_author = note["created_by"] == user_id
        if action == "submit" and not is_author:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can submit this note")
        if action == "publish" and is_author:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "You wrote this note, so another approver must publish it"
            )
        if action == "publish" and not has_disclaimer(note["body"]):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "The note must say that it is not investment advice"
            )
        cur.execute(
            "UPDATE notes SET status = %s WHERE id = %s AND status = %s", (to_status, note_id, from_status)
        )
        if cur.rowcount == 0:
            current = _read(cur, note_id)["status"]
            raise HTTPException(
                status.HTTP_409_CONFLICT, f"Note is '{current}', must be '{from_status}' to {action}"
            )
        _write_audit(cur, note_id, user_id, action, from_status, to_status)
        return _read(cur, note_id)


def update_draft(note_id: int, title: str, body: str, user_id: int) -> dict:
    """Edit a note. Only its author can edit, and only while it is still a draft."""
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id FROM notes WHERE id = %s FOR UPDATE", (note_id,))
        note = _read(cur, note_id)
        if note["created_by"] != user_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can edit this note")
        if note["status"] != "draft":
            raise HTTPException(
                status.HTTP_409_CONFLICT, f"Note is '{note['status']}', only a draft can be edited"
            )
        cur.execute(
            "UPDATE notes SET title = %s, body = %s WHERE id = %s", (title, with_disclaimer(body), note_id)
        )
        _write_audit(cur, note_id, user_id, "edit", "draft", "draft")
        return _read(cur, note_id)


def get_note(note_id: int) -> dict:
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        return _read(cur, note_id)


def get_audit(note_id: int) -> list[dict]:
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        _read(cur, note_id)  # 404 when the note does not exist
        cur.execute(
            """
            SELECT a.action, u.username, a.old_status, a.new_status, a.created_at
            FROM audit_log a JOIN users u ON u.id = a.user_id
            WHERE a.note_id = %s ORDER BY a.id
            """,
            (note_id,),
        )
        return cur.fetchall()


def list_notes(limit: int, offset: int, note_status=None, q=None, author=None, source=None) -> dict:
    where, params = ["TRUE"], {"limit": limit, "offset": offset}
    if note_status:
        where.append("status = %(status)s")
        params["status"] = note_status
    if author:
        where.append("author = %(author)s")
        params["author"] = author
    if source:
        where.append("by_agent = %(by_agent)s")
        params["by_agent"] = source == "agent"
    if q and q.strip():
        where.append("strpos(lower(title || ' ' || body), lower(%(q)s)) > 0")
        params["q"] = q.strip()
    filtered = f"FROM ({SELECT_NOTE}) x WHERE {' AND '.join(where)}"
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"SELECT count(*) AS total {filtered}", params)
        total = cur.fetchone()["total"]
        cur.execute(f"SELECT * {filtered} ORDER BY id DESC LIMIT %(limit)s OFFSET %(offset)s", params)
        return {"items": cur.fetchall(), "total": total, "limit": limit, "offset": offset}
