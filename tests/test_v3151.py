"""La 3.15.1 (FG): il messaggio citato su Telegram arriva a Claude, i promemoria promessi si salvano
davvero (anche «quando rientro»), niente avviso di casa vuota se il Tado e' gia' in "Fuori casa"."""
import time
from datetime import datetime, timedelta

import coinquilino
import mente
import riscaldamento as rs
from conftest import STATES
from test_app import DAY, Resp
from test_v15 import Now, sent
from test_v30 import mcp_app

AVVISO = "Siete tutti fuori e il riscaldamento è acceso."


class Risposte:
    """Claude finto: una lista di contenuti, uno per chiamata (l'ultimo si ripete)."""

    def __init__(self, monkeypatch, *contenuti):
        self.calls, self.contenuti = [], list(contenuti)
        real = coinquilino.requests.post

        def post(url, **kw):
            if url != coinquilino.API_URL:
                return real(url, **kw)
            self.calls.append(kw["json"])
            c = self.contenuti.pop(0) if len(self.contenuti) > 1 else self.contenuti[0]
            return Resp({"content": c, "usage": {"input_tokens": 10, "output_tokens": 5}})
        monkeypatch.setattr(coinquilino.requests, "post", post)


def frase(t):
    return [{"type": "text", "text": f"<frase>{t}</frase>"}]


def segna(cosa, quando):
    return [{"type": "tool_use", "id": "p1", "name": "salva_promemoria",
             "input": {"cosa": cosa, "quando": quando}}]


def tg(make_app, cube, monkeypatch, mario="home", **kw):
    monkeypatch.setattr(coinquilino.threading, "Thread", Now)
    states = dict(STATES, **{"person.mario": {"state": mario, "attributes": {"friendly_name": "Mario"}}})
    return make_app(dict(DAY, host=cube.host, anthropic_api_key="k", telegram_chats={111: "Zio Mario"},
                         nicknames={"person.mario": "Zio Mario"}, **kw), states=states)


def consegna(app, mid):
    """Home Assistant dice che numero ha preso l'ultimo messaggio mandato."""
    app._tg_bus("telegram_sent", {"chat_id": 111, "message_id": mid,
                                  "message_tag": sent(app)[-1]["message_tag"]}, {})


def scrivi(app, testo, n, cita=None):
    app._tg_bus("telegram_text", dict({"chat_id": 111, "text": testo, "id": n},
                                      **({"reply_to_message_id": cita} if cita else {})), {})


def dati(call):
    return call["messages"][0]["content"]


def test_quoted_message_reaches_claude_and_reminder_is_saved(make_app, cube, monkeypatch):
    c = Risposte(monkeypatch, segna("rimettere il riscaldamento su In casa", "rientro"))
    app = tg(make_app, cube, monkeypatch, mario="not_home")
    app._tg_notify(AVVISO, "riscaldamento")
    consegna(app, 50)
    scrivi(app, "Poi mi ricordi di rimetterlo a posto?", 51, cita=50)
    assert f"sta rispondendo a questo messaggio: «{AVVISO}»" in dati(c.calls[0])
    assert sent(app)[-1]["message"] == \
        "Va bene! Quando rientri a casa ti ricordo: rimettere il riscaldamento su In casa."
    assert app.mem["promemoria"][0]["persona"] == "person.mario"
    app._reminders({})
    assert len(app.mem["promemoria"]) == 1                    # ancora fuori
    app.states["person.mario"]["state"] = "home"
    app._reminders({})
    assert not app.mem["promemoria"]
    assert "ti ricordo: rimettere il riscaldamento su In casa!" in sent(app)[-1]["message"]


def test_recent_alert_is_in_the_conversation_even_without_quoting(make_app, cube, monkeypatch):
    c = Risposte(monkeypatch, frase("Il riscaldamento."))
    app = tg(make_app, cube, monkeypatch)
    app.mem["chat"].append({"t": "2026-01-02T21:11", "da": "Zio Mario", "testo": "ciao", "risposta": "Ecco"})
    app._tg_notify(AVVISO, "riscaldamento")
    scrivi(app, "di cosa parlavi?", 60)
    d = dati(c.calls[0])
    assert "[02/01 21:11] Zio Mario: ciao" in d               # una cosa vecchia si vede che e' vecchia
    assert f"Tu (avviso mandato su Telegram): {AVVISO}" in d
    assert d.index("[02/01 21:11]") < d.index("avviso mandato su Telegram")
    scrivi(app, "e questo?", 61, cita=60)                      # anche i messaggi suoi si possono citare
    assert "sta rispondendo a questo messaggio: «di cosa parlavi?»" in dati(c.calls[1])
    scrivi(app, "e quello?", 62, cita=7)
    assert "non hai piu' il testo" in dati(c.calls[2])


def test_promise_without_saving_is_not_said(make_app, cube, monkeypatch):
    Risposte(monkeypatch, frase("Certo, te lo ricordo dopo cena!"))
    app = tg(make_app, cube, monkeypatch)
    scrivi(app, "poi mi ricordi di rimetterlo a posto?", 70)
    assert sent(app)[-1]["message"].startswith("Non l'ho segnato") and not app.mem["promemoria"]


def test_tool_with_a_time_and_with_an_unclear_one(make_app, cube, monkeypatch):
    fra = (datetime.now() + timedelta(hours=26)).replace(second=0, microsecond=0)
    Risposte(monkeypatch, segna("chiamare Anna", fra.isoformat()), segna("chiamare Anna", "da chiedere"),
             segna("chiamare Anna", "2020-01-01T10:00"))
    app = tg(make_app, cube, monkeypatch)
    scrivi(app, "ricordami di chiamarla", 80)
    assert app.mem["promemoria"][0]["quando"] == fra.isoformat(timespec="minutes")
    for n in (81, 82):
        scrivi(app, "ricordami di chiamarla", n)
        assert sent(app)[-1]["message"].startswith("Quando te lo devo ricordare: chiamare Anna?")
    assert len(app.mem["promemoria"]) == 1


def test_reminder_with_mcp_and_together_with_a_command(make_app, cube, monkeypatch):
    c = Risposte(monkeypatch, segna("spegnere la luce", (datetime.now() + timedelta(days=1)).isoformat()))
    app = mcp_app(make_app, cube)
    assert "ti ricordo: spegnere la luce" in app._chat_reply("ricordami di spegnerla domani")
    assert "salva_promemoria" in [t["name"] for t in c.calls[0]["tools"]] and len(c.calls) == 1


def test_house_command_is_refused_when_not_allowed(make_app, cube, monkeypatch):
    Risposte(monkeypatch, [{"type": "tool_use", "id": "x", "name": "comanda_casa",
                            "input": {"azioni": [{"entita": "light.studio", "cosa": "accendi"}]}}])
    app = tg(make_app, cube, monkeypatch, control=["light.studio"])
    app._chat_reply("accendi la luce", sender="Anna", can_command=False)
    assert not [s for s, _ in app.services if s.startswith("light")]


def test_on_return_needs_a_real_absence(make_app, cube, monkeypatch):
    app = tg(make_app, cube, monkeypatch)
    scrivi(app, "ricordami di innaffiare le piante quando torno a casa", 90)       # gratis, senza Claude
    r = app.mem["promemoria"][0]
    assert r["quando"] == "rientro" and r["cosa"] == "innaffiare le piante"
    app._reminders({})
    app.states["person.mario"]["state"] = "not_home"
    app._reminders({})
    app.states["person.mario"]["state"] = "home"
    app._reminders({})
    assert len(app.mem["promemoria"]) == 1                    # un rimbalzo della presenza
    app.mem["promemoria"][0]["fuori_da"] = time.time() - app.away_minutes * 60 - 1
    app._reminders({})
    assert not app.mem["promemoria"]


def test_parser_new_forms():
    now = datetime(2026, 12, 26, 14, 0)
    assert mente.comando("Poi mi ricordi di chiamare Anna alle 18?", now) == \
        ("promemoria", datetime(2026, 12, 26, 18, 0), "chiamare Anna")
    assert mente.comando("Ricordami di chiudere il gas quando rientro", now) == \
        ("promemoria", "rientro", "chiudere il gas")
    assert mente.comando("mi ricordi che giorno è?", now) is None


def test_no_empty_house_alert_when_already_away():
    def giro(preset):
        r, out = rs.Riscaldamento(), []
        for m in range(200):
            out += r.campione(datetime(2026, 12, 26, 10) + timedelta(minutes=m), acceso=True, preset=preset,
                              in_casa=0)
        return out
    assert giro("away") == []
    assert len(giro("home")) == 1 and len(giro(None)) == 1
