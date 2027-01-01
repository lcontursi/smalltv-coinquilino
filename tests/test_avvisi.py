"""Gli avvisi di casa della scheda: gas, acqua, cancello aperto. Solo conti, niente Home Assistant."""
import itertools
from datetime import UTC, datetime

import avvisi
import pytest
from avvisi import Avvisi, da_classe, da_opzioni
from test_scheda import app, aspetta  # noqa: F401

ORA = 1_800_000_000


def st(stato, classe=None, nome="Cosa", da=ORA):
    at = {"friendly_name": nome} | ({"device_class": classe} if classe else {})
    return {"state": stato, "attributes": at, "last_changed": datetime.fromtimestamp(da, UTC).isoformat()}


def casa(*regole):
    a = Avvisi(itertools.count(1).__next__)
    a.metti(regole)
    return a


GAS, PORTA = "binary_sensor.gas", "binary_sensor.porta"


def gas(stanza="Cucina"):
    return da_classe(GAS, st("off", "gas"), stanza)


def porta():
    return da_classe(PORTA, st("off", "door"), "")


@pytest.mark.parametrize("e,classe,urgente", [
    (GAS, "gas", True), (GAS, "smoke", True), (GAS, "carbon_monoxide", True), (GAS, "moisture", True),
    ("alarm_control_panel.casa", None, True), (PORTA, "door", False), (PORTA, "garage_door", False),
    (GAS, "motion", None), (GAS, None, None), ("switch.cancello", None, None), ("light.a", None, None)])
def test_cosa_avvisa_da_sola(e, classe, urgente):
    r = da_classe(e, st("off", classe))
    assert (r and r.urgente) == urgente


def test_gas_subito_poi_visto_poi_finito():
    a = casa(gas())
    assert a.giro({GAS: st("off", "gas")}, ORA) == [] and a.mostra() is None
    assert a.giro({GAS: st("on", "gas")}, ORA) == [("Attenzione. Allarme gas: Cucina.", True)]
    m = a.mostra()
    assert (m["titolo"], m["dove"], m["visto"]) == ("Allarme gas", "Cucina", False) and a.da_vedere()
    assert a.giro({GAS: st("on", "gas")}, ORA + 30) == [] and a.mostra() == m        # non si ripete
    assert not a.visto(999) and a.visto(m["id"])
    assert a.mostra() == {**m, "visto": True} and not a.da_vedere()                  # dura: resta il segno
    assert a.in_corso(ORA + 40) == [("Cucina", "Allarme gas")]
    a.giro({GAS: st("off", "gas")}, ORA + 60)
    assert a.mostra() is None and a.in_corso(ORA + 60) == []


def test_finito_senza_che_nessuno_lo_vedesse():
    a = casa(gas(""))
    a.giro({GAS: st("on", "gas", "Gas")}, ORA)
    n = a.mostra()["id"]
    assert a.mostra()["dove"] == ""                                                 # «Allarme gas», «Gas»: no
    a.giro({GAS: st("off", "gas", "Gas")}, ORA + 60)
    assert a.mostra()["id"] == n and a.mostra()["dove"].startswith("Finito alle ") and a.da_vedere()
    assert a.giro({GAS: st("on", "gas", "Gas")}, ORA + 90) == []  # ricomincia: la voce no, per un po'
    assert a.mostra()["id"] == n and a.mostra()["dove"] == "" and len(a.cartelli) == 1
    a.giro({GAS: st("off", "gas", "Gas")}, ORA + 100)
    assert a.visto(n) and a.mostra() is None


@pytest.mark.parametrize("muto", ["unavailable", "unknown", None])
def test_sensore_muto_non_vuol_dire_finito(muto):
    a = casa(gas())
    a.giro({GAS: st("on", "gas", "Sensore gas")}, ORA)
    spento = {GAS: st(muto, "gas", "Sensore gas")} if muto else {}
    a.giro(spento, ORA + 10)
    assert a.da_vedere() and a.in_corso(ORA + 10) and a.muti(ORA + 20) == []
    assert a.muti(ORA + 700) == ["Sensore gas"]
    a.giro({GAS: st("on", "gas", "Sensore gas")}, ORA + 710)
    assert a.muti(ORA + 2000) == [] and len(a.cartelli) == 1


def test_due_insieme_prima_l_ultimo():
    acqua = da_classe("binary_sensor.acqua", st("off", "moisture"), "Bagno")
    a = casa(gas(), acqua)
    a.giro({GAS: st("on", "gas"), "binary_sensor.acqua": st("off", "moisture")}, ORA)
    a.giro({GAS: st("on", "gas"), "binary_sensor.acqua": st("on", "moisture")}, ORA + 5)
    assert a.mostra()["titolo"] == "Acqua a terra" and a.mostra()["dove"] == "Bagno (+1)"
    a.visto(a.mostra()["id"])
    assert a.mostra()["titolo"] == "Allarme gas" and not a.mostra()["visto"]


def test_porta_aperta_una_frase_sola_e_mai_di_notte():
    a, aperta = casa(porta()), {PORTA: st("on", "door", "Cancello")}
    a.giro({PORTA: st("off", "door", "Cancello")}, ORA - 60)
    assert a.giro(aperta, ORA) == [] == a.in_corso(ORA + 599)
    assert a.giro(aperta, ORA + 600, notte=True) == []
    assert a.in_corso(ORA + 601) == [("", "Cancello da chiudere")]                   # ma nel riassunto c'e'
    assert a.giro(aperta, ORA + 7300) == [("Cancello da chiudere: è così da 2 ore.", False)]
    assert a.giro(aperta, ORA + 9000) == [] and a.mostra() is None
    a.giro({PORTA: st("off", "door", "Cancello")}, ORA + 9100)
    assert a.giro({PORTA: st("on", "door", "Cancello", ORA + 9200)}, ORA + 9800)[0][0].endswith("10 minuti.")


def test_all_avvio_non_ripete_le_cose_vecchie():
    a = casa(porta(), gas())
    dette = a.giro({PORTA: st("on", "door", da=ORA - 9000), GAS: st("on", "gas", da=ORA - 9000)}, ORA)
    assert [u for _, u in dette] == [True] and len(a.in_corso(ORA)) == 2             # il gas invece si', sempre


def test_rileggere_le_regole_non_ricomincia_da_capo():
    a = casa(gas())
    a.giro({GAS: st("on", "gas")}, ORA)
    a.visto(a.mostra()["id"])
    a.metti([gas(), porta()])
    assert a.giro({GAS: st("on", "gas"), PORTA: st("off")}, ORA + 600) == [] and a.mostra()["visto"]
    a.metti([porta()])
    assert a.mostra() is None


def test_opzioni():
    regole, errori = da_opzioni([
        GAS, {"entity": "switch.allarme", "state": False, "text": "L'allarme è spento", "minutes": 5},
        {"entity": "sensor.lavatrice", "state": ["end", "finished"], "text": "Lavatrice finita"},
        {"entity": "switch.pompa", "level": "urgente"}, {"entity": "x"}, 7, None,
        {"entity": "lock.porta", "level": "boh", "minutes": "tanti"}], {GAS: st("off", "gas")})
    assert [(r.entita, r.stati, r.minuti, r.urgente) for r in regole] == [
        (GAS, ("on",), 0, True), ("switch.allarme", ("off",), 5, False),
        ("sensor.lavatrice", ("end", "finished"), 0, False), ("switch.pompa", ("on",), 0, True),
        ("lock.porta", ("unlocked",), 0, False)]
    assert len(errori) == 5 and da_opzioni(None, {}) == ([], [])


def test_senza_data_vale_da_adesso():
    assert avvisi._quando({"last_changed": "boh"}, ORA) == ORA == avvisi._quando({}, ORA)
    assert avvisi.durata(20) == "un minuto" and avvisi.durata(3700) == "un'ora"


# ---------------------------------------------------------------- con la app e la scheda
def con_gas(app, **extra):  # noqa: F811
    a = app(board_alerts=[GAS, {"entity": "binary_sensor.acqua", "room": "Studio"}], **extra)
    a.states |= {GAS: st("off", "gas", "Gas"), "binary_sensor.acqua": st("off", "moisture", "Acqua")}
    a.board.leggi_stanze()
    a.board._guarda()
    return a


def test_sulla_scheda(app):  # noqa: F811
    a = con_gas(app)
    a.states[GAS]["state"] = a.states["binary_sensor.acqua"]["state"] = "on"
    a.board.sporca()
    assert aspetta(lambda: a.board.stato()["avviso"])
    s = a.board.stato()
    assert s["fuori"] == ["Allarme gas"] and s["stanze"][0][3] == "acqua a terra" and s["guasti"] == []
    assert "Fuori posto adesso: Allarme gas; Studio: Acqua a terra" in "\n".join(a._casa_dati())
    for _ in range(2):
        a.board.evento({"t": "vista", "id": a.board.stato()["avviso"]["id"]})
    assert a.board.stato()["avviso"]["visto"] and a.services == []                   # solo leggere, mai comandare


@pytest.mark.parametrize("voce,notte,parla", [("on", 0, True), ("off", 0, False), ("unavailable", 0, False),
                                              ("on", 24, False)])
def test_la_voce_segue_l_interruttore_anche_per_il_gas(app, voce, notte, parla):  # noqa: F811
    a = con_gas(app, night_end=notte)
    a.states["input_boolean.voce"]["state"] = voce
    suoni, a.board._audio = [], lambda testo: b"ab"
    a.board._nel_loop = lambda f, *x: suoni.append(x) if x[:1] == ("suono",) else None
    a.states[GAS]["state"] = "on"
    a.board._guarda()
    aspetta(lambda: suoni, 1 if parla else .1)
    assert bool(suoni) is parla and a.board.avvisi.da_vedere()                       # il cartello c'e' sempre
    if parla:
        n = a.board.avvisi.mostra()["id"]
        assert suoni[0][1] == n and suoni[0][3]()
        assert not a.board._puo_parlare("chat")                                     # intanto parla solo lui
        a.board.avvisi.visto(n)
        assert a.board._puo_parlare("chat")


def test_mandato_da_un_automazione(app):  # noqa: F811
    a = app()
    dati = {"text": "Il cancello si è bloccato a metà: va chiuso a mano.", "title": "Cancello bloccato"}
    a._say_event("coinquilino_say", {**dati, "urgent": "avviso"}, {})
    assert a.board.stato()["avviso"] is None and a.board.frase["testo"] == dati["text"]
    a._say_event("coinquilino_say", {**dati, "urgent": True}, {})
    v = a.board.stato()["avviso"]
    assert (v["titolo"], v["dove"]) == ("Cancello bloccato", "") and a.board.frase["testo"] == dati["text"]
    a.board.evento({"t": "vista", "id": v["id"]})
    assert a.board.stato()["avviso"] is None


def test_etichetta_gas_senza_stanza(app):  # noqa: F811
    import json
    a = app(board_alerts=[{"entity": "switch.cancello", "minutes": 0, "text": "Cancello aperto"}])
    a.states[GAS] = st("on", "gas", "Gas")
    a.board.stanze_cfg, a.board.ordine = None, []
    a.modello = json.dumps({"piani": ["Primo"], "cose": [["light.a", "Studio", "Primo"], [GAS, "Centrale", "Primo"]]})
    a.board.leggi_stanze()
    assert [s["nome"] for s in a.board.stanze] == ["Studio"] and a.control == ["light.a"]
    assert set(a.board.avvisi.regole) == {GAS, "switch.cancello"}
    a.board._guarda()
    assert a.board.stato()["avviso"]["dove"] == "Centrale" and a.board.stato()["fuori"] == ["Centrale: Allarme gas"]
