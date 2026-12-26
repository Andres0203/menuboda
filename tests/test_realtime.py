"""WebSocket y recuperación, incluido un servidor real terminado a la fuerza."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

from conftest import create, order_body

ROOT = Path(__file__).resolve().parent.parent


def test_snapshot_on_connect_broadcast_and_recovery(client):
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["state"]["active"] is None
        order = create(client)
        assert ws.receive_json()["state"]["active"]["id"] == order["id"]
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}
    missed = create(client)  # llega mientras la barra está desconectada
    with client.websocket_connect("/ws") as ws:
        recovered = ws.receive_json()["state"]
        assert [o["id"] for o in recovered["queue"]] == [missed["id"]]


def _start(port, db):
    process = subprocess.Popen(
        [sys.executable, "-m", "app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT, env={**os.environ, "ENTRE_VICHES_DB": str(db)}, stdout=subprocess.DEVNULL,
    )
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            return process
        except OSError:
            time.sleep(0.1)
    process.kill()
    raise RuntimeError("El servidor no arrancó")


def test_confirmed_order_survives_killed_server(db):
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    body = order_body(key="kill-test-0001")

    def post():
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/orders", json.dumps(body).encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status

    server = _start(port, db)
    try:
        assert post() == 201
    finally:
        server.kill()  # sin apagado ordenado
        server.wait()

    server = _start(port, db)
    try:
        assert post() == 200  # el reintento no duplica
        with connect(f"ws://127.0.0.1:{port}/ws") as ws:
            state = json.loads(ws.recv(timeout=5))["state"]
        assert state["active"]["guest_name"] == "Ana" and state["queue"] == []
    finally:
        server.kill()
        server.wait()
