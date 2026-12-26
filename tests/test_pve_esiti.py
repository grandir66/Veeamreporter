"""Gli esiti dei backup nell'agente PVE (26/12/2026).

I task qui sotto hanno la forma vera dell'elenco `/nodes/<nodo>/tasks` di Proxmox: l'esito sta in
`status` e il campo `exitstatus` non c'è.
"""

import importlib.util
import time
from pathlib import Path

import pytest

PROGRAMMA = Path(__file__).resolve().parents[1] / "agents" / "pve" / "pve_monitor.py"
ADESSO = int(time.time())


@pytest.fixture
def agente(monkeypatch):
    spec = importlib.util.spec_from_file_location("pve_monitor", PROGRAMMA)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    # niente pvesh né journal: gli altri raccoglitori del rapporto non c'entrano
    for nome in ("collect_node_status", "collect_storage_status", "collect_service_status",
                 "collect_backup_coverage"):
        monkeypatch.setattr(m, nome, lambda *a, **k: None)
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("finto")))
    return m


def _task(vmid, status, fine=True, dopo=0):
    t = {"upid": f"UPID:pve:{vmid}", "type": "vzdump", "id": str(vmid), "user": "root@pam",
         "node": "pve", "starttime": ADESSO - 3600 + dopo}
    if status is not None:
        t["status"] = status
    if fine:
        t["endtime"] = ADESSO - 3000 + dopo
    return t


class Registro:
    def __init__(self):
        self.messaggi = []

    def send(self, tipo, dati, _client, _prova=False):
        self.messaggi.append((tipo, dati))


def _con(agente, monkeypatch, task):
    def pvesh(percorso, **_kw):
        if percorso.endswith("/tasks"):
            return task
        raise RuntimeError("non serve")

    monkeypatch.setattr(agente, "pvesh_get", pvesh)
    return Registro()


@pytest.mark.parametrize(("status", "atteso"), [
    ("OK", "success"),
    ("WARNINGS: 2", "warning"),
    ("job errors", "failed"),
    ("unable to activate storage 'pbs'", "failed"),
    ("interrupted by signal", "failed"),
])
def test_ogni_esito_col_suo_nome(agente, monkeypatch, status, atteso):
    r = _con(agente, monkeypatch, [_task(100, status)])
    agente.collect_backup_results("pve", r, {}, 24, True)
    (tipo, dati), = r.messaggi
    assert tipo == "PVE_BACKUP_RESULT" and dati["status"] == atteso
    assert dati["vms"][0]["exit_status"] == status


def test_un_backup_in_corso_non_e_un_esito(agente, monkeypatch):
    r = _con(agente, monkeypatch, [_task(100, None, fine=False), _task(101, "running", fine=False)])
    agente.collect_backup_results("pve", r, {}, 24, True)
    assert r.messaggi == []


def test_il_rapporto_giornaliero_conta_i_falliti(agente, monkeypatch):
    r = _con(agente, monkeypatch, [_task(100, "OK"), _task(101, "job errors", dopo=600),
                                   _task(102, None, fine=False, dopo=900)])
    agente.collect_daily_report("pve", r, {}, 24, True)
    rapporto = [d for t, d in r.messaggi if t == "PVE_DAILY_REPORT"][0]
    assert (rapporto["jobs_total"], rapporto["jobs_success"], rapporto["jobs_failed"]) == (2, 1, 1)
    assert rapporto["status"] == "failed"
