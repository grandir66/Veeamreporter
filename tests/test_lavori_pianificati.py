"""Il lavoro pianificato si racconta con tutte le sue VM (revisione di fine anno, 26/12/2026).

Partivano solo le VM con un backup nelle ultime ore: un lavoro in cui non ne riusciva nessuno non mandava niente,
e uno in cui ne riusciva una su dieci era «success». Una verifica fallita era un successo: ogni backup ha una data.
La funzione è quella di ProxReporter: stesse prove nei due repo.
"""
import importlib.util
import time
from pathlib import Path

import pytest

AGENTI = Path(__file__).resolve().parents[1] / "agents"


def _carica(nome):
    spec = importlib.util.spec_from_file_location(nome, AGENTI / nome.split("_")[0] / f"{nome}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def modulo():
    return _carica("pve_monitor")


@pytest.fixture
def raccogli(modulo, monkeypatch):
    class Syslog:
        def __init__(self):
            self.messaggi = []

        def send(self, tipo, dati, _cliente, _prova=False):
            self.messaggi.append((tipo, dati))

    def via(pvesh):
        monkeypatch.setattr(modulo, "pvesh_get", pvesh)
        s = Syslog()
        modulo.collect_backup_jobs("pve1", s, {}, True, 24)
        return [d for t, d in s.messaggi if t == "PVE_BACKUP_JOB"]

    return via


@pytest.mark.parametrize(("testo", "atteso"), [
    ("OK", "success"), ("WARNINGS: 3", "warning"), ("connection timed out", "failed"), ("job errors", "failed"),
    ("unknown", "failed"), ("backup failed: connection error", "failed"),
])
def test_pbs_ogni_testo_d_errore_e_un_fallimento(testo, atteso, monkeypatch):
    pbs = _carica("pbs_monitor")

    class Server:
        def get_tasks(self, since=None):
            return [{"worker_type": "backup", "worker_id": "store:vm/100", "status": testo, "starttime": ADESSO - 60, "endtime": ADESSO, "upid": ""}]

    mandati = []

    class Syslog:
        def send(self, tipo, dati, *_a):
            mandati.append((tipo, dati))

    pbs.collect_daily_report(Server(), Syslog(), {}, 24, True)
    assert [j["status"] for t, d in mandati if "jobs" in d for j in d["jobs"]] == [atteso]


ADESSO = int(time.time())
ORA = 3600


@pytest.mark.parametrize(("pianificazione", "giorni"), [
    ("21:00", 1), ("*/2:00", 1), ("", 1), ("daily", 1), ("*-*-* 21:00", 1),
    ("sat 02:00", 7), ("weekly", 7), ("mon..fri 21:00", 3), ("mon,wed,fri 03:15", 3), ("sat..mon 1:00", 5),
    ("mon..sun 21:00", 1), ("*-*-1 03:00", 31), ("monthly", 31), ("*-1-1 00:00", 366),
])
def test_quanto_puo_passare_fra_due_giri(modulo, pianificazione, giorni):
    assert modulo._ore_fra_due_giri(pianificazione) == giorni * 24


def test_una_verifica_fallita_non_e_un_successo(modulo, monkeypatch):
    def contenuto(stato):
        monkeypatch.setattr(modulo, "get_storage_content_cached", lambda n, s: [
            {"vmid": 100, "content": "backup", "subtype": "qemu", "ctime": ADESSO, "size": 1, "verification": {"state": stato}}])
        return modulo.get_latest_backup_info("pve", "pbs", "100", "qemu")["backup_status"]

    assert contenuto("failed") == "failed"
    assert contenuto("ok") == "success"
    assert contenuto("") == "success"          # non ancora verificato: il backup c è


def _raccogli(raccogli, ore_fa, *, schedule="21:00", enabled=1, verifica=None, illeggibile=()):
    """Un cluster di due nodi, un lavoro con le VM di `ore_fa` (None: nessun backup). VM pari su pve1, dispari su pve2."""
    def pvesh(percorso, **_kw):
        pezzi = percorso.strip("/").split("/")
        if percorso == "/cluster/backup":
            return [{"id": "backup-1", "vmid": ",".join(ore_fa), "storage": "pbs", "schedule": schedule, "enabled": enabled}]
        if percorso == "/nodes":
            return [{"node": "pve1"}, {"node": "pve2"}]
        if percorso == "/cluster/resources":
            return [{"vmid": int(v), "name": f"vm{v}", "type": "qemu", "node": "pve1" if int(v) % 2 == 0 else "pve2"} for v in ore_fa]
        if percorso.endswith("/content"):
            if pezzi[1] in illeggibile:
                raise RuntimeError("storage non raggiungibile")
            return [{"vmid": int(v), "content": "backup", "subtype": "qemu", "ctime": ADESSO - int(h * ORA), "size": 1,
                     "verification": {"state": (verifica or {}).get(v, "ok")}}
                    for v, h in ore_fa.items() if h is not None and ("pve1" if int(v) % 2 == 0 else "pve2") == pezzi[1]]
        raise RuntimeError("non serve")

    return raccogli(pvesh)


def test_partono_tutte_le_vm_anche_quelle_senza_backup(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 5, "101": 6, "102": 90, "103": None})
    assert dati["vm_count"] == 4 and dati["vms_without_backup"] == ["102", "103"]
    assert dati["status"] == "warning"


def test_un_lavoro_in_cui_non_riesce_nessuno_si_vede(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 90, "101": None})
    assert dati["status"] == "failed" and dati["vms_without_backup"] == ["100", "101"]


def test_tutto_a_posto_resta_un_successo(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 5, "101": 6})
    assert dati["status"] == "success" and dati["vms_without_backup"] == []


def test_il_lavoro_settimanale_non_grida_ogni_giorno(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 5 * 24}, schedule="sat 02:00")
    assert dati["status"] == "success"
    (dati,) = _raccogli(raccogli, {"100": 9 * 24}, schedule="sat 02:00")
    assert dati["status"] == "failed"


def test_la_verifica_fallita_si_porta_sul_lavoro(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 5, "102": 5}, verifica={"102": "failed"})
    assert dati["status"] == "failed"


def test_lo_storage_illeggibile_e_un_non_so(raccogli):
    (dati,) = _raccogli(raccogli, {"100": 5, "102": 5}, illeggibile=("pve1", "pve2"))
    assert dati["status"] == "warning" and dati["vms_without_backup"] == []
    assert {vm["backup_recent"] for vm in dati["vms"]} == {None}


def test_un_lavoro_spento_parla_solo_se_ha_girato(raccogli):
    assert _raccogli(raccogli, {"100": 90}, enabled=0) == []
    (dati,) = _raccogli(raccogli, {"100": 5}, enabled=0)
    assert dati["status"] == "warning" and dati["enabled"] is False

