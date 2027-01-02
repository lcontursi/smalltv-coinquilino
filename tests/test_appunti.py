"""La memoria della casa. Tutto inventato."""
import os
import sys
import time

import pytest

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(QUI), "simulatore")]

from appunti import MASSIMO, Appunti  # noqa: E402
from cervello import Cervello  # noqa: E402
from guasti import CasaGuasta  # noqa: E402
from indagine import ELENCO, Indagine  # noqa: E402


@pytest.fixture
def a(tmp_path):
    return Appunti(str(tmp_path / "casa.md"))


def test_ricorda_e_dimentica(a):
    assert a.righe() == [] and a.davanti("Perché?") == "Perché?"
    assert a.ricorda("il tablet vecchio è il pannello della cucina.") and a.ricorda("il tablet nuovo è in salotto")
    assert not a.ricorda("Il tablet nuovo è in salotto") and not a.ricorda("  ")
    assert a.dimentica("il tablet") == 2 and a.dimentica("la lavatrice") == 0 and len(a.righe()) == 2
    assert "vecchio" in a.dimentica("quella cosa del tablet vecchio") and len(a.righe()) == 1


def test_il_file_scritto_a_mano_resta_com_e(a):
    with open(a.file, "w", encoding="utf-8") as f:
        f.write("# Casa mia\nQuesta riga è un commento.\n\n- Una\n* Due\n")
    a.ricorda("tre")
    with open(a.file, encoding="utf-8") as f:
        testo = f.read()
    assert testo.startswith("# Casa mia\nQuesta riga è un commento.\n\n- Una\n* Due\n- tre (")
    assert "commento" not in a.davanti("?") and "- Due" in a.davanti("?")


def test_troppi_appunti_valgono_gli_ultimi_e_lo_dice(a):
    with open(a.file, "w", encoding="utf-8") as f:
        f.writelines(f"- appunto {n} {'x' * 200}\n" for n in range(60))
    t = a.davanti("Perché?")
    assert len(t) < MASSIMO + 1000 and "appunto 59" in t and "appunto 0 " not in t and "non ci stanno" in t


def test_vanno_all_api_una_volta_e_puliti(a):
    a.ricorda("il citofono ha password: zucca99")
    viste = []

    def chiedi(corpo):
        viste.append([m["content"] for m in corpo["messages"] if m["role"] == "user"])
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text": "<breve>Ok.</breve>"}]}
    i = Indagine(CasaGuasta(None), chiedi, appunti=a)
    i.chiedi("Perché?")
    i.chiedi("E poi?")
    assert "citofono" in viste[0][0] and "zucca99" not in viste[0][0] and viste[1][1] == "E poi?"


def test_il_modello_non_puo_scriverci():
    assert not any("appunt" in x["name"] or "ricorda" in x["name"] for x in ELENCO)


def test_a_voce_nel_simulatore(a):
    c = Cervello()
    c.appunti, detti = a, []
    c.di = detti.append
    c.evento({"t": "testo", "testo": "Alessio, ricordati che la presa blu è della lavatrice"})
    assert "presa blu" in a.righe()[0] and detti == ["Me lo sono segnato."]
    c.evento({"t": "testo", "testo": "dimentica la presa blu"})
    assert a.righe() == [] and "tolto" in detti[1]


def test_con_la_casa_vera_niente_risposte_finte(a):
    class Vera:
        chiuse = 0

        def ripulito(self, t):
            return t
        vela = svela = ripulito

        def usa(self, nome, dati):
            return "light.vera", False

        def chiudi(self):
            self.chiuse += 1

    def chiedi(corpo):
        if len(corpo["messages"]) == 1:
            return {"stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "1", "name": "cerca",
                                                            "input": {"parole": "luci"}}]}
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text":
                "<breve>Una luce.</breve>" + corpo["messages"][-1]["content"][0]["content"]}]}
    c, detti = Cervello(), []
    c.di, c.chiedi = detti.append, chiedi
    assert not c.comando("vera", True) and c.letto()["vera"] is None
    c.vera = Vera()
    assert c.comando("vera", True) and not c.comando("vera", "si")
    c.evento({"t": "testo", "testo": "Alessio, spegni le luci"})
    assert detti == ["La casa vera posso solo leggerla."]
    c.evento({"t": "testo", "testo": "Quante luci sono accese?"})
    fine = time.monotonic() + 5
    while len(detti) < 2 and time.monotonic() < fine:
        time.sleep(.01)
    assert detti[1] == "Una luce." and c.vera.chiuse == 1 and c.esito["letture"][0]["strumento"] == "cerca"
    assert c.comando("casa", "vantage") and not c.usa_vera and c.esito is None
