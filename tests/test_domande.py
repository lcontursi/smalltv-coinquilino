"""Le domande sulla casa nella app vera: servizio sul PC, API di riserva, memoria. Nessuna prova parla con Claude."""
import json
import os
import sys
import threading

import pytest
import requests

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(QUI), "servizi", "indagini")]

import domande  # noqa: E402
import indagini  # noqa: E402
from claude_code import ConRiserva  # noqa: E402
from indagine import NonRiuscita  # noqa: E402
from test_casa_file import casa  # noqa: E402,F401

GETTONE = "un-gettone-di-prova-lungo"


@pytest.fixture(autouse=True)
def da_capo(monkeypatch):
    monkeypatch.setattr(ConRiserva, "_fermo_fino", 0.)


@pytest.fixture
def pc():
    aperti = []

    def apri(modo):
        s = indagini.Servizio(("127.0.0.1", 0), GETTONE, (sys.executable, os.path.join(QUI, "finto_claude.py"), modo))
        threading.Thread(target=s.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        aperti.append(s)
        return f"http://127.0.0.1:{s.server_address[1]}"
    yield apri
    for s in aperti:
        s.shutdown()
        s.server_close()


class Letture:
    """Una casa di una riga, con un nome da velare."""
    usate = ()

    def usa(self, nome, dati):
        self.usate += ((nome, dati),)
        return ("light.lampadario di persona1: accesa", False) if nome == "cerca" else ("non esiste", True)

    def ripulito(self, t):
        return t.replace("Mario", "persona1")

    def svela(self, t, slug=False):
        return t.replace("persona1", "Mario")


def test_le_letture_le_fa_alessio(pc):
    casa_ = Letture()
    c = domande.ClaudeLontano(pc("bene"), GETTONE, casa_)
    e = c.chiedi("La luce di Mario è accesa?")
    visto = json.loads(e["resoconto"])
    assert e["breve"] == "Fatto." and e["chi"] == "Claude Code" and e["costo"] == 0
    assert casa_.usate == (("cerca", {"parole": "luce guardaroba"}),)      # «accendi» non arriva nemmeno qui
    assert visto["male"] and visto["domanda"] == "La luce di Mario è accesa?"          # svelato solo al ritorno
    assert [q["errore"] for q in e["letture"]] == [False, True]
    assert "Poco fa ti hanno chiesto" in json.loads(c.chiedi("E adesso?")["resoconto"])["domanda"]


def test_i_nomi_non_arrivano_al_pc(pc, monkeypatch):
    mandati, vera = [], requests.post
    monkeypatch.setattr(domande.requests, "post",
                        lambda *a, **k: mandati.append(json.dumps(k["json"])) or vera(*a, **k))
    c = domande.ClaudeLontano(pc("bene"), GETTONE, Letture())
    c.chiedi("Mario?")
    c.chiedi("E Mario adesso?")
    assert len(mandati) >= 4 and not any("Mario" in x for x in mandati)


def test_la_porta_e_chiusa_a_chi_non_ha_il_gettone(pc):
    url = pc("bene")
    with pytest.raises(NonRiuscita, match="gettone"):
        domande.ClaudeLontano(url, "un-altro-gettone-lungo", Letture()).chiedi("x")
    testa = {"Authorization": f"Bearer {GETTONE}"}
    assert requests.get(url, timeout=5).status_code == 405
    assert requests.post(url + "/altro", json={"a": 1}, headers=testa, timeout=5).status_code == 404
    assert requests.post(url + "/domanda", json={"a": 1}, headers=testa, timeout=5).status_code == 400
    assert requests.post(url + "/avanti", json={"numero": 99}, headers=testa, timeout=5).status_code == 404
    with pytest.raises(SystemExit):
        indagini.Servizio(("127.0.0.1", 0), "corto")


def test_una_domanda_alla_volta_e_i_guasti_si_sanno(pc):
    s = indagini.Servizio(("127.0.0.1", 0), GETTONE)
    try:
        s.ora = indagini.Ponte(1)
        assert s.comincia("x") is None
    finally:
        s.server_close()
    with pytest.raises(NonRiuscita, match="Not logged in"):
        domande.ClaudeLontano(pc("scaduto"), GETTONE, Letture()).chiedi("x")
    with pytest.raises(NonRiuscita, match="non risponde"):
        domande.ClaudeLontano("http://127.0.0.1:9", GETTONE, Letture()).chiedi("x")


def test_una_lettura_mai_arrivata_non_resta_appesa(monkeypatch):
    monkeypatch.setattr(indagini, "LETTURA", .05)
    p = indagini.Ponte(1)
    assert p.usa("cerca", {"parole": "x"})[1] and p.lasciata
    assert p.usa("accendi", {})[1] and p.da_dire.qsize() == 1


# ---------------------------------------------------------------------- dentro la app
@pytest.fixture
def app(make_app, casa, tmp_path):  # noqa: F811
    def fai(**k):
        return make_app({"display": "panel", "chat_from": "Mario", "house_config": casa.cartella,
                         "house_notes": str(tmp_path / "appunti.md"), **k})
    return fai


def test_senza_chiave_risponde_claude_code(app, pc):
    a = app(claude_code_url=pc("bene"), claude_code_token=GETTONE)
    assert any("indagini con Claude Code sul PC" in m for _, m in a.logs)
    mandate = []
    assert a._chat_reply("Quali luci sono accese?", reply=lambda t, ask: mandate.append(t)) == "Fatto."
    assert mandate[0].startswith("Fatto.\n\n") and len(mandate[0]) > 30
    assert not a.domande.tocca("accendi la luce in cucina")
    assert a.domande._viva._s is None                    # l'archivio di Home Assistant non resta aperto


def test_la_memoria_e_una_sola(app, pc, tmp_path):
    a = app(claude_code_url=pc("bene"), claude_code_token=GETTONE)
    assert "ricordo" in a._chat_reply("ricordati che il vecchio tablet è stato buttato")
    assert "vecchio tablet" in (tmp_path / "appunti.md").read_text(encoding="utf-8")
    mandate = []
    a._chat_reply("Ci sono problemi in casa?", reply=lambda t, ask: mandate.append(t))
    assert "vecchio tablet" in mandate[0]
    a._chat_reply("dimentica il vecchio tablet")
    assert "vecchio tablet" not in (tmp_path / "appunti.md").read_text(encoding="utf-8")


def test_con_la_chiave_decide_claude(app, pc, monkeypatch):
    a = app(claude_code_url=pc("bene"), claude_code_token=GETTONE, anthropic_api_key="finta")
    assert a.domande.tocca("Perché la luce è accesa?") and not a.domande.tocca("Perché il cielo è blu?")
    chiesto = []

    def api(system, task, data, kind, n, **k):
        chiesto.append([t["name"] for t in k["tools"]])
        return {"content": [{"type": "tool_use", "name": "indaga_casa", "input": {"domanda": "Chi consuma di più?"}}]}
    monkeypatch.setattr(a, "_api", api)
    assert a._chat_reply("Chi consuma di più?") == "Fatto."
    assert "indaga_casa" in chiesto[0]


def test_la_riserva_si_paga_e_si_conta(app, monkeypatch):
    def finta(chiave):
        return lambda corpo: {"stop_reason": "end_turn", "usage": {"input_tokens": 1000, "output_tokens": 100},
                              "content": [{"type": "text", "text": "<breve>Ok.</breve><resoconto>Tutto.</resoconto>"}]}
    monkeypatch.setattr(domande, "chiama", finta)
    a = app(claude_code_url="http://127.0.0.1:9", claude_code_token=GETTONE, anthropic_api_key="finta")
    assert a._chat_reply("Controlla il log di casa") == "Ok."
    assert a.mem["api"]["speso"] == pytest.approx(.003) and a.mem["claude"]["chiamate"] == 1


def test_se_manca_qualcosa_lo_dice_e_resta_spenta(make_app, app, tmp_path):
    a = make_app({"display": "panel"})
    assert a.domande is None
    a = make_app({"display": "panel", "house_config": str(tmp_path / "niente"), "anthropic_api_key": "finta"})
    assert not a.domande.accese and any("home-assistant_v2.db" in m for _, m in a.logs)
    a = app(claude_code_url="http://127.0.0.1:9", claude_code_token="corto")
    assert not a.domande.accese and any("claude_code_token" in m for _, m in a.logs)
    a = app(claude_code_url="http://127.0.0.1:9", claude_code_token=GETTONE)
    assert "non ci sono riuscito" in a._chat_reply("Ci sono problemi in casa?")
    assert not a.domande._lucchetto.locked()


def test_il_messaggio_per_il_telefono():
    assert domande.da_mandare("Ok.", "Ok.") == "Ok."
    t = domande.da_mandare("Ok.", "*light.una_luce* " + "parola " * 900)
    assert "_" not in t and "*" not in t and len(t) <= domande.LUNGO + 1
