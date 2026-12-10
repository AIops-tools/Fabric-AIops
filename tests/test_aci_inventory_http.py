"""Real HTTPX + APIC HTTP stub exercises encoded DNs, cookies and paging."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from fabric_aiops.config import TargetConfig
from fabric_aiops.connection import FabricConnection
from fabric_aiops.ops import aci_inventory as inv
from tests.test_aci_inventory import APIC


def test_inventory_over_real_http(monkeypatch):
    model = APIC()
    cookies = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, body, login=False):
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            if login:
                self.send_header("Set-Cookie", "APIC-cookie=synthetic; Path=/")
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):  # noqa: N802
            assert self.path == "/api/aaaLogin.json"
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.reply({"imdata": [{"aaaLogin": {"attributes": {
                "token": "synthetic", "refreshTimeoutSeconds": "600"}}}]}, login=True)

        def do_GET(self):  # noqa: N802
            cookies.append(self.headers.get("Cookie"))
            url = urlsplit(self.path)
            params = {k: v[0] for k, v in parse_qs(url.query).items()}
            self.reply(model.get(url.path, params))

    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("FABRIC_LAB_APIKEY", "test:synthetic-password")
    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    conn = None
    try:
        conn = FabricConnection(TargetConfig(name="lab", platform="aci",
                                base_url=f"http://127.0.0.1:{server.server_port}"))
        assert inv.nodes(conn, role="leaf", limit=2)["nextPage"] == 2
        assert inv.nodes(conn, role="leaf", page=3, limit=2)["returned"] == 1
        assert inv.interfaces(conn, 1, 101)["items"][0]["status"] == "up"
        out = inv.interface(conn, 1, 101, "eth1/10")
        assert out["port"]["operSpeed"] == "10G"
        assert out["counters"]["rmonEtherStats"]["items"][0]["cRCAlignErrors"] == model.counter
        hist = out["historicalStatistics"]["eqptIngrErrPktsHist5min"]
        assert hist["available"] is True and hist["native"]["crcCountCum"] == "0"
        assert hist["native"]["repIntvStart"] == "synthetic-start"
        assert cookies and set(cookies) == {"APIC-cookie=synthetic"}
    finally:
        if conn:
            conn.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
