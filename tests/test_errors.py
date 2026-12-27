"""Every error has the same shape, and Swagger documents every endpoint."""
import pytest

SHAPE = {"error", "message", "request_id", "details"}


@pytest.mark.parametrize("method, path, body, status, code", [
    ("get", "/companies", None, 401, "unauthenticated"),
    ("get", "/no-such-page", None, 404, "not_found"),
    ("delete", "/health", None, 405, "method_not_allowed"),
])
def test_errors_without_login(client, method, path, body, status, code):
    resp = client.request(method, path)
    assert resp.status_code == status
    assert set(resp.json()) == SHAPE
    assert resp.json()["error"] == code
    assert resp.json()["request_id"] == resp.headers["x-request-id"]


def test_errors_with_login(client, analyst_headers):
    note = client.post("/notes/draft", json={"title": "pytest", "body": "x"}, headers=analyst_headers).json()
    cases = {
        client.post(f"/notes/{note['id']}/publish", headers=analyst_headers): (403, "forbidden"),
        client.get("/notes/999999", headers=analyst_headers): (404, "not_found"),
        client.post("/chat", json={"question": ""}, headers=analyst_headers): (422, "invalid_input"),
        client.get("/peers/compare?ciks=x", headers=analyst_headers): (400, "bad_request"),
    }
    for resp, (status, code) in cases.items():
        assert (resp.status_code, resp.json()["error"], set(resp.json())) == (status, code, SHAPE)
    invalid = client.post("/chat", json={"question": ""}, headers=analyst_headers).json()
    assert invalid["details"][0].startswith("question:")


def test_401_still_tells_the_client_how_to_sign_in(client):
    assert client.get("/companies").headers["www-authenticate"] == "Bearer"


def test_swagger_documents_every_endpoint(client):
    spec = client.get("/openapi.json").json()
    assert client.get("/docs").status_code == 200
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            success = next(r for code, r in operation["responses"].items() if code.startswith("2"))
            schema = next(iter(success["content"].values()))["schema"]
            assert schema, f"{method} {path} has no response schema"
            assert operation["responses"]["401"]["content"]["application/json"]["schema"]
