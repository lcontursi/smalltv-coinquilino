"""La 3.14: ogni voce col suo motore, e una voce di riserva se il motore non risponde."""
import coinquilino
from test_app import DAY

VOCI = {"Gemini": {"tts": "tts.gemini", "language": "it-IT", "options": {"voice": "leda", "style": "allegro"}},
        "Elsa": {"tts": "tts.edge", "language": "it-IT-ElsaNeural", "options": {"pitch": "+25Hz"}}}
BASE = dict(DAY, host="192.168.1.50", voice_player="media_player.studio", voice_kinds=["chat"],
            voices=VOCI, voice_language="Gemini")
HA = {"ha_mcp_url": "http://192.168.1.10:8123/api/mcp", "ha_mcp_token": "finto", "voice_fallback": "Elsa"}


class _R:
    def __init__(self, code=200, content=b"x" * 5000):
        self.status_code, self.content = code, content

    def json(self):
        return {"path": "/api/tts_proxy/x.mp3"}


class _Subito:
    """Thread che gira subito: i test non aspettano."""
    def __init__(self, target, args=(), daemon=None):
        self.f = lambda: target(*args)

    def start(self):
        self.f()


def _app(make_app, monkeypatch, audio, **kw):
    app = make_app(dict(BASE, **HA, **kw))
    chiesti = []
    monkeypatch.setattr(coinquilino.threading, "Thread", _Subito)
    monkeypatch.setattr(coinquilino.requests, "post", lambda u, **k: chiesti.append((u, k["json"])) or _R())
    monkeypatch.setattr(coinquilino.requests, "get", lambda u, **k: audio)
    return app, chiesti


def _detto(app):
    return [kw for s, kw in app.services if s == "tts/speak"]


def test_named_voice_uses_its_own_engine(make_app):
    app = make_app(BASE)                                     # senza riserva: parla e basta
    app._voice("Ciao", "chat")
    kw = _detto(app)[0]
    assert (kw["entity_id"], kw["language"]) == ("tts.gemini", "it-IT")
    assert kw["options"] == {"voice": "leda", "style": "allegro"}


def test_main_voice_when_audio_is_ready(make_app, monkeypatch):
    app, chiesti = _app(make_app, monkeypatch, _R())
    app._voice("Ciao", "chat")
    url, body = chiesti[0]
    kw = _detto(app)[0]
    assert url == "http://192.168.1.10:8123/api/tts_get_url" and kw["entity_id"] == "tts.gemini"
    # stessa frase, lingua e opzioni: tts/speak la trova in cache e non la paga due volte
    assert (body["message"], body["language"], body["options"]) == (kw["message"], kw["language"], kw["options"])


def test_fallback_when_engine_fails_then_retries(make_app, monkeypatch):
    app, chiesti = _app(make_app, monkeypatch, _R(code=500, content=b""))
    app._voice("Uno", "chat")
    app._voice("Due", "chat")
    assert [k["entity_id"] for k in _detto(app)] == ["tts.edge", "tts.edge"]
    assert _detto(app)[0]["options"] == {"pitch": "+25Hz"}
    assert len(chiesti) == 1                                 # per 10 minuti non riprova
    assert "finto" not in str(app.logs)
    monkeypatch.setattr(coinquilino.requests, "get", lambda u, **k: _R())
    app._voce_giu = {}
    app._voice("Tre", "chat")
    assert _detto(app)[-1]["entity_id"] == "tts.gemini"


def test_menu_shows_the_names(make_app):
    app = make_app(dict(BASE, voice_select="input_select.voce"))
    app.services.clear()
    app._voice_options_fill()
    opts = [kw["options"] for s, kw in app.services if s == "input_select/set_options"]
    assert opts == [["Gemini", "Elsa"]]


def test_fallbacks_are_tried_in_order(make_app, monkeypatch):
    voci = {"Gemini": VOCI["Gemini"], "Lite": {"tts": "tts.lite", "language": "it-IT"}, "Elsa": VOCI["Elsa"]}
    app, _ = _app(make_app, monkeypatch, _R(), voices=voci)
    app.voice_fallback = ["Lite", "Elsa"]
    finite, provate = {"Gemini"}, []

    def prepara(text, nome):
        provate.append(nome)
        return "audio non generato" if nome in finite else None
    monkeypatch.setattr(app, "_voice_prepara", prepara)
    app._voice("Uno", "chat")
    finite.add("Lite")                                       # finisce anche la quota della seconda
    app._voice("Due", "chat")
    app._voice("Tre", "chat")
    assert [k["entity_id"] for k in _detto(app)] == ["tts.lite", "tts.edge", "tts.edge"]
    assert provate == ["Gemini", "Lite", "Lite"]             # chi ha appena fallito non si riprova


def test_fallback_option_one_or_many(make_app):
    assert make_app(dict(BASE, voice_fallback="Elsa")).voice_fallback == ["Elsa"]
    assert make_app(dict(BASE, voice_fallback=["Lite", "Elsa"])).voice_fallback == ["Lite", "Elsa"]
    assert make_app(BASE).voice_fallback == []
