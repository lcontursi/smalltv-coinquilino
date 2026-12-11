"""La 3.12: avviso quando il cubo non risponde da tanto (EU), lo schermo del tablet non e' una
luce (EQ), le lettere straniere semplificate invece che cancellate (EJ)."""
import coinquilino
from test_app import DAY

TG = {"telegram_chats": {"111": "Luca"}, "owner": "Luca"}


def _notifiche(app, monkeypatch):
    sent = []
    monkeypatch.setattr(app, "_tg_notify", lambda text, kind=None: sent.append(text) or True)
    return sent


def test_cube_alert_after_30_minutes_once(make_app, monkeypatch):
    app = make_app(dict(DAY, host="192.168.1.50", **TG))
    sent = _notifiche(app, monkeypatch)
    app._cubo_muto(now=1000)
    app._cubo_muto(now=1000 + 29 * 60)
    assert sent == []
    app._cubo_muto(now=1000 + 30 * 60)
    app._cubo_muto(now=1000 + 90 * 60)
    assert len(sent) == 1 and "non risponde da 30 minuti" in sent[0]
    app._cubo_risponde()
    assert len(sent) == 2 and "tornato" in sent[1]
    app._cubo_risponde()                    # tornato una volta sola
    assert len(sent) == 2


def test_cube_alert_not_sent_without_warning(make_app, monkeypatch):
    app = make_app(dict(DAY, host="192.168.1.50", **TG))
    sent = _notifiche(app, monkeypatch)
    app._cubo_muto(now=1000)
    app._cubo_risponde()                    # breve caduta: niente "tornato"
    assert sent == []


def test_cube_alert_off(make_app, monkeypatch):
    app = make_app(dict(DAY, host="192.168.1.50", cube_alert_minutes=0, **TG))
    sent = _notifiche(app, monkeypatch)
    app._cubo_muto(now=0)
    app._cubo_muto(now=10 ** 6)
    assert sent == []


def test_cube_without_telegram_passes_the_alert_on(make_app, monkeypatch):
    cubo = make_app(dict(DAY, host="192.168.1.51", telegram_chats={}), name="cubo")
    cubo._cubo_muto(now=0)
    cubo._cubo_muto(now=31 * 60)
    ev, kw = cubo.fired[-1]
    assert ev == "coinquilino_avviso" and kw["da"] == "cubo" and "192.168.1.51" in kw["testo"]
    alessio = make_app(dict(DAY, host="192.168.1.50", **TG))
    sent = _notifiche(alessio, monkeypatch)
    alessio._avviso_arriva("coinquilino_avviso", kw, {})
    assert sent == [kw["testo"]]
    alessio._avviso_arriva("coinquilino_avviso", dict(kw, da="coinquilino"), {})   # il suo: ignorato
    assert len(sent) == 1


def test_tablet_screen_is_not_a_light(make_app):
    app = make_app(dict(DAY, host="192.168.1.50"))
    states = {"light.studio": {"state": "on"}, "light.tablet_screen": {"state": "on"},
              "light.cucina": {"state": "off"}}
    assert set(app._luci_accese(states)) == {"light.studio"}
    assert set(app._luci(states)) == {"light.studio", "light.cucina"}


def test_lights_ignore_option(make_app):
    app = make_app(dict(DAY, host="192.168.1.50", lights_ignore=["light.cucina"]))
    states = {"light.cucina": {"state": "on"}, "light.tablet_screen": {"state": "on"}}
    assert set(app._luci_accese(states)) == {"light.tablet_screen"}


def test_foreign_letters_simplified():
    assert coinquilino.clean("Ponte di Akashi Kaikyō") == "Ponte di Akashi Kaikyo"
    assert coinquilino.clean("Łódź e Ørsted") == "Lódz e Ørsted"   # ó e Ø il cubo le sa disegnare
    assert coinquilino.clean("città già perché") == "città già perché"     # le accentate restano
    assert coinquilino.clean("ciao 🙂 amico") == "ciao amico"              # nessuna lettera base: via


def _night_scheduled(make_app, monkeypatch, args, name="coinquilino"):
    jobs = []
    monkeypatch.setattr(coinquilino.Coinquilino, "run_every",
                        lambda self, cb, *a, **k: jobs.append(k.get("job")), raising=False)
    make_app(args, name=name)
    return "_night_job" in jobs


def test_night_job_runs_for_panel_character(make_app, monkeypatch):
    """3.12.1 (EW): con display: panel il lavoro notturno non partiva, e niente idee su Telegram."""
    assert _night_scheduled(make_app, monkeypatch, dict(DAY, display="panel", anthropic_api_key="k"))
    assert _night_scheduled(make_app, monkeypatch, dict(DAY, host="192.168.1.50", anthropic_api_key="k"), "c2")


def test_night_job_not_for_pages_cube(make_app, monkeypatch):
    from test_v37 import PAGINE
    assert not _night_scheduled(make_app, monkeypatch, dict(DAY, host="192.168.1.50", **PAGINE), "c3")
