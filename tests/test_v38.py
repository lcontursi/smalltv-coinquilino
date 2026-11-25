"""La 3.8: due istanze insieme. `display: panel` = il personaggio senza cubo (vive nella plancia);
`say_events: false` = l'istanza ignora i coinquilino_say senza destinatario."""
import os

import requests

from test_app import DAY


def no_net(*a, **k):
    raise AssertionError("in modalità pannello non si chiama il cubo")


def test_panel_starts_without_host_and_never_calls_the_cube(make_app, tmp_path, monkeypatch):
    png = tmp_path / "anteprima.png"
    app = make_app(dict(DAY, display="panel", preview=str(png)))
    assert app.panel and app.host is None
    assert not [m for lvl, m in app.logs if lvl == "ERROR"]
    assert any("pronto" in m and "pannello" in m for _, m in app.logs)
    monkeypatch.setattr(requests, "post", no_net)
    monkeypatch.setattr(app._cubo, "get", no_net)
    monkeypatch.setattr(app._cubo, "post", no_net)
    app._show_channel()
    app.preview_at = 0
    app._tick({})
    assert os.path.exists(png)                      # disegna solo per l'anteprima della plancia


def test_panel_without_preview_does_not_draw(make_app, monkeypatch):
    app = make_app(dict(DAY, display="panel"))
    monkeypatch.setattr(app._cubo, "get", no_net)
    app._tick({})
    assert app.next_at > 0


def test_cube_still_needs_host(make_app):
    app = make_app(dict(DAY))
    assert any(lvl == "ERROR" and "host" in m for lvl, m in app.logs)


def test_say_events_off_ignores_untargeted(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, say_events=False), name="cubo")
    app._say_event("coinquilino_say", {"text": "ciao a tutti", "remember": "fatto x"}, {})
    assert "fatto x" not in str(app.mem.get("giorni"))
    app._say_event("coinquilino_say", {"instance": "cubo", "remember": "fatto y"}, {})
    assert "fatto y" in str(app.mem.get("giorni"))


def test_two_instances_keep_separate_memory_and_sensors(make_app, cube):
    a = make_app(dict(DAY, display="panel"))
    b = make_app(dict(DAY, host=cube.host), name="cubo")
    assert a.sensor == "sensor.alessio_dice" and b.sensor == "sensor.cubo_dice"
    assert a.state_sensor != b.state_sensor


# ------------------------------------------------------------------ 3.8.1
def test_talk_switch_defaults_and_switch(make_app, cube):
    app = make_app(dict(DAY, host=cube.host))
    assert app._talks()                                       # Alessio parla
    pg = make_app(dict(DAY, host=cube.host, character="pagine"), name="cubo")
    assert not pg._talks()                                    # il cubo a pagine no, come nella 3.7
    pg.talk_switch = "input_boolean.cubo_parla"
    pg.get_state = lambda e=None, attribute=None: "on" if e == "input_boolean.cubo_parla" else None
    assert pg._talks()
    app.talk_switch = "input_boolean.alessio_parla"
    app.get_state = lambda e=None, attribute=None: "off" if e == "input_boolean.alessio_parla" else None
    assert not app._talks()
    app.queue.append({"kind": "news", "at": __import__("time").time(), "text": "x"})
    app._speak({})
    assert not app.queue                                      # zitto: la coda si svuota


def test_pagine_persona_is_not_alessio(make_app, cube):
    pg = make_app(dict(DAY, host=cube.host, character="pagine"), name="cubo")
    assert "Alessio" not in pg._persona_tpl
    pg2 = make_app(dict(DAY, host=cube.host, character="pagine", persona="Sei Tizia."), name="cubo2")
    assert pg2._persona_tpl == "Sei Tizia."


def test_voice_choice_from_dashboard(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, voice_player="media_player.a", voice_language="it-IT-A",
                        voice_player_select="input_select.alt", voice_select="input_select.voce",
                        voices=["it-IT-A", "it-IT-B"]))
    assert app._voice_choice() == ("media_player.a", "it-IT-A")
    st = {"input_select.alt": "media_player.b", "input_select.voce": "it-IT-B",
          "media_player": {"media_player.a": {}, "media_player.b": {}}}
    app.get_state = lambda e=None, attribute=None: st.get(e)
    assert app._voice_choice() == ("media_player.b", "it-IT-B")
    app.services.clear()
    app._voice_options_fill()
    opts = {kw["entity_id"]: kw["options"] for svc, kw in app.services if svc == "input_select/set_options"}
    assert opts == {"input_select.alt": ["media_player.a", "media_player.b"],
                    "input_select.voce": ["it-IT-A", "it-IT-B"]}
    app.services.clear()
    app._voice("ciao", "chat")
    speak = [kw for svc, kw in app.services if svc == "tts/speak"]
    assert speak and speak[0]["media_player_entity_id"] == "media_player.b" and speak[0]["language"] == "it-IT-B"


def test_panel_preview_is_fast(make_app):
    assert make_app(dict(DAY, display="panel")).preview_secs == 2
    assert make_app(dict(DAY, display="panel", preview_seconds=5)).preview_secs == 5


# ------------------------------------------------------------------ 3.9
def test_look_pannello_draws_and_restores_colors(make_app, cube):
    import alessio
    ink = alessio.INK
    try:
        app = make_app(dict(DAY, host=cube.host, look="pannello"))
        assert alessio.LOOK == "pannello"
        for mood in ("happy", "sleep", "tired", "welcome"):
            img = alessio.render(mood, "day", None, "", 3, False)
            assert img.size == (240, 200)
            assert img.getpixel((5, 100))[0] < 40            # fondo scuro, non la cameretta
        img = alessio.render("happy", "day", None, "una frase\nsu due righe", 0, True, more=True)
        assert img.size == (240, 200)
        assert alessio.INK == ink                             # i colori di sempre tornano a posto
        app._tick({})
        assert cube.frames
    finally:
        alessio.LOOK = "cartone"


def test_look_default_is_cartone(make_app, cube):
    import alessio
    make_app(dict(DAY, host=cube.host))
    assert alessio.LOOK == "cartone"


# ------------------------------------------------------------------ 3.10
def test_pannello_cards_photos_night(make_app, cube):
    from datetime import datetime

    from PIL import Image

    import alessio
    import grafici
    try:
        make_app(dict(DAY, host=cube.host, look="pannello"))
        assert grafici.TEMA == "pannello" and grafici.INK != (3, 55, 100)
        card = grafici.temperature([str(h) for h in range(6)], [10, 11, 12, 11, 10, 9], [0] * 6, "x.ttf")
        assert card.getpixel((80, 64))[0] < 80                   # grafico su fondo scuro
        disegno = grafici.disegno(["sfondo celeste", "rett 0 85 160 120 verde", "cerchio 80 14 8 arancione"])
        assert disegno.getpixel((5, 5))[2] > 200                 # i disegni restano su un foglio chiaro
        for img in (alessio.render_card(card, text="una frase\nlunga", more=True),
                    alessio.render_photo(Image.new("RGB", (220, 180), (200, 100, 50))),
                    alessio.render_night(datetime(2026, 11, 25, 2, 10))):
            assert img.size == (240, 200)
            assert img.getpixel((2, 2))[0] < 40                  # fondo scuro, niente cameretta
    finally:
        alessio.LOOK = "cartone"
        grafici.tema("cartone")
    assert grafici.INK == (3, 55, 100)


def test_drawing_hours_zero_means_no_drawings(make_app, cube):
    def prova(ore):
        app = make_app(dict(DAY, host=cube.host, drawing_hours=ore, anthropic_api_key="k"))
        app.last_drawing = app.last_random = app.last_said = 0
        app.chatter = 0
        app._listening = lambda: True
        facts = []
        app.add_fact = lambda kind, **kw: facts.append(kind)
        app._random({})
        return facts
    assert prova(3) == ["disegno"]                     # il controllo: con le ore il disegno c'e'
    assert prova(0) == ["regista"]                     # con 0 mai, parla d'altro
