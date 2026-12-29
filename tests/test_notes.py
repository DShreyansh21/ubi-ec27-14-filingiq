from backend.db import get_connection


def _create(client, headers, title="pytest note"):
    resp = client.post("/notes/draft", json={"title": title, "body": "test body"}, headers=headers)
    assert resp.status_code == 201
    return resp.json()["id"]


def test_full_approval_workflow(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)

    assert client.post(f"/notes/{note_id}/publish", headers=analyst_headers).status_code == 403
    assert client.post(f"/notes/{note_id}/submit", headers=analyst_headers).status_code == 200

    resp = client.post(f"/notes/{note_id}/publish", headers=approver_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "published"

    assert client.post(f"/notes/{note_id}/publish", headers=approver_headers).status_code == 409

    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT action FROM audit_log WHERE note_id = %s ORDER BY id", (note_id,))
        actions = [r[0] for r in cur.fetchall()]
    assert actions == ["create", "submit", "publish"]


def test_reject(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)
    client.post(f"/notes/{note_id}/submit", headers=analyst_headers)
    resp = client.post(f"/notes/{note_id}/reject", headers=approver_headers)
    assert resp.json()["status"] == "rejected"


def test_cannot_publish_draft(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)
    assert client.post(f"/notes/{note_id}/publish", headers=approver_headers).status_code == 409


def test_missing_note(client, analyst_headers):
    assert client.get("/notes/999999", headers=analyst_headers).status_code == 404


def test_empty_title_rejected(client, analyst_headers):
    resp = client.post("/notes/draft", json={"title": "", "body": "x"}, headers=analyst_headers)
    assert resp.status_code == 422


def test_pagination(client, analyst_headers):
    data = client.get("/notes?limit=1&offset=0", headers=analyst_headers).json()
    assert len(data["items"]) == 1
    assert data["limit"] == 1


def test_author_can_edit_draft_only(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)
    new = {"title": "pytest edited", "body": "new body"}
    assert client.put(f"/notes/{note_id}", json=new, headers=approver_headers).status_code == 403
    edited = client.put(f"/notes/{note_id}", json=new, headers=analyst_headers).json()["body"]
    assert edited.startswith("new body") and "not investment advice" in edited
    client.post(f"/notes/{note_id}/submit", headers=analyst_headers)
    assert client.put(f"/notes/{note_id}", json=new, headers=analyst_headers).status_code == 409
    assert client.put("/notes/999999", json=new, headers=analyst_headers).status_code == 404

    audit = client.get(f"/notes/{note_id}/audit", headers=analyst_headers).json()
    assert [a["action"] for a in audit] == ["create", "edit", "submit"]


def test_status_filter(client, analyst_headers):
    _create(client, analyst_headers)
    data = client.get("/notes?status=draft", headers=analyst_headers).json()
    assert data["total"] >= 1
    assert {n["status"] for n in data["items"]} == {"draft"}
    assert client.get("/notes?status=oops", headers=analyst_headers).status_code == 422


def test_search_and_filters_combine(client, analyst_headers, approver_headers):
    _create(client, analyst_headers, "pytest Zebra margins")
    _create(client, approver_headers, "pytest Zebra growth")

    def titles(query):
        items = client.get(f"/notes?{query}", headers=analyst_headers).json()["items"]
        return [n["title"] for n in items]

    assert titles("q=zebra") == ["pytest Zebra growth", "pytest Zebra margins"]
    assert titles("q=ZEBRA&author=analyst&status=draft&source=person") == ["pytest Zebra margins"]
    assert titles("q=zebra&source=agent") == []
    assert titles("q=100%25") == []


def test_only_the_author_submits(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)
    assert client.post(f"/notes/{note_id}/submit", headers=approver_headers).status_code == 403
    assert client.get(f"/notes/{note_id}", headers=analyst_headers).json()["status"] == "draft"


def test_approver_cannot_publish_an_own_note(client, approver_headers):
    note_id = _create(client, approver_headers)
    client.post(f"/notes/{note_id}/submit", headers=approver_headers)
    resp = client.post(f"/notes/{note_id}/publish", headers=approver_headers)
    assert resp.status_code == 403
    assert "another approver" in resp.json()["message"]


def test_disclaimer_is_added_once_and_checked_on_publish(client, analyst_headers, approver_headers):
    note_id = _create(client, analyst_headers)
    body = client.get(f"/notes/{note_id}", headers=analyst_headers).json()["body"]
    again = client.put(f"/notes/{note_id}", json={"title": "pytest", "body": body}, headers=analyst_headers)
    assert again.json()["body"].count("not investment advice") == 1

    client.post(f"/notes/{note_id}/submit", headers=analyst_headers)
    with get_connection() as conn, conn.cursor() as cur:  # like a note saved before this rule existed
        cur.execute("UPDATE notes SET body = 'Buy everything' WHERE id = %s", (note_id,))
    assert client.post(f"/notes/{note_id}/publish", headers=approver_headers).status_code == 409
