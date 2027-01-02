"""Claude Code al posto dell'API, con un `claude` finto. Nessuna prova parla con Claude."""
import json
import os
import sys
import urllib.error
import urllib.request

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(QUI), "simulatore")]

from claude_code import LETTURE, ConRiserva, IndagineClaudeCode, _Letture  # noqa: E402
from guasti import CasaGuasta  # noqa: E402
from indagine import ELENCO, NonRiuscita, Strumenti  # noqa: E402


def finta(modo, **k):
    return IndagineClaudeCode(CasaGuasta("batteria"), [sys.executable, os.path.join(QUI, "finto_claude.py"), modo], **k)


class Riserva:
    costo = .03

    def __init__(self):
        self.domande = []

    def chiedi(self, domanda):
        self.domande.append(domanda)
        return {"breve": "Dalla riserva.", "costo": .03}


@pytest.fixture(autouse=True)
def da_capo(monkeypatch):
    monkeypatch.setattr(ConRiserva, "_fermo_fino", 0.)


def test_legge_la_casa_e_non_ha_altro(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "finta")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "finta")
    i = finta("bene")
    e = i.chiedi("Perché è buio?")
    visto = json.loads(e["resoconto"])
    assert e["breve"] == "Fatto." and e["chi"] == "Claude Code" and e["costo"] == 0 and e["giri"] == 3
    assert visto["domanda"] == "Perché è buio?"
    assert "light.lampadario_guardaroba" in visto["letto"]["content"][0]["text"]
    assert visto["male"] and [q["errore"] for q in e["letture"]] == [False, True]
    assert visto["chiavi"] == [] and visto["cartella"] == ["mcp.json"]
    a = visto["argomenti"]
    assert a[a.index("--tools") + 1] == ""
    assert {"--restricted", "--strict-mcp-config", "--no-session-persistence"} <= set(a)
    assert set(a[a.index("--allowedTools") + 1].split(",")) == {f"mcp__casa__{x['name']}" for x in ELENCO}
    assert "Poco fa" in json.loads(i.chiedi("E adesso?")["resoconto"])["domanda"]


@pytest.mark.parametrize("modo,dice", [("troppo", "Bash"), ("scaduto", "Not logged in"), ("muto", "troppo")])
def test_quando_non_va(modo, dice):
    with pytest.raises(NonRiuscita, match=dice):
        finta(modo, attesa=1 if modo == "muto" else 20).chiedi("Perché?")


def test_la_riserva_e_poi_un_po_di_pazienza():
    r = Riserva()
    c = ConRiserva(finta("scaduto"), r)
    e = c.chiedi("Perché?")
    assert e["breve"] == "Dalla riserva." and e["chi"] == "API" and "Not logged in" in e["perche"]
    c.prima = None                                       # per un po' non ci riprova nemmeno
    assert c.chiedi("E poi?")["chi"] == "API" and r.domande == ["Perché?", "E poi?"]


def test_senza_riserva_lo_dice():
    with pytest.raises(NonRiuscita):
        ConRiserva(IndagineClaudeCode(CasaGuasta(None), ["claude-che-non-esiste"])).chiedi("Perché?")


def test_il_server_delle_letture():
    srv = _Letture(Strumenti(CasaGuasta(None)))
    try:
        assert srv.server_address[0] == "127.0.0.1"
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}/mcp", b'{"id":1,"method":"ping"}',
                                   {"Authorization": "Bearer sbagliato"})
        with pytest.raises(urllib.error.HTTPError, match="401"):
            urllib.request.urlopen(r, timeout=5)
        for _ in range(LETTURE):
            srv.rispondi({"method": "tools/call", "params": {"name": "cerca", "arguments": {"parole": "cucina"}}})
        ultima = srv.rispondi({"method": "tools/call", "params": {"name": "cerca", "arguments": {"parole": "cucina"}}})
        assert ultima["isError"] and "Concludi adesso" in ultima["content"][0]["text"]
        assert srv.rispondi({"method": "resources/list"}) is None
    finally:
        srv.shutdown()
        srv.server_close()
