from fastapi import HTTPException, status
from psycopg.rows import dict_row

from backend.db import get_connection

NOTE_COLUMNS = "id, title, body, status, created_by, created_at"


def _to_dict(row) -> dict:
    return {
        "id": row[0],
        "title": row[1],
        "body": row[2],
        "status": row[3],
        "created_by": row[4],
        "created_at": row[5],
    }


def _write_audit(cur, note_id, user_id, action, old_status, new_status):
    cur.execute(
        """
        INSERT INTO audit_log (note_id, user_id, action, old_status, new_status)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (note_id, user_id, action, old_status, new_status),
    )


def create_draft(title: str, body: str, user_id: int) -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO notes (title, body, status, created_by)
                VALUES (%s, %s, 'draft', %s)
                RETURNING {NOTE_COLUMNS}
                """,
                (title, body, user_id),
            )
            row = cur.fetchone()
            _write_audit(cur, row[0], user_id, "create", None, "draft")
    return _to_dict(row)


def change_status(note_id, user_id, action, from_status, to_status) -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE notes SET status = %s
                WHERE id = %s AND status = %s
                RETURNING {NOTE_COLUMNS}
                """,
                (to_status, note_id, from_status),
            )
            row = cur.fetchone()
            if row is None:
                cur.execute("SELECT status FROM notes WHERE id = %s", (note_id,))
                current = cur.fetchone()
                if current is None:
                    raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"Note is '{current[0]}', must be '{from_status}' to {action}",
                )
            _write_audit(cur, note_id, user_id, action, from_status, to_status)
    return _to_dict(row)


def get_note(note_id: int) -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT {NOTE_COLUMNS} FROM notes WHERE id = %s", (note_id,))
            row = cur.fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
    return _to_dict(row)


def update_draft(note_id: int, title: str, body: str, user_id: int) -> dict:
    """Edit a note. Only its author can edit, and only while it is still a draft."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status, created_by FROM notes WHERE id = %s FOR UPDATE", (note_id,))
            current = cur.fetchone()
            if current is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
            if current[1] != user_id:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can edit this note")
            if current[0] != "draft":
                raise HTTPException(
                    status.HTTP_409_CONFLICT, f"Note is '{current[0]}', only a draft can be edited"
                )
            cur.execute(
                f"UPDATE notes SET title = %s, body = %s WHERE id = %s RETURNING {NOTE_COLUMNS}",
                (title, body, note_id),
            )
            row = cur.fetchone()
            _write_audit(cur, note_id, user_id, "edit", "draft", "draft")
    return _to_dict(row)


def get_audit(note_id: int) -> list[dict]:
    get_note(note_id)  # 404 when the note does not exist
    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT a.action, u.username, a.old_status, a.new_status, a.created_at
                FROM audit_log a JOIN users u ON u.id = a.user_id
                WHERE a.note_id = %s ORDER BY a.id
                """,
                (note_id,),
            )
            return cur.fetchall()


def list_notes(limit: int, offset: int, note_status: str | None = None) -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT count(*) FROM notes WHERE (%(st)s::text IS NULL OR status = %(st)s)",
                {"st": note_status},
            )
            total = cur.fetchone()[0]
            cur.execute(
                f"""
                SELECT {NOTE_COLUMNS} FROM notes
                WHERE (%(st)s::text IS NULL OR status = %(st)s)
                ORDER BY id DESC LIMIT %(limit)s OFFSET %(offset)s
                """,
                {"st": note_status, "limit": limit, "offset": offset},
            )
            rows = cur.fetchall()
    return {"items": [_to_dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}
