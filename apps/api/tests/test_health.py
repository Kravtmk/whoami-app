from app import db


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz_ok(client):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json()["db"] == "ok"


def test_readyz_db_down(client, monkeypatch):
    def broken_ping():
        raise RuntimeError("connection refused")

    monkeypatch.setattr(db, "ping", broken_ping)
    r = client.get("/readyz")
    assert r.status_code == 503
    assert r.json()["db"] == "unavailable"


def test_metrics_exposed(client):
    client.get("/docs")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert 'whoami_http_requests_total{method="GET",route="/docs",status="200"}' in r.text


def test_request_id_echoed(client):
    r = client.get("/healthz", headers={"x-request-id": "abc123"})
    assert r.headers["x-request-id"] == "abc123"
