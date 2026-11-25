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
