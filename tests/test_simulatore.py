"""Il simulatore della scheda da 3,5": protocollo, cervello finto e server. Solo 127.0.0.1, porta libera."""
import base64
import http.client
import json
import os
import socket
import struct
import sys
import threading
import time
import zlib

import pytest
from PIL import Image

SIM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "simulatore")
sys.path.insert(0, SIM)

import servi  # noqa: E402
from cervello import FRASI, Cervello  # noqa: E402
from protocollo import BLOCCO, TESTA, VERSIONE, Pezzo, Sbagliato, leggi, rgb565, tratti_buoni  # noqa: E402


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

    def __init__(self, srv, token="prova", pezzi=(), v=VERSIONE, origine=None):
        porta = srv.server_address[1]
        self.s = socket.create_connection(("127.0.0.1", porta), timeout=5)
        o = f"Origin: {origine}\r\n" if origine else ""
        self.s.sendall((f"GET /scheda HTTP/1.1\r\nHost: 127.0.0.1:{porta}\r\n{o}Upgrade: websocket\r\n"
                        f"Sec-WebSocket-Key: {base64.b64encode(b'0' * 16).decode()}\r\n\r\n").encode())
        self.f = self.s.makefile("rb")
        self.codice = int(self.f.readline().split()[1])
        while self.f.readline().strip():
            pass
        if self.codice == 101:
            self.manda({"t": "ciao", "v": v, "token": token, "pezzi": list(pezzi)})

    def manda(self, m):
        d = json.dumps(m).encode()
        n = bytes([0x80 | len(d)]) if len(d) < 126 else b"\xfe" + struct.pack(">H", len(d))
        self.s.sendall(b"\x81" + n + b"\1\2\3\4" + bytes(c ^ (i % 4 + 1) for i, c in enumerate(d)))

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


def test_niente_casa_vera_nel_simulatore():
    """Nessuna chiamata a HA, Telegram, cubo o Claude: nel codice non c'e' proprio modo di farle."""
    for cartella, _, nomi in os.walk(SIM):
        for n in nomi:
            if n.endswith((".py", ".js", ".html", ".css")):
                with open(os.path.join(cartella, n), encoding="utf-8") as h:
                    testo = h.read().lower()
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
