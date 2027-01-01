"""Un Home Assistant finto, solo su 127.0.0.1, per provare la app vera dentro AppDaemon vero.

Parla quello che serve ad AppDaemon (WebSocket e REST), ai comandi, alla sintesi e al riconoscimento vocale.
La casa e' inventata. Serve aiohttp, che arriva insieme ad AppDaemon. Come si usa: LEGGIMI.md.
"""
import argparse
import asyncio
import datetime
import io
import json
import os
import sys
import wave

from aiohttp import WSMsgType, web

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TOKEN = "casa-finta"
PIANI = {"Piano terra": ["Cucina", "Salotto", "Ingresso", "Garage"],
         "Primo piano": ["Studio", "Camera", "Cameretta", "Bagno"], "Mansarda": ["Palestra", "Lavanderia"]}


def casa():
    """{entita': [stato, attributi]} e [[entita', stanza, piano]] per le etichette."""
    st, righe = {}, []

    def metti(e, stato, nome, stanza=None, piano=None, **at):
        st[e] = [stato, {"friendly_name": nome, **at}]
        if stanza:
            righe.append([e, stanza, piano])
    metti("sun.sun", "above_horizon", "Sole", elevation=20)
    metti("zone.home", "2", "Casa", latitude=45.0, longitude=9.0)
    metti("weather.casa", "sunny", "Casa", temperature=12)
    metti("person.mario", "home", "Mario")
    metti("person.anna", "not_home", "Anna")
    metti("input_boolean.voce_alessio", "off", "Voce di Alessio")
    metti("input_text.parla_con_alessio", "", "Parla con Alessio")
    metti("media_player.salotto", "playing", "Salotto", media_title="Onda lunga", media_artist="I Fanali",
          media_duration=214, volume_level=.4, group_members=["media_player.salotto", "media_player.cucina"])
    metti("media_player.cucina", "playing", "Cucina", media_title="Onda lunga", media_artist="I Fanali",
          media_duration=214, volume_level=.3, group_members=["media_player.salotto", "media_player.cucina"])
    metti("switch.cancello", "off", "Cancello")
    metti("switch.allarme", "on", "Allarme")
    metti("binary_sensor.gas", "off", "Gas", device_class="gas")
    righe.append(["binary_sensor.gas", "", ""])                  # senza una stanza, come spesso succede
    metti("binary_sensor.acqua_bagno", "off", "Acqua Bagno", "Bagno", "Primo piano", device_class="moisture")
    metti("binary_sensor.contatto_cancello", "off", "Cancello", device_class="opening")
    i = 0
    for piano, stanze in PIANI.items():
        for s in stanze:
            k, i = s.lower(), i + 1
            metti(f"light.{k}", "on" if i % 3 == 0 else "off", f"Luce {s}", s, piano)
            if i % 2:
                metti(f"light.{k}_2", "off", f"Lampada {s}", s, piano)
            metti(f"sensor.{k}_temperatura", str(17.5 + i * .4), f"Temperatura {s}", s, piano,
                  device_class="temperature", unit_of_measurement="°C")
    return st, righe


def adesso():
    return datetime.datetime.now(datetime.UTC).isoformat()


class Casa:
    def __init__(self, parla=None, capisci=None):
        self.st, self.righe = casa()
        self.parla, self.capisci = parla, capisci
        self.fili, self.comandi, self.audio, self.rotti = {}, [], {}, set()

    def uno(self, e):
        s, at = self.st[e]
        t = adesso()
        return {"entity_id": e, "state": s, "attributes": at, "last_changed": t, "last_updated": t,
                "last_reported": t, "context": {"id": "0", "parent_id": None, "user_id": None}}

    async def evento(self, tipo, dati):
        for ws, n in list(self.fili.items()):
            await ws.send_json({"id": n, "type": "event", "event": {
                "event_type": tipo, "data": dati, "origin": "LOCAL", "time_fired": adesso(), "context": {"id": "0"}}})

    async def cambia(self, e, stato=None, **at):
        prima = self.uno(e) if e in self.st else None
        s = self.st.setdefault(e, ["", {}])
        s[0] = s[0] if stato is None else stato
        s[1] = {**s[1], **at}
        await self.evento("state_changed", {"entity_id": e, "old_state": prima, "new_state": self.uno(e)})

    async def servizio(self, dominio, servizio, dati, bersaglio):
        ids = {**dati, **(bersaglio or {})}.get("entity_id") or []
        ids = [ids] if isinstance(ids, str) else ids
        self.comandi.append([f"{dominio}.{servizio}", ids, {k: v for k, v in dati.items() if k != "entity_id"}])
        for x in list(ids) if dominio == "media_player" else []:          # un gruppo si muove insieme
            ids = list(dict.fromkeys([*ids, *self.st.get(x, ["", {}])[1].get("group_members", [])]))
        await asyncio.sleep(.25)                                  # una luce vera ci mette un attimo
        for e in [x for x in ids if x in self.st and x not in self.rotti]:
            if servizio in ("turn_on", "turn_off"):
                await self.cambia(e, servizio[5:])
            elif servizio == "volume_set":
                await self.cambia(e, volume_level=dati["volume_level"])
            elif servizio == "media_play_pause":
                await self.cambia(e, "paused" if self.st[e][0] == "playing" else "playing")
            elif servizio == "media_next_track":
                await self.cambia(e, media_title="Via del Mare")
            elif servizio == "set_value":
                await self.cambia(e, dati.get("value", ""))

    # ---------------------------------------------------------------- WebSocket
    async def ws(self, request):
        ws = web.WebSocketResponse(max_msg_size=0)
        await ws.prepare(request)
        await ws.send_json({"type": "auth_required", "ha_version": "2026.12.2"})
        m = await ws.receive_json()
        if m.get("access_token") != TOKEN:
            await ws.send_json({"type": "auth_invalid", "message": "no"})
            return ws
        await ws.send_json({"type": "auth_ok", "ha_version": "2026.12.2"})
        try:
            async for g in ws:
                if g.type != WSMsgType.TEXT:
                    break
                m, r = json.loads(g.data), None
                t = m["type"]
                if t == "ping":
                    await ws.send_json({"id": m["id"], "type": "pong"})
                    continue
                if t == "subscribe_events":
                    self.fili[ws] = m["id"]
                elif t == "get_config":
                    r = {"state": "RUNNING", "time_zone": "Europe/Rome", "latitude": 45.0, "longitude": 9.0,
                         "elevation": 100, "version": "2026.12.2", "components": [],
                         "unit_system": {"temperature": "°C"},
                         "location_name": "Casa finta", "currency": "EUR", "country": "IT", "language": "it"}
                elif t == "get_states":
                    r = [self.uno(e) for e in self.st]
                elif t == "get_services":
                    vuoto = {"name": "", "description": "", "fields": {}}
                    r = {d: {s: vuoto for s in ss} for d, ss in {
                        "light": ["turn_on", "turn_off"], "input_boolean": ["turn_on", "turn_off"],
                        "switch": ["turn_on", "turn_off"], "input_text": ["set_value"],
                        "media_player": ["volume_set", "media_play_pause", "media_next_track", "media_seek"]}.items()}
                elif t == "call_service":
                    asyncio.ensure_future(self.servizio(m["domain"], m["service"], m.get("service_data") or {},
                                                        m.get("target")))
                    r = {"context": {"id": "0"}, "response": None}
                await ws.send_json({"id": m["id"], "type": "result", "success": True, "result": r})
        finally:
            self.fili.pop(ws, None)
        return ws

    # ---------------------------------------------------------------- REST
    async def template(self, request):
        t = (await request.json())["template"]
        if "label_entities" not in t:
            return web.Response(text="")
        return web.Response(text=json.dumps({"piani": list(PIANI), "cose": self.righe}, ensure_ascii=False))

    async def stato(self, request):
        e = request.match_info["e"]
        if request.method == "POST":
            m = await request.json()
            await self.cambia(e, str(m["state"]), **(m.get("attributes") or {}))
        return web.json_response(self.uno(e)) if e in self.st else web.json_response({}, status=404)

    async def tts_url(self, request):
        m = await request.json()
        o = m.get("options") or {}
        if (o.get("preferred_format"), o.get("preferred_sample_rate")) != ("wav", 16000) or not self.parla:
            return web.json_response({"error": "no"}, status=400)
        n = str(len(self.audio))
        self.audio[n] = m["message"]
        return web.json_response({"url": "", "path": f"/api/tts_proxy/{n}.wav"})

    async def tts_audio(self, request):
        pcm = await asyncio.to_thread(self.parla, self.audio[request.match_info["n"]], "ragazzo")
        f = io.BytesIO()
        with wave.open(f, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(pcm or b"")
        b = bytearray(f.getvalue())
        b[4:8] = b[40:44] = b"\xff\xff\xff\xff"                   # quello vero lo manda mentre lo crea: lunghezze finte
        return web.Response(body=bytes(b), content_type="audio/wav")

    async def stt(self, request):
        if request.method == "GET":
            return web.json_response({"languages": ["en", "it"], "formats": ["wav"], "codecs": ["pcm"]})
        pcm = await request.read()
        testo = await asyncio.to_thread(self.capisci, pcm) if self.capisci else ""
        return web.json_response({"text": testo or "", "result": "success"})

    async def prova(self, request):
        """Per chi prova: GET = comandi ricevuti; POST {"entita", "stato", "attributi"} = la casa cambia da sola,
        POST {"evento", "dati"} = un evento, per esempio coinquilino_say."""
        if request.method == "POST":
            m = await request.json()
            if "evento" in m:
                await self.evento(m["evento"], m["dati"])
                return web.json_response({})
            (self.rotti.add if m.get("rotta") else self.rotti.discard)(m["entita"])
            await self.cambia(m["entita"], m.get("stato"), **(m.get("attributi") or {}))
        return web.json_response(self.comandi, dumps=lambda x: json.dumps(x, ensure_ascii=False))

    def app(self):
        @web.middleware
        async def chiave(request, handler):
            if request.path not in ("/api/websocket", "/prova") and not request.path.startswith("/api/tts_proxy") \
                    and request.headers.get("Authorization") != f"Bearer {TOKEN}":
                return web.Response(status=401)
            return await handler(request)
        a = web.Application(middlewares=[chiave], client_max_size=2 ** 20)
        a.add_routes([web.get("/api/websocket", self.ws), web.post("/api/template", self.template),
                      web.get("/api/", lambda r: web.json_response({"message": "API running."})),
                      web.route("*", "/api/states/{e}", self.stato), web.post("/api/tts_get_url", self.tts_url),
                      web.get("/api/tts_proxy/{n}.wav", self.tts_audio), web.route("*", "/api/stt/{e}", self.stt),
                      web.route("*", "/prova", self.prova)])
        return a


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Home Assistant finto")
    p.add_argument("--porta", type=int, default=8123)
    p.add_argument("--orecchio", metavar="CARTELLA", help="Whisper, per capire le parole: vedi orecchio.py")
    a = p.parse_args()
    from orecchio import Orecchio
    from voce import parla
    web.run_app(Casa(parla, Orecchio(a.orecchio) if a.orecchio else None).app(), host="127.0.0.1", port=a.porta)
