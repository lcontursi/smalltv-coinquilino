"""Le indagini in sola lettura: gli strumenti, quello che non deve uscire, il giro con un modello finto, i guasti."""
import inspect
import json
import os
import sys
import time
from datetime import datetime

import pytest

SIM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "simulatore")
sys.path.insert(0, SIM)

import indagine  # noqa: E402
from cervello import DA_INDAGARE, NIENTE_CHIAVE, Cervello  # noqa: E402
from guasti import CASI, CasaGuasta, giudica  # noqa: E402
from indagine import BREVE, ELENCO, LUNGO, Indagine, NonRiuscita, Strumenti, pulisci  # noqa: E402

ORA = datetime(2027, 1, 2, 18, 30)


def strumenti(caso=None):
    return Strumenti(CasaGuasta(caso, ora=ORA))


def leggi(s, nome, **dati):
    testo, errore = s.usa(nome, dati)
    assert not errore, testo
    return testo


# ------------------------------------------------------------------ quello che non deve uscire
@pytest.mark.parametrize("testo,segreto", [
    ("password: gatto99", "gatto99"), ('"api_key": "abc def"', "abc def"), ("?token=abcd1234&x=1", "abcd1234"),
    ("Authorization: Bearer abcdefgh.ijkl", "abcdefgh"), ("http://tizio:caio@casa/", "caio"),
    ("mac 1a:2b:3c:4d:5e:6f", "2b:3c"),
    ("x sk-ant-abcdefghijkl y", "abcdefghijkl"), ("scrivi a mario@example.com", "mario"),
    ("'latitude': 45.1234", "45.1234"), ("eyJhbGciOi.eyJpc3MiOi.abc", "eyJpc3MiOi"),
    ("wifi_password=ciao-casa", "ciao-casa"), ("access_token = 'zzz9'", "zzz9"),
    ("-----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY-----", "MIIabc"), ("id " + "a1" * 32, "a1a1")])
def test_le_chiavi_non_escono(testo, segreto):
    assert segreto not in pulisci(testo)


def test_il_resto_resta_leggibile():
    t = "2027-01-02 light.lampada_cameretta: connect timeout, attempt 3, 10.0.0.47"
    assert pulisci(t) == t


# ------------------------------------------------------------------ gli strumenti
def test_nessuno_strumento_comanda():
    assert {x["name"] for x in ELENCO} == {"panorama", "cerca", "stato", "storia", "automazioni", "tracce", "registro"}
    for no in ("call_service", "turn_on", "turn_off", "restart"):
        assert no not in inspect.getsource(indagine)
    s = strumenti()
    prima = [(x.nome, x.stato) for x in s.fonte.casa.oggetti]
    for nome in ("call_service", "accendi", "_uno", "usa", "__init__"):
        assert s.usa(nome, {"id": "light.lampada_cameretta"})[1]
    assert prima == [(x.nome, x.stato) for x in s.fonte.casa.oggetti]


@pytest.mark.parametrize("nome,dati", [
    ("cerca", {}), ("cerca", {"parole": ""}), ("cerca", {"parole": 3}), ("cerca", None), ("stato", {"id": "light.boh"}),
    ("storia", {"id": "light.lampada_cameretta", "ore": 0}), ("storia", {"id": "light.lampada_cameretta", "ore": True}),
    ("stato", {"id": "camera.telecamera_ingresso"}),
    ("tracce", {"id": "automation.boh"}), ("registro", {"altro": "x"})])
def test_richieste_sbagliate_si_spiegano(nome, dati):
    testo, errore = strumenti().usa(nome, dati)
    assert errore and testo


def test_identificativi_unici():
    ids = [x["id"] for x in CasaGuasta(ora=ORA).oggetti()]
    assert len(ids) == len(set(ids))


def test_il_log_si_riduce_senza_perdere_gli_errori():
    s = strumenti("scollegata")
    grezzo = "\n".join(s.fonte.registro())
    t = leggi(s, "registro")
    assert len(grezzo) > 500_000 and len(t) < LUNGO + 300
    assert "connect timeout" in t and "volte" in t
    assert "cane-gatto" in grezzo and "cane-gatto" not in t and "abcd1234" not in t
    assert leggi(s, "registro", cerca="non esiste").endswith("Niente.")


def test_di_un_traceback_resta_l_ultima_riga():
    v = indagine.voci(["2027-01-02 10:00:00.123 ERROR (MainThread) [a.b] Rotto", "Traceback (most recent call last):",
                       '  File "x.py", line 1', "ValueError: boh", "2027-01-02 10:00:01.000 INFO (MainThread) [c] ok"])
    assert [x[3] for x in v] == ["Rotto | ValueError: boh", "ok"]


def test_se_non_ci_sta_tutto_lo_dice():
    assert leggi(strumenti(), "cerca", parole="sensore").startswith("ATTENZIONE")


# ------------------------------------------------------------------ i guasti: le prove ci sono, e si raggiungono
def test_scollegata():
    s, i = strumenti("scollegata"), "light.lampada_cameretta"
    assert i in leggi(s, "cerca", parole="lampada della cameretta")
    t = leggi(s, "stato", id=i)
    assert "unavailable" in t and "altri 2 dispositivi dello stesso sistema, 0 non rispondono" in t
    assert "connect timeout" in leggi(s, "registro", cerca="Lampada Cameretta")


def test_rispegne():
    s, i = strumenti("rispegne"), "light.faretti_corridoio"
    assert "automazione: Spegni le stanze vuote" in leggi(s, "storia", id=i)
    assert "binary_sensor.presenza_corridoio" in leggi(s, "automazioni", id=i)
    assert "e' off: vera" in leggi(s, "tracce", id="automation.spegni_stanze_vuote")
    assert "Nessun cambio" in leggi(s, "storia", id="binary_sensor.presenza_corridoio")


def test_batteria():
    s, i = strumenti("batteria"), "light.lampadario_guardaroba"
    assert "| off |" in leggi(s, "stato", id=i)
    assert "binary_sensor.presenza_guardaroba" in leggi(s, "automazioni", id=i)
    assert "unavailable" in leggi(s, "stato", id="binary_sensor.presenza_guardaroba")
    assert " 2\n" in leggi(s, "storia", id="sensor.batteria_sensore_guardaroba", ore=240) + "\n"


def test_niente_guasto():
    assert "| on |" in leggi(strumenti("niente"), "stato", id="light.lampadario_cucina")


# ------------------------------------------------------------------ il giro, con un modello finto
def usa(nome, **dati):
    return {"stop_reason": "tool_use", "usage": {"input_tokens": 1000, "output_tokens": 100}, "content": [
        {"type": "thinking", "thinking": "", "signature": "firma"},
        {"type": "tool_use", "id": f"t{time.monotonic_ns()}", "name": nome, "input": dati}]}


def dice(testo, perche="end_turn"):
    return {"stop_reason": perche, "usage": {"input_tokens": 1000, "output_tokens": 100},
            "content": [{"type": "text", "text": testo}]}


def finto(*risposte):
    viste, coda = [], list(risposte)

    def chiedi(corpo):
        viste.append(json.loads(json.dumps(corpo)))
        return coda.pop(0) if len(coda) > 1 else coda[0]
    return chiedi, viste


FINE = dice("<breve>La lampada è senza corrente.</breve><resoconto>Muta da ieri.</resoconto>")


def test_il_giro_arriva_in_fondo():
    chiedi, viste = finto(usa("cerca", parole="lampada cameretta"), usa("stato", id="light.boh"), FINE)
    i = Indagine(CasaGuasta("scollegata", ora=ORA), chiedi)
    e = i.chiedi("perché?")
    assert e["breve"] == "La lampada è senza corrente." and e["resoconto"] == "Muta da ieri." and e["giri"] == 3
    assert [x["errore"] for x in e["letture"]] == [False, True]
    assert e["costo"] == pytest.approx(3 * (1000 * 2 + 100 * 10) / 1e6)
    # i messaggi si aggiungono soltanto, e il ragionamento torna indietro com'era
    for a, b in zip(viste, viste[1:], strict=False):
        assert b["messages"][:len(a["messages"])] == a["messages"]
    assert viste[1]["messages"][1]["content"][0] == {"type": "thinking", "thinking": "", "signature": "firma"}
    i.chiedi("e adesso?")
    assert viste[-1]["messages"][0]["content"] == "perché?" and len(viste[-1]["messages"]) == 7


def test_il_tetto_di_giri_fa_concludere():
    chiedi, viste = finto(usa("registro"), usa("registro"), FINE)
    Indagine(CasaGuasta(ora=ORA), chiedi, giri=2).chiedi("?")
    assert viste[-1]["messages"][-1]["content"][-1]["text"] == indagine.BASTA
    sempre, viste = finto(usa("registro"))
    i = Indagine(CasaGuasta(ora=ORA), sempre, giri=2)
    with pytest.raises(NonRiuscita):
        i.chiedi("?")
    assert len(viste) == 3 and i.messaggi == []


def test_il_tetto_di_spesa_fa_concludere():
    chiedi, viste = finto(usa("registro"), FINE)
    Indagine(CasaGuasta(ora=ORA), chiedi, spesa=.004).chiedi("?")
    assert viste[1]["max_tokens"] == 1024 and viste[0]["max_tokens"] < 8000
    assert viste[1]["messages"][-1]["content"][-1]["text"] == indagine.BASTA


@pytest.mark.parametrize("perche", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_risposte_non_buone(perche):
    i = Indagine(CasaGuasta(ora=ORA), finto(dice("mezza", perche))[0])
    with pytest.raises(NonRiuscita):
        i.chiedi("?")
    assert i.messaggi == []


def test_risposta_breve_davvero():
    chiedi, _ = finto(dice("<breve>" + "parola " * 60 + "</breve><resoconto>x</resoconto>"))
    b = Indagine(CasaGuasta(ora=ORA), chiedi).chiedi("?")["breve"]
    assert len(b) <= BREVE and b.endswith("parola…")
    assert Indagine(CasaGuasta(ora=ORA), finto(dice("Senza etichette."))[0]).chiedi("?")["breve"] == "Senza etichette."


def test_la_chiave_non_finisce_negli_errori(monkeypatch):
    class R:
        status_code, text = 401, "invalid x-api-key sk-ant-segretissima"
    monkeypatch.setattr("requests.post", lambda *a, **k: R())
    with pytest.raises(NonRiuscita) as e:
        indagine.chiama("sk-ant-segretissima")({})
    assert "segretissima" not in str(e.value)


def test_panorama():
    testo, errore = Strumenti(CasaGuasta("generale")).usa("panorama", {})
    assert not errore and len(testo) < LUNGO
    assert "Zigbee: 5 su 146" in testo and "binary_sensor.presenza_guardaroba" in testo
    assert "sensor.batteria_sensore_camera_ospiti" in testo.split("BATTERIE")[1]
    assert "6000 volte" in testo and "AUTOMAZIONI SPENTE" in testo


def test_panorama_in_una_casa_piena_di_guasti_resta_corto_e_lo_dice():
    casa = CasaGuasta("generale")
    tutti = [{**x, "stato": "unavailable", "sistema": f"sistema {n}"} for n, x in enumerate(casa.oggetti())]
    casa.oggetti = lambda: tutti
    testo = Strumenti(casa).usa("panorama", {})[0]
    assert len(testo) < LUNGO * 1.3 and "ATTENZIONE: qui ci sono" in testo


@pytest.mark.parametrize("caso", CASI)
def test_il_giudice_sa_dire_di_no(caso):
    assert not giudica(caso, {"breve": "Boh, non so.", "resoconto": ""})[0]


# ------------------------------------------------------------------ nel simulatore
def aspetta(prova):
    fine = time.monotonic() + 5
    while not prova() and time.monotonic() < fine:
        time.sleep(.01)
    assert prova()


@pytest.mark.parametrize("frase,si", [
    (CASI["scollegata"]["domanda"], True), (CASI["rispegne"]["domanda"], True), (CASI["batteria"]["domanda"], True),
    (CASI["niente"]["domanda"], True), ("Com'è la cucina?", False), ("Quali finestre sono aperte?", False),
    (CASI["generale"]["domanda"], True), ("Ci sono problemi in casa?", True), ("Nessun problema, grazie", False),
    ("Perche non va?", True), ("Accendi la luce", False)])
def test_quali_domande_sono_indagini(frase, si):
    assert bool(DA_INDAGARE.search(frase)) is si


def test_indagine_dalla_scheda():
    c = Cervello(ritardo=0)
    assert not c.comando("caso", "scollegata")                    # solo nella casa a tre livelli
    c.comando("casa", "vantage")
    assert not c.comando("caso", "boh") and c.comando("caso", "scollegata")
    domanda = {"t": "testo", "testo": CASI["scollegata"]["domanda"]}
    c.evento(domanda)
    assert c.frase["testo"] == NIENTE_CHIAVE
    c.chiedi, viste = finto(usa("cerca", parole="lampada cameretta"), FINE)
    c.evento(domanda)
    aspetta(lambda: c.esito)
    aspetta(lambda: c.frase["testo"] == "La lampada è senza corrente.")
    assert not c.pensa and c.letto()["esito"]["resoconto"] == "Muta da ieri."
    assert "resoconto" not in json.dumps(c.stato())               # alla scheda va solo la risposta breve
    c.comando("caso", "batteria")
    assert c.esito is None and c.indagine is None


def test_se_claude_non_risponde_la_scheda_non_resta_appesa():
    def rotto(corpo):
        raise NonRiuscita("Claude non risponde")
    c = Cervello(ritardo=0)
    c.comando("casa", "vantage")
    c.chiedi = rotto
    c.evento({"t": "testo", "testo": "perché non va la luce?"})
    aspetta(lambda: c.esito)
    aspetta(lambda: not c.pensa and "Non sono riuscito" in (c.frase or {}).get("testo", ""))
