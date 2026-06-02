import pytest
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from unittest.mock import patch
import karasolve.web.routes.server as srv_routes


def test_status_returns_running_and_port():
    app = FastAPI()
    app.include_router(srv_routes.make_router(lambda: 8765))
    client = TestClient(app)
    r = client.get("/api/server/status")
    assert r.status_code == 200
    data = r.json()
    assert data["running"] is True
    assert data["port"] == 8765


def test_logs_returns_lines_list(tmp_path):
    log_file = tmp_path / "karasolve.log"
    log_file.write_text("\n".join(f"line {i}" for i in range(200)))
    app = FastAPI()
    app.include_router(srv_routes.make_router(lambda: 1234, log_path=log_file))
    client = TestClient(app)
    r = client.get("/api/server/logs")
    assert r.status_code == 200
    data = r.json()
    assert "lines" in data
    assert len(data["lines"]) == 100
    assert data["lines"][-1] == "line 199"


def test_logs_returns_empty_when_file_missing(tmp_path):
    log_file = tmp_path / "nonexistent.log"
    app = FastAPI()
    app.include_router(srv_routes.make_router(lambda: 1234, log_path=log_file))
    client = TestClient(app)
    r = client.get("/api/server/logs")
    assert r.status_code == 200
    assert r.json() == {"lines": []}


def test_status_running_false_when_port_is_none():
    app = FastAPI()
    app.include_router(srv_routes.make_router(lambda: None))
    client = TestClient(app)
    r = client.get("/api/server/status")
    assert r.status_code == 200
    data = r.json()
    assert data["running"] is False
    assert data["port"] is None
