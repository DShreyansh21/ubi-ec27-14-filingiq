from fastapi import HTTPException, status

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


def list_notes(limit: int, offset: int) -> dict:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM notes")
            total = cur.fetchone()[0]
            cur.execute(
                f"SELECT {NOTE_COLUMNS} FROM notes ORDER BY id DESC LIMIT %s OFFSET %s",
                (limit, offset),
            )
            rows = cur.fetchall()
    return {"items": [_to_dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}