"""La 3.13.1: niente voce se chi ascolta e' fuori (EZ); i ricordi cancellati non tornano (EY)."""
from datetime import datetime, timedelta

import mente
import pytest
from test_app import DAY

BASE = dict(DAY, host="192.168.1.50", voice_player="media_player.studio", presence=["person.mario"],
            voice_kinds=["chat", "say", "me.reminder", "weather.wind"])


def _persone(mario):
    return {"person.mario": {"state": mario, "attributes": {}},
            "person.anna": {"state": "home", "attributes": {}}}


@pytest.mark.parametrize("kind", ["chat", "say", "reminder", "wind"])
@pytest.mark.parametrize("dove,parla", [("home", 1), ("not_home", 0), ("Lavoro", 0), ("unknown", 0)])
def test_voice_only_when_the_listener_is_home(make_app, kind, dove, parla):
    app = make_app(BASE, states=_persone(dove))
    app._say_now("Ciao", kind)
    assert len([s for s, _ in app.services if s == "tts/speak"]) == parla
    assert app.msg["text"] == "Ciao"                       # il testo c'e' comunque


def _richiesta(app):
    return next((r["params"]["messages"][0]["content"] for r in app._night_requests()
                 if r["kind"] == "ricordi"), None)


def test_night_memories_read_only_recent_chats(make_app):
    app = make_app(BASE, states=_persone("home"))
    now = datetime.now()

    def chat(giorni, testo):
        return {"t": (now - timedelta(days=giorni)).strftime("%Y-%m-%dT%H:%M"), "da": "Mario",
                "testo": testo, "risposta": "ok"}
    app.mem["giorni"] = {}
    app.mem["chat"] = [chat(15, "chitarra")]
    assert _richiesta(app) is None                           # niente di nuovo: niente da riscrivere
    app.mem["chat"].append(chat(0, "domenica parto per Bari"))
    app.ricordi.tolti = ["Mario ama il golf."]
    testo = str(_richiesta(app))
    assert "Bari" in testo and "chitarra" not in testo
    assert "Mario ama il golf." in testo


def test_deleted_memories_do_not_come_back():
    r = mente.Ricordi()
    r.add("Mario ama il tennis")
    r.add("Anna studia canto")
    assert r.forget("tennis") == 1
    r = mente.Ricordi(r.to_json(), r.tolti)                  # dopo un riavvio
    assert r.replace([{"testo": "Mario gioca a tennis."}, {"testo": "Anna studia canto."},
                      {"testo": "Anna gioca a tennis."}])
    assert [x["testo"] for x in r.items] == ["Anna studia canto.", "Anna gioca a tennis."]
    r.add("Mario ama il tennis")                             # richiesto di nuovo: vale
    assert r.tolti == [] and len(r.items) == 3


def test_only_deleted_memories_proposed_on_empty_list():
    r = mente.Ricordi(tolti=["Mario ama il tennis."])
    assert r.replace([{"testo": "Mario ama il tennis."}]) and r.items == []


def test_deleted_list_is_saved(make_app):
    app = make_app(BASE, states=_persone("home"))
    app.ricordi.add("Mario ama il tennis")
    app._chat_command("dimentica il tennis")
    assert app.mem["ricordi_tolti"] == ["Mario ama il tennis."]


def test_voice_without_any_person_entity(make_app):
    senza = {k: v for k, v in BASE.items() if k != "presence"}
    app = make_app(senza, states={"sun.sun": {"state": "above_horizon", "attributes": {}}})
    app._say_now("Ciao", "chat")                             # non si sa chi c'e': parla come prima
    assert [s for s, _ in app.services if s == "tts/speak"]
