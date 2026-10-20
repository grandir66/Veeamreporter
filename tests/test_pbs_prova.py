"""`pbs_monitor.py --prova`: la prova finale del comando unico di DA-Link (20/10/2026).

Il programma si ESEGUE (sottoprocesso) contro un PBS finto in HTTPS (certificato fatto al volo
con openssl) e una porta syslog aperta o chiusa. Prima di --prova il monitor usciva sempre 0:
ogni raccolta e ogni invio stanno in un `except Exception` che scrive nel log e continua.
"""

import http.server
import json
import socket
import ssl
import subprocess
import sys
import threading
from pathlib import Path

import pytest

PROGRAMMA = Path(__file__).resolve().parents[1] / "agents" / "pbs" / "pbs_monitor.py"


def _porta_chiusa() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    porta = s.getsockname()[1]
    s.close()
    return porta


@pytest.fixture(scope="module")
def certificato(tmp_path_factory):
    d = tmp_path_factory.mktemp("cert")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=127.0.0.1", "-keyout", str(d / "k.pem"),
                    "-out", str(d / "c.pem")], check=True, capture_output=True)
    return d / "c.pem", d / "k.pem"


def _pbs(certificato, codice: int):
    class Gestore(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            atteso = "PBSAPIToken=monitor@pbs!backup-monitor:segreto"
            ok = self.headers.get("Authorization") == atteso and codice == 200
            self.send_response(200 if ok else codice)
            self.end_headers()
            self.wfile.write(json.dumps({"data": {"uptime": 1}}).encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Gestore)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(*certificato)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _esegui(tmp_path: Path, porta_pbs: int, porta_syslog: int, protocollo: str = "tcp"):
    cfg = tmp_path / "pbs-config.yaml"
    cfg.write_text(f"""client: {{code: "70175", name: "Casa", site: "sede-principale"}}
pbs: {{host: "127.0.0.1", port: {porta_pbs}, user: "monitor@pbs", token_name: "backup-monitor",
      token_value: "segreto", verify_ssl: false}}
syslog: {{server: "127.0.0.1", port: {porta_syslog}, protocol: "{protocollo}"}}
""")
    return subprocess.run([sys.executable, str(PROGRAMMA), "-c", str(cfg), "--prova"],
                          capture_output=True, text=True, timeout=60)


@pytest.fixture
def syslog_aperto():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(5)
    yield s.getsockname()[1]
    s.close()


def test_tutto_va_esce_0(tmp_path, certificato, syslog_aperto):
    srv = _pbs(certificato, 200)
    r = _esegui(tmp_path, srv.server_address[1], syslog_aperto)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "✓ API del PBS" in r.stdout and "✓ syslog 127.0.0.1" in r.stdout


def test_token_rifiutato_esce_2(tmp_path, certificato, syslog_aperto):
    srv = _pbs(certificato, 401)
    r = _esegui(tmp_path, srv.server_address[1], syslog_aperto)
    assert r.returncode == 2
    assert "rifiutata (HTTP 401)" in r.stdout and "segreto" not in r.stdout + r.stderr


def test_pbs_che_non_risponde_esce_2(tmp_path, syslog_aperto):
    r = _esegui(tmp_path, _porta_chiusa(), syslog_aperto)
    assert r.returncode == 2 and "non risponde" in r.stdout


def test_syslog_chiuso_esce_3(tmp_path, certificato):
    srv = _pbs(certificato, 200)
    r = _esegui(tmp_path, srv.server_address[1], _porta_chiusa())
    assert r.returncode == 3 and "non raggiungibile" in r.stdout


def test_udp_non_si_prova_e_lo_dice(tmp_path, certificato):
    srv = _pbs(certificato, 200)
    r = _esegui(tmp_path, srv.server_address[1], _porta_chiusa(), "udp")
    assert r.returncode == 0 and "UDP" in r.stdout
