import socket
from unittest.mock import patch
from fastapi.testclient import TestClient
import karasolve.web.server as web_server
from karasolve.web.server import find_free_port, create_app

def test_find_free_port_returns_usable_port():
    port = find_free_port()
    assert 1024 < port < 65535
    # Can bind to it immediately after
    s = socket.socket()
    s.bind(("127.0.0.1", port))
    s.close()

def test_create_app_has_api_routes():
    app = create_app()
    paths = {r.path for r in app.routes}
    assert "/api/settings" in paths
    assert "/api/models" in paths
    assert "/api/transcribe" in paths
    assert "/api/apply" in paths

def test_create_app_has_server_routes():
    app = create_app()
    paths = {r.path for r in app.routes}
    assert "/api/server/status" in paths
    assert "/api/server/logs" in paths

def test_status_endpoint_reflects_active_port():
    with patch.object(web_server, "_active_port", 9999):
        app = create_app()
        client = TestClient(app)
        r = client.get("/api/server/status")
    assert r.status_code == 200
    data = r.json()
    assert data["running"] is True
    assert data["port"] == 9999
