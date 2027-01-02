"""Il simulatore della scheda da 3,5": protocollo, cervello finto e server. Solo 127.0.0.1, porta libera."""
import base64
import http.client
import io
import json
import os
import socket
import struct
import sys
import threading
import time
import wave
import zlib

import pytest
from PIL import Image

SIM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "simulatore")
sys.path.insert(0, SIM)

import servi  # noqa: E402
from casa_vantage import ALTOPARLANTI, ZONE, CasaVantage  # noqa: E402
from casona import STANZE, Casona  # noqa: E402
from bocca import Bocca  # noqa: E402
from cervello import FRASI, Cervello  # noqa: E402
from orecchio import Orecchio  # noqa: E402
from protocollo import BLOCCO, TESTA, VERSIONE, Ascolto, Pezzo, Sbagliato, leggi, rgb565, tratti_buoni  # noqa: E402


# ------------------------------------------------------------------ protocollo
@pytest.mark.parametrize("riga", [
    "", "[]", "{", '{"t":"boh"}', '{"t":[]}', '{"t":"risposta","id":1}', '{"t":"risposta","id":true,"si":true}',
    '{"t":"risposta","id":1,"si":"si"}', '{"t":"testo","testo":"' + "a" * 301 + '"}', "[" * 100000])
def test_messaggi_sbagliati(riga):
    with pytest.raises(Sbagliato):
        leggi(riga)


def test_messaggio_buono():
    assert leggi('{"t":"risposta","id":3,"si":false}')["si"] is False


def test_rgb565_byte_alto_per_primo():
    img = Image.new("RGB", (3, 1))
    img.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255)])
    assert rgb565(img) == bytes.fromhex("f80007e0001f")


def test_pezzo_a_blocchi():
    p = Pezzo(Image.effect_noise((300, 214), 80), "foto")
    dati, atteso = b"", 0
    for b in p.blocchi():
        sigla, v, tipo, id_, pos, tot = TESTA.unpack(b[:TESTA.size])
        assert (sigla, v, tipo, id_, pos, tot) == (b"AL", VERSIONE, 1, p.id, atteso, 300 * 214 * 2)
        assert len(b) <= TESTA.size + BLOCCO
        dati += b[TESTA.size:]
        atteso += len(b) - TESTA.size
    assert dati == p.dati and zlib.crc32(dati) == p.id


# ------------------------------------------------------------------ cervello
def cervello():
    detti = []
    return Cervello(detti.append, lambda p: detti.append(p), ritardo=0), detti


def test_voce_solo_se_accesa():
    c, _ = cervello()
    assert c.stato()["voce"] is False
    for strano in (None, "unavailable", "on", 1):
        assert not c.comando("voce", strano)
        c.s["voce"] = strano
        assert c.stato()["voce"] is False
    assert c.comando("voce", True) and c.stato()["voce"] is True


def test_domanda_vecchia_non_fa_niente():
    c, _ = cervello()
    c.comando("domanda")
    prima = c.attesa["id"]
    c.comando("domanda")
    c.evento({"t": "risposta", "id": prima, "si": True})
    assert c.attesa and c.frase is None
    buona = c.attesa["id"]
    c.evento({"t": "risposta", "id": buona, "si": False})
    assert c.attesa is None and c.frase["testo"] == FRASI["ragazzo"]["no"]
    c.evento({"t": "vista", "id": c.frase["id"]})
    c.evento({"t": "risposta", "id": buona, "si": True})             # ripetuta dopo una caduta
    assert c.frase is None


def test_frase_resta_finche_non_e_vista():
    c, _ = cervello()
    c.comando("di", "breve")
    c.evento({"t": "vista", "id": c.frase["id"] - 1})
    assert c.stato()["frase"]
    c.evento({"t": "vista", "id": c.frase["id"]})
    assert c.stato()["frase"] is None


def test_comandi_non_validi():
    c, _ = cervello()
    for nome, v in (("eta", "nonno"), ("ora", 1440), ("ora", True), ("ora", "7"), ("boh", 1), ("eta", []), ("di", None),
                    ("frase", "  ")):
        assert not c.comando(nome, v), (nome, v)


def test_notte_in_ore_per_vivere_senza_rete():
    c, _ = cervello()
    assert c.stato()["notte"] == [1380, 420]
    c.comando("notte_auto", False)
    assert c.stato()["notte"] is None


def test_previsioni_con_la_data():
    c, _ = cervello()
    meteo = c.stato()["meteo"]
    assert meteo["dal"] == time.strftime("%Y-%m-%d") and len(meteo["settimana"]) == 7
    for mx, mn, _cielo, acqua, vento, alba, tramonto in meteo["settimana"]:
        assert mn <= mx and 0 <= acqua <= 100 and vento >= 0 and 0 < alba < tramonto < 1440


# ------------------------------------------------------------------ server
@pytest.fixture
def server():
    s = servi.Server(0, token="prova")
    s.cervello.ritardo = 0
    threading.Thread(target=s.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


class Finta:
    """Una scheda ridotta all'osso."""

    def __init__(self, srv, token="prova", pezzi=(), v=VERSIONE, origine=None, via="/scheda", ciao=None):
        porta = srv.server_address[1]
        self.s = socket.create_connection(("127.0.0.1", porta), timeout=5)
        o = f"Origin: {origine}\r\n" if origine else ""
        self.s.sendall((f"GET {via} HTTP/1.1\r\nHost: 127.0.0.1:{porta}\r\n{o}Upgrade: websocket\r\n"
                        f"Sec-WebSocket-Key: {base64.b64encode(b'0' * 16).decode()}\r\n\r\n").encode())
        self.f = self.s.makefile("rb")
        self.codice = int(self.f.readline().split()[1])
        while self.f.readline().strip():
            pass
        if self.codice == 101:
            self.manda({"t": "ciao", "v": v, "token": token, "pezzi": list(pezzi), **(ciao or {})})

    def manda(self, m):
        d = json.dumps(m).encode()
        n = bytes([0x80 | len(d)]) if len(d) < 126 else b"\xfe" + struct.pack(">H", len(d))
        self.s.sendall(b"\x81" + n + b"\1\2\3\4" + bytes(c ^ (i % 4 + 1) for i, c in enumerate(d)))

    def blocco(self, d):
        self.s.sendall(b"\x82\xfe" + struct.pack(">H", len(d)) + b"\1\2\3\4"
                       + bytes(c ^ (i % 4 + 1) for i, c in enumerate(d)))

    def leggi(self):
        b = self.f.read(2)
        if len(b) < 2 or b[0] & 15 == 8:
            return None
        n = b[1]
        n = struct.unpack(">H", self.f.read(2))[0] if n == 126 else n
        d = self.f.read(n)
        return json.loads(d) if b[0] & 15 == 1 else d

    def fino(self, prova):
        while (m := self.leggi()) is not None:
            if isinstance(m, dict) and prova(m):
                return m
        raise AssertionError("collegamento chiuso")

    def chiudi(self):
        self.f.close()
        self.s.close()


def test_benvenuto_stato_e_immagini(server):
    f = Finta(server)
    assert f.leggi() == {"t": "benvenuto", "v": VERSIONE}
    st = f.leggi()
    assert st["t"] == "stato"
    arrivati = {}
    while set(arrivati) != {st["foto"], st["musica"]["copertina"]} or any(len(v) < n for v, n in arrivati.values()):
        m = f.leggi()
        if isinstance(m, dict):
            arrivati[m["id"]] = (b"", m["byte"])
        else:
            i = TESTA.unpack(m[:TESTA.size])[3]
            arrivati[i] = (arrivati[i][0] + m[TESTA.size:], arrivati[i][1])
    assert all(zlib.crc32(v) == i for i, (v, _) in arrivati.items())
    f.chiudi()


def test_le_immagini_gia_avute_non_si_rimandano(server):
    f = Finta(server, pezzi=[p.id for p in server.cervello.pezzi.values()])
    f.fino(lambda m: m["t"] == "stato")
    server.cervello.comando("umore", "felice")
    assert f.leggi()["umore"] == "felice"
    f.chiudi()


def test_se_la_casa_cambia_mentre_ci_si_collega(server, monkeypatch):
    """Il cambio arriva subito dopo che lo stato e' stato preso: la scheda lo deve ricevere lo stesso."""
    c, vero = server.cervello, server.cervello.stato
    fatto = threading.Event()

    def stato():
        st = vero()
        if not fatto.is_set():
            fatto.set()
            threading.Thread(target=c.comando, args=("umore", "felice"), daemon=True).start()
            time.sleep(.05)
        return st
    monkeypatch.setattr(c, "stato", stato)
    f = Finta(server, pezzi=[p.id for p in c.pezzi.values()])
    assert f.fino(lambda m: m["t"] == "stato")["umore"] == "allegro"
    assert f.fino(lambda m: m["t"] == "stato")["umore"] == "felice"
    f.chiudi()


@pytest.mark.parametrize(("come", "perche"), [({"token": "altro"}, "token"), ({"token": "è"}, "token"),
                                              ({"v": 99}, "versione")])
def test_chi_non_ha_il_token_resta_fuori(server, come, perche):
    f = Finta(server, **come)
    assert f.leggi() == {"t": "errore", "perche": perche}
    assert f.leggi() is None
    assert not server.schede


def test_prima_del_ciao_non_si_comanda(server):
    f = Finta(server, token="altro")
    f.leggi()
    server.cervello.comando("domanda")
    assert server.cervello.registro == []


def test_un_messaggio_storto_non_fa_cadere(server):
    f = Finta(server)
    f.fino(lambda m: m["t"] == "stato")
    f.manda({"t": "risposta", "id": "x"})
    assert f.fino(lambda m: m["t"] == "errore")
    f.manda({"t": "testo", "testo": "che tempo fa?"})
    assert f.fino(lambda m: m["t"] == "stato" and m["frase"])["frase"]["testo"] == FRASI["ragazzo"]["risposta"]
    f.chiudi()


def test_dopo_una_caduta_arriva_lo_stato_nuovo(server):
    f = Finta(server)
    f.fino(lambda m: m["t"] == "stato")
    f.chiudi()                                                      # a meta' delle immagini
    server.cervello.comando("cielo", "neve")
    g = Finta(server)
    assert g.fino(lambda m: m["t"] == "stato")["meteo"]["cielo"] == "neve"
    g.chiudi()
    fine = time.time() + 3
    while server.schede and time.time() < fine:
        time.sleep(.02)
    assert not server.schede


def test_solo_questo_pc_e_questa_pagina(server):
    assert server.server_address[0] == "127.0.0.1"
    assert Finta(server, origine="http://altro.example").codice == 403
    porta = server.server_address[1]

    def chiedi(metodo, via, corpo=None, **testate):
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
        c.request(metodo, via, corpo, testate)
        r = c.getresponse()
        dati = r.read()
        c.close()
        return r.status, dati

    assert b'content="prova"' in chiedi("GET", "/")[1]
    assert chiedi("GET", "/", Host="altro.example")[0] == 403
    assert chiedi("GET", "/../servi.py")[0] == chiedi("GET", "/%2e%2e/servi.py")[0] == 404
    buono = json.dumps({"nome": "cielo", "valore": "sole"})
    assert chiedi("POST", "/comando", buono)[0] == 403
    assert chiedi("POST", "/comando", buono, **{"X-Token": "prova"})[0] == 200
    assert chiedi("POST", "/comando", "[]", **{"X-Token": "prova"})[0] == 400
    assert server.cervello.s["cielo"] == "sole"


def test_la_porta_della_scheda_fa_entrare_solo_lei(server):
    token = "token-della-scheda-vera"
    with pytest.raises(ValueError):
        servi.Porta(server, "127.0.0.1", 0, "corto")
    porta = servi.Porta(server, "127.0.0.1", 0, token)
    threading.Thread(target=porta.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
    try:
        for via in ("/", "/index.html", "/registro", "/letto", "/scheda?x"):
            assert Finta(porta, via=via).codice == 404
        assert Finta(porta, token, origine="http://127.0.0.1").codice == 404
        c = http.client.HTTPConnection("127.0.0.1", porta.server_address[1], timeout=5)
        c.request("POST", "/comando", json.dumps({"nome": "cielo", "valore": "sole"}), {"X-Token": token})
        assert c.getresponse().status == 404
        c.close()
        assert server.cervello.s["cielo"] == "pioggia"
        assert Finta(porta, "prova").fino(lambda m: m["t"] == "errore")["perche"] == "token"   # quello della pagina no
        vera = Finta(porta, token)
        vera.fino(lambda m: m["t"] == "stato")
        server.cervello.comando("frase", "Ciao scheda")                       # dalla pagina alla scheda vera
        frase = vera.fino(lambda m: m["t"] == "stato" and m["frase"])["frase"]
        vera.manda({"t": "vista", "id": frase["id"]})
        fine = time.time() + 5
        while server.cervello.frase and time.time() < fine:
            time.sleep(.01)
        assert server.cervello.frase is None
        vera.chiudi()
    finally:
        porta.shutdown()
        porta.server_close()


def test_la_voce_va_solo_a_chi_ha_un_altoparlante(server):
    c, pcm, dette = server.cervello, bytes(range(256)) * 40, []
    c.parla = lambda testo, eta: dette.append((testo, eta)) or pcm
    muta, scheda = Finta(server), Finta(server, token="no")
    assert scheda.fino(lambda m: m["t"] == "errore")
    scheda = Finta(server, ciao={"suono": True})
    for s in (muta, scheda):
        s.fino(lambda m: m["t"] == "stato")
    c.comando("frase", "Zitto")                                       # interruttore spento: nessuna sintesi
    assert scheda.fino(lambda m: m["t"] == "stato" and m["frase"])["frase"]["testo"] == "Zitto" and not dette
    scheda.manda({"t": "voce", "accesa": True})                       # dito sull'altoparlante
    assert scheda.fino(lambda m: m["t"] == "stato" and m["voce"])
    c.comando("frase", "Ciao")
    n = scheda.fino(lambda m: m["t"] == "stato" and m["frase"]["testo"] == "Ciao")["frase"]["id"]
    assert scheda.leggi() == {"t": "suono", "frase": n, "byte": len(pcm)} and dette == [("Ciao", "ragazzo")]
    avuti = b""
    while len(avuti) < len(pcm):
        b = scheda.leggi()
        assert TESTA.unpack(b[:16]) == (b"AL", VERSIONE, 2, n, len(avuti), len(pcm))
        avuti += b[16:]
    assert avuti == pcm
    muta.fino(lambda m: m["t"] == "stato" and m["frase"] and m["frase"]["testo"] == "Ciao")
    c.comando("aereo")
    assert muta.fino(lambda m: m["t"] != "vivo")["t"] == "aereo"      # a chi non suona, niente suono


def _ascolto(pcm, tipo=3, numero=0, salta=0):
    for pos in range(salta, len(pcm), BLOCCO):
        yield TESTA.pack(b"AL", VERSIONE, tipo, numero, pos, len(pcm)) + pcm[pos:pos + BLOCCO]


def _wav(srv, token):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
    c.request("GET", "/ascolto.wav", headers={"X-Token": token})
    r = c.getresponse()
    return r.status, r.read()


def test_il_microfono_arriva_intero_e_si_risponde(server):
    server.cervello.capisci = lambda pcm: "accendi la cucina" if pcm == voce else None
    voce, s = bytes(range(256)) * 50, Finta(server)
    s.fino(lambda m: m["t"] == "stato")
    assert _wav(server, "prova")[0] == 404
    s.manda({"t": "parlato", "byte": len(voce)})
    for b in _ascolto(voce):
        s.blocco(b)
    s.fino(lambda m: m["t"] == "stato" and m["pensa"])
    assert s.fino(lambda m: m["t"] == "stato" and m["frase"])["frase"]["testo"] == FRASI["ragazzo"]["accendi"]
    assert _wav(server, "sbagliato")[0] == 403                # e' una voce vera: solo con il token
    codice, dati = _wav(server, "prova")
    with wave.open(io.BytesIO(dati)) as w:
        assert codice == 200 and w.getframerate() == 16000 and w.readframes(w.getnframes()) == voce
    s.chiudi()


def test_se_non_capisce_lo_dice():
    visti, c = [], Cervello(ritardo=0)
    c.manda = visti.append
    c.ascoltato(b"\0\0" * 100)
    limite = time.time() + 3
    while not c.frase and time.time() < limite:
        time.sleep(.01)
    assert visti[0]["pensa"] and "non so ancora capire" in c.frase["testo"] and not c.pensa


@pytest.mark.parametrize("come", [{"tipo": 2}, {"numero": 5}, {"salta": BLOCCO}])
def test_microfono_a_pezzi_sbagliati_si_butta(server, come):
    voce, s = b"\1\2" * 5000, Finta(server)
    s.fino(lambda m: m["t"] == "stato")
    s.manda({"t": "parlato", "byte": len(voce)})
    for b in _ascolto(voce, **come):
        s.blocco(b)
    s.manda({"t": "testo", "testo": "ciao"})                  # il collegamento resta buono
    s.fino(lambda m: m["t"] == "stato" and m["frase"])
    assert server.cervello.ascolto is None
    s.chiudi()


FINTO = """import json, struct, sys
while len(n := sys.stdin.buffer.read(4)) == 4:
    d = sys.stdin.buffer.read(struct.unpack('<I', n)[0])
    if d == b'muori!':
        sys.exit()
    print(json.dumps({'testo': 'piove?' if d == b'1234' else ''}), flush=True)
"""


def test_l_orecchio_risponde_e_se_cade_riparte():
    o = Orecchio("", [sys.executable, "-c", FINTO])           # Whisper vero non serve: si prova il collegamento
    try:
        assert o(b"1234") == "piove?" and o(b"12") is None
        assert o(b"muori!") is None and o(b"1234") == "piove?"
    finally:
        o.chiudi()
    assert Orecchio("", ["programma-che-non-c-e"])(b"1234") is None


def test_la_bocca_passa_il_testo_e_riceve_la_voce():
    eco = ("import sys,struct,json,base64\nwhile len(n := sys.stdin.buffer.read(4)) == 4:\n"
           "    d = sys.stdin.buffer.read(struct.unpack('<I', n)[0])\n"
           "    print(json.dumps({'testo': '' if d == b'muta' else base64.b64encode(d).decode()}), flush=True)\n")
    b = Bocca("", [sys.executable, "-c", eco])                # Piper vero non serve: si prova il collegamento
    try:
        assert b("È così", "bimbo") == "È così".encode() and b("muta") is None
    finally:
        b.chiudi()
    assert Bocca("", ["programma-che-non-c-e"])("ciao") is None


def test_parole_non_capite():
    c = Cervello(ritardo=0, capisci=lambda pcm: None)
    c.ascoltato(b"\0\0" * 100)
    limite = time.time() + 3
    while not c.frase and time.time() < limite:
        time.sleep(.01)
    assert "Non ho capito" in c.frase["testo"] and c.letto()["capito"] == "niente"


def test_microfono_troppo_lungo():
    for n in (0, -2, 3, 480002):
        with pytest.raises(Sbagliato):
            leggi(json.dumps({"t": "parlato", "byte": n}))
    a = Ascolto(4)
    assert a.blocco(TESTA.pack(b"AL", VERSIONE, 3, 0, 0, 4) + b"123456") is None


def test_la_voce_si_ferma_e_non_resta_indietro():
    fuori, via = [], threading.Event()
    c = Cervello()
    c.manda_suono = lambda n, pcm, vale: fuori.append((n, pcm, vale))
    c.parla = lambda testo, eta: (via.wait(5), None if testo == "muta" else testo.encode())[1]
    c.s["voce"] = True
    c.di("prima")
    c.di("seconda")
    via.set()
    fine = time.time() + 5
    while not fuori and time.time() < fine:
        time.sleep(.01)
    time.sleep(.05)
    assert [p for _, p, _ in fuori] == [b"seconda"] and c.frase["testo"] == "seconda"      # la prima e' gia' vecchia
    assert fuori[0][2]()
    c.evento({"t": "voce", "accesa": False})
    assert not fuori[0][2]()
    c.s["voce"] = True
    c.frase = None
    c.di("muta")                                                      # la sintesi non riesce: resta scritta
    while not c.frase and time.time() < fine:
        time.sleep(.01)
    assert c.frase["testo"] == "muta" and len(fuori) == 1


def test_niente_casa_vera_nel_simulatore():
    """Nessuna chiamata a HA, Telegram o cubo. Claude c'e' solo per le indagini, con --chiave (indagine.py)."""
    for cartella, _, nomi in os.walk(SIM):
        for n in nomi:
            if n.endswith((".py", ".js", ".html", ".css")):
                with open(os.path.join(cartella, n), encoding="utf-8") as h:
                    testo = h.read().lower().replace("192.168.4.1", "")       # il portale: uguale per tutte
                for no in ("import requests", "urllib.request", "api.anthropic", "api.telegram", "https://",
                           "192.168."):
                    assert no not in testo, (n, no)

# ------------------------------------------------------------------ gesti
@pytest.mark.parametrize("m", [
    {"t": "foglio", "id": 1, "gesto": "mangia"}, {"t": "foglio", "id": 1},
    {"t": "luce", "stanza": "Cucina", "accesa": "on"},
    {"t": "volume", "valore": 101}, {"t": "volume", "valore": -1}, {"t": "musica_va", "secondi": -5},
    {"t": "disegno", "dove": "fuori", "tratti": [[0, 1, 1]]}, {"t": "disegno", "dove": "amico", "tratti": []},
    {"t": "disegno", "dove": "amico", "tratti": [[3, 1, 1]]}, {"t": "disegno", "dove": "amico", "tratti": [[0, 1]]},
    {"t": "disegno", "dove": "amico", "tratti": [[0, 313, 1]]},
    {"t": "disegno", "dove": "amico", "tratti": [[0, 1.5, 1]]},
    {"t": "disegno", "dove": "amico", "tratti": [[0, True, 1]]}, {"t": "disegno", "dove": "amico", "tratti": ["ciao"]},
    {"t": "disegno", "dove": "amico", "tratti": [[0, 1, 1]] * 201},
    {"t": "disegno", "dove": "amico", "tratti": [[0] + [1, 1] * 1501]}])
def test_gesti_sbagliati(m):
    with pytest.raises(Sbagliato):
        leggi(json.dumps(m))


def test_il_disegno_piu_grande_ci_sta():
    riga = json.dumps({"t": "disegno", "dove": "amico", "tratti": [[2] + [312, 222] * 1500]}, separators=(",", ":"))
    assert leggi(riga)["dove"] == "amico" and len(riga) < servi.MAX_RICEVUTO


def test_puntina_una_volta_sola():
    c, _ = cervello()
    c.di("Domani piove", "meteo")
    for _ in range(3):                                               # ripetuta dopo una caduta
        c.evento({"t": "foglio", "id": c.frase["id"], "gesto": "ricorda"})
    c.evento({"t": "foglio", "id": c.frase["id"] + 99, "gesto": "ricorda"})
    assert c.ricordi == ["Domani piove"]


@pytest.mark.parametrize("si", [True, False])
def test_strappo_chiede_prima(si):
    c, _ = cervello()
    c.di("Domani piove", "meteo")
    c.evento({"t": "foglio", "id": c.frase["id"], "gesto": "basta"})
    assert c.meno == {} and c.attesa["tema"] == "meteo"
    c.evento({"t": "risposta", "id": c.attesa["id"], "si": si})
    assert c.meno == ({"meteo": 1} if si else {}) and c.attesa is None


def test_strappo_senza_argomento_non_chiede():
    c, _ = cervello()
    c.di("Va bene!")
    c.evento({"t": "foglio", "id": c.frase["id"], "gesto": "basta"})
    assert c.attesa is None


def test_luce_solo_nelle_stanze_che_ci_sono():
    c, _ = cervello()
    prima = c.stato()["stanze"]
    c._luce("Cantina", True)
    assert c.stato()["stanze"] == prima
    c._luce("Studio", True)
    assert dict((n, x) for n, _, x in c.stato()["stanze"])["Studio"] is True


def test_volume_disegno_e_bottiglia():
    c, _ = cervello()
    c.evento({"t": "volume", "valore": 70})
    assert c.stato()["musica"]["volume"] == 70
    c.evento({"t": "disegno", "dove": "amico", "tratti": [[0, 1, 1]]})
    assert c.frase["testo"] == FRASI["ragazzo"]["spedito"]
    assert c.comando("bottiglia", None) and tratti_buoni(c.bottiglia["tratti"])
    c.evento({"t": "vista", "id": c.bottiglia["id"]})
    assert c.stato()["bottiglia"] is None


def test_ore_per_due_giorni():
    ore = cervello()[0].stato()["meteo"]["ore"]
    assert len(ore["gradi"]) == len(ore["cielo"]) == 48 and set(ore["cielo"]) <= set("snptg")

# ------------------------------------------------------------------ la casa con centinaia di oggetti
def test_il_riassunto_non_cresce_con_gli_oggetti():
    a, b = Casona(400), Casona(800)
    assert (len(a.oggetti), len(b.oggetti)) == (400, 800)
    assert a.riassunto() == b.riassunto() and len(a.riassunto()) < 1200
    assert a.stanze() == b.stanze() and sum(n for _, n in a.piani()) == len(a.stanze()) == len(STANZE)


def test_la_app_di_oggi_perde_dei_pezzi():
    o = Casona(400).come_oggi()
    assert o["visti"] < o["esposti"] and o["caratteri"] > 6000


def test_letture_mirate():
    c = Casona(400)
    testo, visti, trovati = c.leggi("Cucina")
    assert visti == trovati and testo.count("- names:") == visti and "Salotto" not in testo
    assert "areas: Cucina" in testo and "Segnale" not in testo                # la diagnostica non si legge mai


def test_se_non_ci_sta_tutto_lo_dice():
    testo, visti, trovati = Casona(800).leggi()
    assert visti < trovati and testo.startswith(f"ATTENZIONE: mostrati {visti} oggetti su {trovati}")
    assert len(testo) <= 6000 and testo.count("- names:") == visti == testo.count("  state:")


@pytest.mark.parametrize("domanda,atteso,letto", [
    ("com'è la cucina?", "Cucina: ", True), ("il bagno grande?", "Bagno grande: ", True),
    ("quali finestre sono aperte?", "Finestre aperte: Studio, Bagno grande.", True),
    ("è tutto a posto in casa?", "Da guardare: ", False)])
def test_domande_sulla_casa(domanda, atteso, letto):
    frase, nota = Casona(400).rispondi(domanda)
    assert frase.startswith(atteso) and bool(nota) is letto and len(frase) <= 300


def test_domanda_che_non_riguarda_la_casa():
    assert Casona(400).rispondi("raccontami una storia") is None


def test_casa_grande_nel_cervello():
    c, _ = cervello()
    assert c.stato()["piani"] is None and not c.comando("casa", "5000")
    assert c.comando("casa", "400") and len(c.stato()["stanze"]) == 20
    c._luce("Salotto", True)
    assert dict((x[0], x[2]) for x in c.stato()["stanze"])["Salotto"] is True
    assert c.casona.luci("Salotto")[0] == c.casona.luci("Salotto")[1] > 0
    prima = c.stato()["stanze"]
    c._luce("Soffitta", True)                                                 # niente luci li'
    c._luce("Cantina", True)
    assert c.stato()["stanze"] == prima
    letto = c.letto()
    assert letto["numeri"]["tutti"] == 400 and letto["stato"] < 4096
    assert "riassunto" not in c.stato() and "oggetti" not in json.dumps(c.stato())
    assert c.comando("casa", "piccola") and len(c.stato()["stanze"]) == 6
    assert c.letto() == {"casa": "piccola", "capito": None, "caso": None, "esito": None, "vera": None}


# ------------------------------------------------------------------ tre livelli, Vantage e musica in piu' stanze
def test_vantage_come_lo_crea_l_integrazione():
    c = CasaVantage()
    v = [x for x in c.oggetti if x.sistema == "Vantage"]
    assert len(c.oggetti) == 720 and len(c.nomi()) == len(c.stanze()) == 24
    assert all(not x.classe and x.livello == "ignoto" for x in v if x.dominio == "binary_sensor")
    accese, tutte = c.luci("Taverna")                                          # il gruppo non si conta
    assert tutte == sum(x.dominio == "light" and x.stanza == "Taverna" for x in v) - 1 and accese <= tutte
    assert len(c.riassunto()) < 1300
    fuori = c.leggi()[0]
    assert not any(x in fuori for x in ("Telecamera", "Serratura", "Variabile", "Contatto", "Tutte le luci"))


def test_piu_termometri_un_valore_solo():
    c = CasaVantage()
    t = [float(x.stato) for x in c.oggetti if x.stanza == "Cucina" and x.classe == "temperature"]
    assert len(t) == 2 and min(t) <= c.gradi("Cucina") <= max(t)


def test_vantage_cade_e_torna():
    c = CasaVantage()
    prima = c.stanze()
    c.stacca("Vantage")
    c.stacca("Vantage")                                                       # due volte non perde gli stati di prima
    assert all(x[2] == "muta" for x in c.stanze())
    assert [x[3] for x in c.stanze()] == [x[3] for x in prima]                # un avviso solo per la casa, non 24
    assert all(x[1] is not None for x in c.stanze())                          # i gradi li danno gli altri sensori
    assert "Non risponde: Vantage" in c.riassunto()
    assert c.rispondi("le luci sono spente?")[0].startswith("Non vedo luci accese. In 24 stanze")
    c.accendi("Cantina", True)
    c.stacca("Vantage", False)
    assert c.stanze() == prima


@pytest.mark.parametrize("zona,dove,altre", [
    ("una", "Studio", 0), ("gruppo", "Soggiorno e altre 2 stanze", 0), ("due", "Soggiorno e Cucina", 1),
    ("tutta", "Tutta la casa", 0)])
def test_la_musica_dice_dove(zona, dove, altre):
    c = CasaVantage()
    c.zone(zona)
    m = c.musica()
    assert (m["dove"], m["altre"], m["suona"]) == (dove, altre, True)
    assert len(c.gruppi()) == len(ZONE[zona])


def test_pausa_e_volume_valgono_per_il_gruppo():
    c = CasaVantage()
    c.zone("due")
    c.altra()
    assert c.musica()["dove"] == "Taverna e Palestra"
    vol = {s: c._suono(s).altro["volume"] for s in ALTOPARLANTI}
    c.volume(60)
    assert abs(c.musica()["volume"] - 60) <= 1 and c._suono("Cucina").altro["volume"] == vol["Cucina"]
    dopo = [c._suono(s).altro["volume"] for s in ("Taverna", "Palestra")]
    assert dopo[0] - dopo[1] == vol["Taverna"] - vol["Palestra"]               # la differenza fra le stanze resta
    c.suona(False)
    assert c.musica()["dove"] == "Taverna e Palestra" and not c.musica()["suona"] and c.musica()["altre"] == 1
    assert c._suono("Cucina").stato == "playing"
    c.altra()
    assert c.musica()["dove"] == "Soggiorno e Cucina"


def test_la_casa_vantage_nel_cervello():
    c, _ = cervello()
    assert not c.comando("guasto", True) and not c.comando("zone", "due")      # solo la casa a tre livelli
    assert c.comando("casa", "vantage") and c.comando("zone", "due") and not c.comando("zone", "x")
    cop = c.stato()["musica"]["copertina"]
    assert c.comando("guasto", True) and c.stato()["guasti"] == ["Vantage"]
    assert c.letto()["stato"] < 4096
    for g in ("altra", "avanti", "pausa"):
        c.evento({"t": "tocco", "cosa": "musica", "gesto": g})
    m = c.stato()["musica"]
    assert m["dove"] == "Taverna e Palestra" and not m["suona"] and m["titolo"] == "Acqua alta"
    assert m["copertina"] != cop
    assert c.comando("casa", "piccola") and c.stato()["guasti"] == [] and "dove" not in c.stato()["musica"]


def test_un_riavvio_non_spegne_la_voce(tmp_path):
    file = str(tmp_path / "scelte.json")
    c = Cervello()
    c.riprendi(file)                                     # la prima volta non c'e' niente: voce spenta
    assert c.s["voce"] is False
    c.vera = object()
    for nome, valore in (("eta", "bimbo"), ("casa", "vantage"), ("vera", True)):
        assert c.comando(nome, valore)
    c.evento({"t": "voce", "accesa": True})              # dall'interruttore sulla scheda
    d = Cervello()
    d.vera = object()
    d.riprendi(file)
    assert (d.s["voce"], d.s["eta"], d.s["casa"], d.usa_vera) == (True, "bimbo", "vantage", True)
    (tmp_path / "scelte.json").write_text("rotto", encoding="utf-8")
    Cervello().riprendi(file)
