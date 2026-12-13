"""La 3.13 (EV): Alessio guarda il riscaldamento, stima il gas e avvisa. Non comanda mai."""
from datetime import datetime, timedelta

import riscaldamento as rs
from test_app import DAY

TG = {"telegram_chats": {"111": "Mario"}, "owner": "Mario"}
CL = "climate.termostato"
H = {"heating": {"climate": CL, "people": ["person.mario", "person.anna"]}}


def _stati(mode="heat", azione="heating", obiettivo=19.5, mario="home", anna="home", dentro=19.0):
    return {
        CL: {"state": mode, "attributes": {"hvac_action": azione, "temperature": obiettivo,
                                           "current_temperature": dentro}},
        "person.mario": {"state": mario, "attributes": {}},
        "person.anna": {"state": anna, "attributes": {}},
        "weather.casa": {"state": "cloudy", "attributes": {"temperature": 5.0}},
    }


def _app(make_app, monkeypatch, **kw):
    app = make_app(dict(DAY, host="192.168.1.50", weather="weather.casa", **TG, **H), states=_stati(**kw))
    sent = []
    monkeypatch.setattr(app, "_tg_notify", lambda text, kind=None: sent.append(text) or True)
    return app, sent


def _giro(app, inizio, minuti):
    for m in range(minuti + 1):
        app._risc_turn(now=inizio + timedelta(minutes=m))


T0 = datetime(2026, 12, 14, 10, 0)


def test_estimate_formula():
    assert rs.stima(19.4, 10.5) == (3.6, 4.2, 5.1)      # (19,4 − 10,5 − 3) × 0,61 / 0,72 / 0,86
    assert rs.stima(15, 14) == (0.0, 0.0, 0.0)            # caldo fuori: niente gas
    assert rs.stima(None, 5) is None


def test_never_commands_anything(make_app, monkeypatch):
    app, sent = _app(make_app, monkeypatch, mario="not_home", anna="not_home")
    _giro(app, T0, 200)
    assert sent                                           # avvisa...
    assert not [s for s, _ in app.services if s.startswith("climate")]   # ...ma non tocca niente


def test_no_alert_with_people_at_home_even_if_target_high(make_app, monkeypatch):
    app, sent = _app(make_app, monkeypatch, obiettivo=24)
    _giro(app, T0, 300)
    assert sent == []


def test_empty_house_alert_only_when_heating_on(make_app, monkeypatch):
    app, sent = _app(make_app, monkeypatch, mario="not_home", anna="not_home")
    _giro(app, T0, 59)
    assert sent == []
    _giro(app, T0 + timedelta(minutes=60), 30)
    assert len(sent) == 1 and "tutti fuori" in sent[0]
    app2, sent2 = _app(make_app, monkeypatch, mode="off", mario="not_home", anna="not_home")
    _giro(app2, T0, 120)
    assert sent2 == []


def test_unknown_people_do_not_count_as_away(make_app, monkeypatch):
    app, sent = _app(make_app, monkeypatch, mario="unknown", anna="unknown")
    _giro(app, T0, 120)
    assert sent == []


def test_away_preset_with_people_at_home():
    r = rs.Riscaldamento()
    out = []
    for m in range(20):
        out += r.campione(T0 + timedelta(minutes=m), acceso=True, preset="away", in_casa=2)
    assert len(out) == 1 and "Fuori casa" in out[0]


def test_no_alerts_at_night_then_in_the_morning():
    r = rs.Riscaldamento()
    out = []
    for m in range(180):
        out += r.campione(T0 + timedelta(minutes=m), acceso=True, in_casa=0, notte=True)
    assert out == []
    assert r.campione(T0 + timedelta(minutes=181), acceso=True, in_casa=0)


def test_daily_summary_and_memory(make_app, monkeypatch):
    app, _ = _app(make_app, monkeypatch, dentro=19.0)
    _giro(app, datetime(2026, 12, 13, 0, 0), 24 * 60 - 1)
    _giro(app, datetime(2026, 12, 14, 0, 0), 60)
    g = app.risc.giorno("2026-12-13")
    assert abs(g["dentro"] - 19.0) < 0.01 and abs(g["fuori"] - 5.0) < 0.01
    assert g["gas"] == (6.7, 7.9, 9.5)                    # (19 − 5 − 3) × k
    assert abs(g["ore"] - 24) < 0.1
    testo = app.risc.testo(datetime(2026, 12, 14, 1, 0))
    assert "Ieri: gas stimato circa 7.9 Smc" in testo and "stima" in testo
    r2 = rs.Riscaldamento(stato=app.mem["riscaldamento"])          # sopravvive al riavvio
    assert r2.giorno("2026-12-13")["gas"] == g["gas"]


def test_context_only_when_asked(make_app, monkeypatch):
    app, _ = _app(make_app, monkeypatch)
    _giro(app, datetime.now() - timedelta(minutes=30), 30)
    assert "Riscaldamento" in "\n".join(app._context(chat_text="quanto gas abbiamo consumato?"))
    assert "Riscaldamento" not in "\n".join(app._context(chat_text="come stai?"))


def test_off_without_heating_option(make_app):
    app = make_app(dict(DAY, host="192.168.1.50", **TG))
    assert app.risc is None


def test_indoor_is_mean_of_room_sensors(make_app, monkeypatch):
    stati = dict(_stati(dentro=25.0), **{"sensor.a": {"state": "18", "attributes": {}},
                                          "sensor.b": {"state": "20", "attributes": {}},
                                          "sensor.c": {"state": "unavailable", "attributes": {}}})
    h = {"heating": dict(H["heating"], indoor=["sensor.a", "sensor.b", "sensor.c"])}
    app = make_app(dict(DAY, host="192.168.1.50", weather="weather.casa", **TG, **h), states=stati)
    _giro(app, T0, 10)
    assert abs(app.risc.giorno(T0.date().isoformat())["dentro"] - 19.0) < 0.01


def test_outdoor_from_a_weather_entity(make_app, monkeypatch):
    stati = dict(_stati(), **{"weather.altro": {"state": "sunny", "attributes": {"temperature": 2.0}}})
    h = {"heating": dict(H["heating"], outdoor="weather.altro")}
    app = make_app(dict(DAY, host="192.168.1.50", weather="weather.casa", **TG, **h), states=stati)
    _giro(app, T0, 10)
    assert abs(app.risc.giorno(T0.date().isoformat())["fuori"] - 2.0) < 0.01
