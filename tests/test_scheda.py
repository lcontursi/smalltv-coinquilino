"""La scheda da 3,5" collegata alla app vera (display: board): casa finta, collegamento vero su 127.0.0.1."""
import asyncio
import copy
import json
import struct
import threading
import time
from types import SimpleNamespace

import protocollo
import pytest
import scheda
from conftest import STATES
from PIL import Image

web = pytest.importorskip("aiohttp.web")
import aiohttp  # noqa: E402

TOKEN = "un-token-di-prova-lungo"
STANZE = [{"name": "Studio", "floor": "Primo piano", "temperature": "sensor.studio", "lights": ["light.a", "light.b"]},
          {"name": "Ingresso", "floor": "Primo piano", "lights": ["switch.cancello"]}]


def stati():
    s = copy.deepcopy(STATES)
    s |= {"light.a": {"state": "off", "attributes": {"friendly_name": "Luce A"}},
          "light.b": {"state": "off", "attributes": {}}, "light.fuori": {"state": "off", "attributes": {}},
          "switch.cancello": {"state": "off", "attributes": {}},
          "sensor.studio": {"state": "20.44", "attributes": {"device_class": "temperature"}},
          "input_boolean.voce": {"state": "off", "attributes": {}}}
    return s


@pytest.fixture
def app(make_app, monkeypatch):
    fatte = []

    def fai(**extra):
        a = make_app({"display": "board", "board_token": TOKEN, "board_rooms": STANZE, "sources": ["casa"],
                      "presence": ["person.mario"], "voice_switch": "input_boolean.voce", "night_start": 0,
                      "night_end": 0, "weather": "weather.casa", **extra}, states=stati())

        def servizio(nome, **k):
            a.services.append((nome, k))
            for e in k["entity_id"] if isinstance(k.get("entity_id"), list) else [k.get("entity_id")]:
                if nome.split("/")[1] in ("turn_on", "turn_off"):
                    a.states[e]["state"] = nome.split("turn_")[1]
        monkeypatch.setattr(a, "call_service", servizio)
        fatte.append(a)
        return a
    yield fai
    for a in fatte:
        a.terminate()


def aspetta(f, secondi=3):
    fine = time.time() + secondi
    while not f() and time.time() < fine:
        time.sleep(.01)
    return f()


def wav(pcm, hz=16000, finta=False):
    n = 0xFFFFFFFF if finta else len(pcm)
    return (b"RIFF" + struct.pack("<I", n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, hz, hz * 2, 2, 16)
            + b"LIST\x04\0\0\0ciao" + b"data" + struct.pack("<I", n) + pcm)


def test_wav():
    assert scheda.da_wav(wav(b"abcd")) == b"abcd" == scheda.da_wav(wav(b"abcde", finta=True))
    assert scheda.da_wav(wav(b"abcd", hz=22050)) is None
    assert scheda.da_wav(b"") is None and scheda.da_wav(wav(b"")) is None and scheda.da_wav(b"ID3" * 20) is None


def test_stato_e_lista_bianca(app):
    a = app(control=["light.*", "switch.*"])
    st = a.board.stato()
    assert st["stanze"] == [["Studio", 20.4, False, ""], ["Ingresso", None, None, ""]]
    assert st["piani"] == [["Primo piano", 2]] and st["persone"] == ["Mario"] and st["voce"] is False
    assert a.control == ["light.a", "light.b"] and a.mcp is None         # il cancello e' uno switch: mai
    assert any("non e' una luce" in m for _, m in a.logs)
    assert any("control e ha_mcp_url non valgono" in m for _, m in a.logs)
    assert "Studio (Primo piano): 20,4°, luci spente" in "\n".join(a._casa_dati())


def test_stanze_dalle_etichette(app):
    a = app()
    a.board.stanze_cfg, a.board.ordine = None, []
    a.modello = json.dumps({"piani": ["Terra", "Primo"], "cose": [
        ["light.a", "Studio", "Primo"], ["sensor.studio", "Studio", "Primo"], ["light.b", "Cucina", "Terra"],
        ["switch.cancello", "Ingresso", "Terra"], ["light.fuori", "", ""]]})
    a.board.leggi_stanze()
    assert [(s["nome"], s["luci"], s["gradi"]) for s in a.board.stanze] == [
        ("Cucina", ["light.b"], None), ("Ingresso", [], None), ("Studio", ["light.a"], "sensor.studio")]
    assert a.control == ["light.a", "light.b"]
    a.modello = "non json"
    a.board.leggi_stanze()
    assert len(a.board.stanze) == 3                                      # una lettura andata male non svuota la casa


def test_luce_solo_della_stanza(app):
    a = app()
    a.board.evento({"t": "luce", "stanza": "Studio", "accesa": True})
    assert aspetta(lambda: a.board.stato()["stanze"][0][2] is True)
    assert [s for s in a.services if s[0].startswith("light")] == [
        ("light/turn_on", {"entity_id": ["light.a", "light.b"]})]
    n = len(a.services)
    a.board.luce("Ingresso", True)
    a.board.luce("light.fuori", True)
    a.board.luce("Nessuna", True)
    for e in ("light.a", "light.b"):
        a.states[e]["state"] = "unavailable"
    a.board.luce("Studio", True)
    assert len(a.services) == n and a.board.stato()["stanze"][0][2] == "muta"


@pytest.mark.parametrize("valore,parla", [("on", True), ("off", False), ("unavailable", False), (None, False)])
def test_voce_solo_se_acceso(app, valore, parla):
    a = app()
    a.states["input_boolean.voce"]["state"] = valore
    a.board._audio = lambda testo: b"ab"
    suoni = []
    a.board._nel_loop = lambda f, *x: suoni.append(x) if x[:1] == ("suono",) else None
    a._say_now("Ciao a tutti", "say")
    assert aspetta(lambda: a.board.frase) and a.board.frase["testo"] == "Ciao a tutti"
    time.sleep(.05)
    assert bool(suoni) is parla and a.board.stato()["voce"] is parla
    assert not [s for s in a.services if s[0].startswith("tts")]
    if parla:
        assert suoni[0][3]()
        a.board.voce(False)
        assert not suoni[0][3]()                                         # spenta a meta' frase: smette


def test_di_notte_zitto_anche_se_interpellato(app):
    a = app(night_start=0, night_end=24)
    a.states["input_boolean.voce"]["state"] = "on"
    assert not a.board._puo_parlare("chat")


def test_voce_senza_interruttore_mai(app):
    a = app(voice_switch=None)
    a.board.voce(True)
    assert not a.board.voce_accesa() and a.services == []


def test_conferma_con_si_e_no(app):
    a = app()
    chieste = []

    def chat(testo, remote=None, reply=None):
        chieste.append(testo)
        if reply:
            a._say_now("Spengo quattro luci?", "chat")
            reply("Spengo quattro luci?", True)
    a._chat_reply = chat
    a.board.domanda_di("spegni tutto")
    d = a.board.stato()["domanda"]
    assert d["testo"] == "Spengo quattro luci?" and a.board.stato()["frase"] is None and not a.board.pensa
    a.board.evento({"t": "risposta", "id": d["id"] - 1, "si": True})     # vecchia: niente
    a.board.evento({"t": "risposta", "id": d["id"], "si": True})
    a.board.evento({"t": "risposta", "id": d["id"], "si": True})         # ripetuta: niente
    assert aspetta(lambda: len(chieste) == 2)
    time.sleep(.05)
    assert chieste == ["spegni tutto", "sì"]


def test_foglio(app):
    a = app()
    voti = []
    a._feedback_on = lambda *x: voti.append(x[0::2])
    a._say_now("Domani piove", "regista")
    f = a.board.frase["id"]
    for _ in range(2):
        a.board.evento({"t": "foglio", "id": f, "gesto": "ricorda"})
    a.board.evento({"t": "foglio", "id": f, "gesto": "basta"})
    assert voti == [("regista", "su")]                                   # lo strappo prima chiede
    a.board.evento({"t": "risposta", "id": a.board.domanda["id"], "si": True})
    assert aspetta(lambda: len(voti) == 2) and voti[1] == ("regista", "giu")
    a._say_now("Sono le otto", "chat")
    a.board.evento({"t": "vista", "id": a.board.frase["id"]})
    assert a.board.frase is None


def test_musica_di_gruppo(app):
    a = app()
    g = {"media_title": "Onda", "group_members": ["media_player.b", "media_player.a"], "volume_level": .4}
    a.states |= {"media_player.a": {"state": "playing", "attributes": g},
                 "media_player.b": {"state": "playing", "attributes": g},
                 "media_player.c": {"state": "paused", "attributes": {"media_title": "Altra"}}}
    m = a.board.stato()["musica"]
    assert (m["titolo"], m["dove"], m["altre"], m["volume"], m["suona"]) == ("Onda", "", 0, 40, True)
    a.board.evento({"t": "volume", "valore": 25})
    a.board.evento({"t": "tocco", "cosa": "musica", "gesto": "pausa"})
    assert a.services == [("media_player/volume_set", {"entity_id": "media_player.b", "volume_level": .25}),
                          ("media_player/media_play_pause", {"entity_id": "media_player.b"})]
    a.board.evento({"t": "tocco", "cosa": "musica", "gesto": "altra"})
    assert a.board.stato()["musica"]["titolo"] == "Altra"


def test_parole_e_audio_da_home_assistant(app, monkeypatch):
    a = app(ha_url="http://casa.test", ha_token="segreto", stt_entity="stt.casa", voice_tts="tts.casa")
    chieste = []

    class R:
        status_code = 200

        def __init__(self, j=None, content=b""):
            self.j, self.content = j, content

        def json(self):
            return self.j

    def get(url, headers, **k):
        chieste.append((url, headers))
        return R({"languages": ["en-US", "it-IT"]}) if "stt" in url else R(content=wav(b"abcd", finta=True))

    def post(url, headers, **k):
        chieste.append((url, headers, k))
        return R({"result": "success", "text": " domani  piove? "}) if "stt" in url else R({"path": "/api/x.wav"})
    monkeypatch.setattr(scheda.requests, "get", get)
    monkeypatch.setattr(scheda.requests, "post", post)
    assert a.board.parole(b"pcm") == "domani piove?"
    assert "language=it-IT" in chieste[1][1]["X-Speech-Content"] and chieste[1][2]["data"] == b"pcm"
    assert a.board._audio("Ciao") == b"abcd"
    o = chieste[2][2]["json"]["options"]
    assert (o["preferred_format"], o["preferred_sample_rate"], o["preferred_sample_channels"]) == ("wav", 16000, 1)
    assert not any("segreto" in m for _, m in a.logs)


def test_senza_riconoscimento_lo_dice(app):
    a = app()
    a.board.ascolta(b"ab")
    assert "non c'è ancora chi capisce" in a.board.frase["testo"]
    a.board.stt = "stt.casa"                                            # c'e', ma mancano ha_url e ha_token
    a.board.ascolta(b"ab")
    assert "non risponde" in a.board.frase["testo"] and not a.board.pensa


def test_senza_chiave_lo_dice(app):
    a = app()
    a.board.domanda_di("come stai?")
    assert "manca la chiave" in a.board.frase["testo"]


def test_token_corto_non_apre(app):
    a = app(board_token="corto")
    assert not getattr(a, "rotte", None) and any("board_token" in m for _, m in a.logs)


def test_la_porta_aspetta_il_meteo(app, monkeypatch):
    monkeypatch.setattr(scheda, "ATTESA_METEO", .3)
    a = app(sources=["meteo"])
    assert not getattr(a, "rotte", None)
    assert aspetta(lambda: getattr(a, "rotte", None))


def test_foto_misure_della_scheda(app):
    a = app()
    nome = a.album.aggiungi(Image.new("RGB", (900, 640), "red"))
    assert a.album.apri(nome).size == scheda.FOTO
    a._photo_show(a.album.apri(nome), nome)
    assert a.board.stato()["foto"] == a.board.pezzi["foto"].id


def test_collegamento_vero(app):
    """La rotta come la apre AppDaemon: /app/{route}, risposta del callback."""
    a = app()
    a.board.foto(Image.new("RGB", scheda.FOTO, "blue"))
    assert aspetta(lambda: getattr(a, "rotte", None))
    sentiti = []
    a.board.ascolta = sentiti.append

    async def prova():
        async def collega(r):
            return await a.rotte["alessio"](r, {})
        srv = web.Application()
        srv.router.add_get("/app/alessio", collega)
        r = web.AppRunner(srv)
        await r.setup()
        sito = web.TCPSite(r, "127.0.0.1", 0)
        await sito.start()
        url = f"http://127.0.0.1:{sito._server.sockets[0].getsockname()[1]}/app/alessio"
        async with aiohttp.ClientSession() as s:
            assert (await s.get(url)).status == 404
            with pytest.raises(aiohttp.WSServerHandshakeError):
                await s.ws_connect(url, origin="http://altro.test")
            w = await s.ws_connect(url)
            await w.send_json({"t": "ciao", "v": 1, "token": "sbagliato", "pezzi": []})
            assert (await w.receive_json())["perche"] == "token" and (await w.receive()).type.name == "CLOSE"
            w = await s.ws_connect(url)
            await w.send_json({"t": "ciao", "v": 1, "token": TOKEN, "pezzi": [], "suono": True})
            assert (await w.receive_json())["t"] == "benvenuto"
            st = await w.receive_json()
            assert st["t"] == "stato" and st["foto"] == a.board.pezzi["foto"].id
            p = await w.receive_json()
            assert (p["t"], p["id"]) == ("pezzo", st["foto"])
            dati = b""
            while len(dati) < p["byte"]:
                dati += (await w.receive_bytes())[16:]
            assert protocollo.zlib.crc32(dati) == p["id"]
            await w.send_json({"t": "luce", "stanza": "Studio", "accesa": True})
            while (m := await asyncio.wait_for(w.receive_json(), 4))["t"] != "stato" or not m["stanze"][0][2]:
                pass
            await w.send_json({"t": "parlato", "byte": 6})
            await w.send_bytes(protocollo.TESTA.pack(b"AL", 1, 3, 0, 0, 6) + b"abcdef")
            for _ in range(200):
                if sentiti:
                    break
                await asyncio.sleep(.01)
            assert sentiti == [b"abcdef"]
            await asyncio.to_thread(a.terminate)
            while (m := await asyncio.wait_for(w.receive(), 4)).type.name == "TEXT":
                pass
            assert m.type.name in ("CLOSE", "CLOSED")
        await r.cleanup()
    asyncio.run(asyncio.wait_for(prova(), 20))


def test_lo_stato_torna_indietro(app):
    """Acceso e subito spento: alla scheda deve arrivare l'ultimo, non quello di mezzo."""
    a = app()
    arrivati = []
    a.board.ferma()
    a.board.loop = SimpleNamespace(is_closed=lambda: False, call_soon_threadsafe=lambda f, *x: arrivati.append(x))
    a.board.ricalcola()
    for v in ("on", "off"):
        a.states["light.a"]["state"] = v
        a.board.ricalcola()
    assert arrivati[-1][0]["stanze"][0][2] is False
    a.board.loop = None


def test_niente_thread_dopo_la_chiusura(app):
    a = app()
    a.terminate()
    assert aspetta(lambda: not [t for t in threading.enumerate() if getattr(t, "_target", None) in (
        a.board._giro, a.board._lavora)])


def test_riserva_della_voce(app, monkeypatch):
    a = app(ha_url="http://casa.test", ha_token="finto", voice_language="Puck", voice_fallback=["Lite", "Riccardo"],
            voices={n: {"tts": f"tts.{n.lower()}", "language": "it-IT"} for n in ("Puck", "Lite", "Riccardo")})
    chieste, guasto, ora = [], {}, [1000.0]

    class R:
        status_code = 200

        def __init__(self, motore):
            self.motore, self.content = motore, wav(motore.encode().ljust(16), finta=True)

        def json(self):
            return {"path": "/" + self.motore}

    def post(url, json, **k):
        chieste.append(json["engine_id"])
        return R(json["engine_id"])

    def get(url, **k):
        m = url.rsplit("/", 1)[1]
        if m in guasto:
            raise guasto[m]
        return R(m)
    monkeypatch.setattr(scheda.requests, "post", post)
    monkeypatch.setattr(scheda.requests, "get", get)
    monkeypatch.setattr(scheda.time, "time", lambda: ora[0])

    def prova():
        chieste.clear()
        return (a.board._audio("Ciao") or b"").strip().decode(), list(chieste)
    assert prova() == ("tts.puck", ["tts.puck"])
    guasto["tts.puck"] = scheda.requests.ConnectionError()                  # frasi finite: la voce dopo
    assert prova() == ("tts.lite", ["tts.puck", "tts.lite"])
    assert prova() == ("tts.lite", ["tts.lite"])                            # per dieci minuti non la riprova
    ora[0] += 601
    guasto["tts.puck"] = scheda.requests.ReadTimeout()                      # senza rete: dritti all'ultima
    assert prova() == ("tts.riccardo", ["tts.puck", "tts.riccardo"])
    ora[0] += 601
    guasto.clear()
    assert prova()[0] == "tts.puck"                                         # e poi torna la sua
    guasto.update({f"tts.{n}": scheda.requests.ConnectionError() for n in ("puck", "lite", "riccardo")})
    assert prova()[0] == "" and prova() == ("", ["tts.riccardo"])           # resta scritta; l'ultima si prova sempre


@pytest.mark.parametrize("dato, nome", [
    ("radio24", "Radio24"), ("Virgin", "Virgin Radio"), ("Radio 24", "Radio24"), (None, None), ("boh", None),
    ({"name": "Mia", "url": "http://esempio.it/r.mp3"}, "Mia"),
    ({"name": "Mia", "url": "https://esempio.it/r.mp3"}, None),
    ({"url": "http://esempio.it/r.mp3"}, None), ({"name": "Mia", "url": "http://" + "x" * 200}, None)])
def test_radio(dato, nome):
    r = scheda.scegli_radio(dato)
    assert [x["nome"] for x in r] == ([nome] if nome else [])


def test_loghi_delle_radio(app, tmp_path):
    f = tmp_path / "mia.png"
    img = Image.new("RGBA", (400, 300))
    img.paste((200, 0, 0, 255), (100, 50, 300, 150))                        # il vuoto intorno si taglia
    img.save(f)
    a = app(board_radio=[{"name": "Mia", "url": "http://esempio.it/r.mp3", "logo": str(f)},
                         {"name": "Rotta", "url": "http://esempio.it/s.mp3", "logo": str(tmp_path / "manca.png")},
                         {"name": "Senza", "url": "http://esempio.it/t.mp3"}])
    s = a.board
    s.fermo.set()                                                           # via i fili della app: qui basta un giro
    s.pezzi.clear()
    s.fermo = SimpleNamespace(is_set=lambda: False, set=lambda: None,
                              wait=lambda t: setattr(s.fermo, "is_set", lambda: True))
    s._loghi()
    p = s.pezzi["logo0"]
    assert (p.largo, p.alto) == (168, 84)
    assert [r["logo"] for r in s._radio()] == [p.id, None, None]


def test_radio_piu_di_una():
    assert [x["nome"] for x in scheda.scegli_radio(["virgin", "boh", "radio24"])] == ["Virgin Radio", "Radio24"]
