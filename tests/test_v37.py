"""La 3.7: il cubo a pagine (`character: pagine`): orari della pallavolo, conti alla rovescia,
luna, avvisi del meteo, le pagine (240x200), il giro, la musica dell'Echo, la notte, le foto."""
import time
from datetime import date, datetime, timedelta

import pytest
from PIL import Image

import coinquilino
import pagine
from conftest import STATES
from test_app import DAY
from test_v20 import week

ORARI = ["lun U12 16:00-17:00", "mar U14 18:00-19:00", "mer U12 16:00-17:00", "gio U14 18:00-19:00",
         "ven U11/12 16:00-17:00", "ven U14 17:00-18:00"]
PAGINE = {"character": "pagine", "pagine": {
    "volley": ORARI, "city": "Bologna", "echo": "media_player.echo_camera",
    "practice": {"label": "Prova pratica", "date": "2027-05-10", "start": "2026-11-10"},
    "countdowns": [{"name": "Natale", "date": "12-25", "icon": "albero"},
                   {"name": "Vacanze", "date": "12-21", "icon": "sole"}]}}


def quando(g, h=12, m=0):
    """Un giorno della settimana (0 = lunedi') di questa settimana, a quell'ora."""
    lun = date.today() - timedelta(days=date.today().weekday())
    d = lun + timedelta(days=g)
    return datetime(d.year, d.month, d.day, h, m)


# ------------------------------------------------------------------ calcoli
def test_orari_si_leggono():
    o = pagine.parse_orari(ORARI + ["boh", "xxx U12 1:00-2:00"])
    assert o[0] == [("U12", (16, 0), (17, 0))]
    assert [x[0] for x in o[4]] == ["U11/12", "U14"]
    assert set(o) == {0, 1, 2, 3, 4}


def test_prossimi_in_corso_e_dopo():
    o = pagine.parse_orari(ORARI)
    p = pagine.prossimi(o, quando(0, 12), 2)
    assert (p[0]["quando"], p[0]["squadra"], p[0]["in_corso"]) == ("Oggi", "U12", False)
    assert (p[1]["quando"], p[1]["squadra"]) == ("Domani", "U14")
    assert pagine.prossimi(o, quando(0, 16, 30), 1)[0]["in_corso"] is True       # sta allenandosi
    dopo = pagine.prossimi(o, quando(0, 17, 1), 1)[0]                           # finito: passa al successivo
    assert (dopo["quando"], dopo["squadra"]) == ("Domani", "U14")


def test_weekend_mostra_il_lunedi():
    o = pagine.parse_orari(ORARI)
    sab = pagine.prossimi(o, quando(5, 10), 1)[0]
    assert (sab["quando"], sab["squadra"], sab["inizio"]) == ("Lunedì", "U12", (16, 0))
    ven = pagine.prossimi(o, quando(4, 17, 10), 2)                               # venerdi' doppio
    assert [e["squadra"] for e in ven] == ["U14", "U12"] and ven[0]["in_corso"]


def test_colori_legenda_e_doppio():
    o = pagine.parse_orari(ORARI)
    c = pagine.colori_squadre(o)
    assert c["U14"] == pagine.YEL and c["U12"] == c["U11/12"] == pagine.AZZ
    sett = pagine.settimana_volley(o, quando(2))
    assert pagine.legenda(sett, c) == [("U12", pagine.AZZ), ("U14", pagine.YEL)]   # una voce per colore
    assert sett[2]["oggi"] and sett[1]["passato"] and not sett[3]["passato"]
    assert pagine.doppio(o, quando(2)) == "Venerdì doppio: 16:00–18:00"
    assert pagine.doppio(o, quando(4, 17, 30)) == "Venerdì doppio: 16:00–18:00"
    assert pagine.doppio(o, quando(4, 21)) is None                               # gia' finito


def test_conti_alla_rovescia():
    oggi = date(2026, 11, 25)
    cfg = pagine.Cfg(PAGINE["pagine"])
    nat = pagine.conto({"name": "Natale", "date": "12-25"}, oggi)
    assert (nat["giorni"], nat["totale"]) == (30, 30)
    assert pagine.conto({"name": "Natale", "date": "12-25"}, date(2026, 10, 1)) is None   # troppo presto (60 giorni)
    assert pagine.conto({"name": "Natale", "date": "12-25"}, date(2026, 12, 26)) is None   # passato: tra un anno
    assert pagine.conto({"name": "Esame", "date": "2026-11-01"}, oggi) is None          # data fissa passata
    pr = pagine.prova(cfg, oggi)
    assert (pr["giorni"], pr["totale"]) == (166, 181)                     # la barra parte da `start`
    assert pagine.prova(cfg, date(2027, 2, 14))["giorni"] == 85
    assert pagine.prova(pagine.Cfg({}), oggi) is None
    assert [c["nome"] for c in pagine.conti(cfg, oggi)] == ["Natale", "Vacanze"]


def test_luna():
    f, nome, ill = pagine.fase_luna(datetime(2024, 12, 15, 9, 2))                # luna piena
    assert abs(f - 0.5) < 0.03 and nome == "Piena" and ill >= 99
    f, nome, ill = pagine.fase_luna(datetime(2024, 12, 1, 6, 21))                # luna nuova
    assert (f < 0.03 or f > 0.97) and nome == "Nuova" and ill <= 1


def test_commento_del_meteo():
    sab = date.today() + timedelta(days=(5 - date.today().weekday()) % 7)
    mer = sab - timedelta(days=3)

    def gg(codici):
        giorni = [mer + timedelta(days=k) for k in range(7)]
        return [{"data": d, "tmax": 20, "tmin": 12, "pioggia": 0, "mm": 0, "codice": c}
                for d, c in zip(giorni, codici, strict=True)], 0
    g, i = gg([0] * 7)
    assert pagine.commento_meteo(g, i, mer) == "Weekend al sole"
    g, i = gg([0, 0, 0, 61, 61, 0, 0])
    assert pagine.commento_meteo(g, i, mer) == "Weekend con la pioggia"
    g, i = gg([0, 61, 0, 0, 0, 0, 0])
    assert pagine.commento_meteo(g, i, mer) == "Domani: ombrello"


def test_avviso_meteo():
    base = datetime(2026, 11, 25, 16, 0)
    ore = [(base + timedelta(hours=k)).strftime("%Y-%m-%dT%H:00") for k in range(1, 8)]
    n = len(ore)
    w = {"hourly": {"time": ore, "precipitation_probability": [0, 80, 90, 70, 0, 0, 0],
                    "precipitation": [0, 1, 1, 1, 0, 0, 0], "wind_gusts_10m": [10] * n}}
    a = pagine.avviso_meteo(w, base)
    assert (a["tipo"], a["prob"], a["fino"]) == ("pioggia", 80, 21) and 55 <= a["tra_min"] <= 125
    w["hourly"]["precipitation_probability"] = [0] * n
    assert pagine.avviso_meteo(w, base) is None
    w["hourly"]["wind_gusts_10m"] = [10, 60, 10, 10, 10, 10, 10]
    assert pagine.avviso_meteo(w, base)["tipo"] == "vento"
    assert pagine.avviso_meteo({}, base) is None


# ------------------------------------------------------------------ le pagine
def test_tutte_le_pagine_sono_240x200():
    now = datetime(2026, 11, 25, 11, 57)
    cfg = pagine.Cfg(PAGINE["pagine"])
    pr = pagine.prossimi(cfg.volley, now, 2)
    immagini = [
        pagine.principale({"volley": pr, "meteo": {"citta": "Bologna", "temp": 17, "pioggia": 10, "tipo": "sole_nuvola"},
                           "prova": pagine.prova(cfg, now.date()), "conto": pagine.conti(cfg, now.date())[0],
                           "riga": "Slalom: guarda avanti"}),
        pagine.principale({}),
        pagine.meteo_settimana({"citta": "Bologna", "riga": "x", "giorni": [
            {"etichetta": "MER", "tipo": t, "tmax": 19, "tmin": 12}
            for t in ("sole", "sole_nuvola", "nuvole", "pioggia", "temporale", "neve", "nebbia")]}),
        pagine.pallavolo({"prossimi": pr, "settimana": pagine.settimana_volley(cfg.volley, now),
                          "colori": pagine.colori_squadre(cfg.volley), "riga": "Venerdì doppio"}),
        pagine.pallavolo({}),
        pagine.cielo({"ora": datetime(2026, 11, 25, 16, 30), "alba": datetime(2026, 11, 25, 6, 44),
                      "tramonto": datetime(2026, 11, 25, 16, 53), "alba_dopo": datetime(2026, 11, 26, 6, 45)}),
        pagine.cielo({"ora": datetime(2026, 11, 25, 19, 0), "alba": datetime(2026, 11, 25, 6, 44),
                      "tramonto": datetime(2026, 11, 25, 16, 53), "alba_dopo": None}),
        pagine.aerei({"alt_m": 3200, "nome": "Ryanair · Boeing 737", "da": "Brindisi", "a": "Bergamo", "n": 3,
                      "raggio_km": 15, "punti": [(1, 1, True), (-5, 4, False), (40, 40, False)]}),
        pagine.sapevi({"testo": "Un pianoforte ha 88 tasti, ed è lo strumento più grande della banda.",
                       "domani": "serie TV"}),
        pagine.avviso({"tipo": "pioggia", "tra_min": 40, "prob": 80, "fino": 19, "impegno": "ALLENAMENTO 16:00",
                       "consiglio": "Ombrello!", "resta_min": 20}),
        pagine.avviso({"tipo": "vento", "tra_min": 10, "kmh": 62, "resta_min": 5}),
        pagine.manca_poco({"conti": [{"nome": "Natale", "giorni": 30, "totale": 30}]}),
        pagine.manca_poco({}),
        pagine.musica({"titolo": "Un titolo lunghissimo che va a capo su più righe", "artista": "Artista",
                       "sorgente": "Spotify", "pos": 70, "dur": 188, "battito": 2, "riga": "16:00 · allenamento U12"}),
        pagine.musica({"titolo": "Pausa", "in_pausa": True, "copertina": Image.new("RGB", (64, 64), (200, 30, 30))}),
        pagine.testo("Ciao! Oggi allenamento alle quattro, porta l'ombrello e la borraccia."),
        pagine.render_night(now.replace(hour=2), None, {"etichetta": "OGGI", "testo": "16:00 · allenamento U12"}),
        pagine.render_night(now.replace(hour=2)),
        pagine.render(),
    ]
    for im in immagini:
        assert im.size == (240, 200) and im.mode == "RGB"


def test_testo_lungo_non_esce_dalla_pagina():
    blocchi = pagine.wrap("parola " * 60)
    assert len(blocchi) > 1 and all(len(p) <= 100 for p in blocchi)
    assert pagine.testo(blocchi[0]).size == (240, 200)


def test_il_nero_e_l_antracite():
    assert pagine.principale({}).getpixel((120, 195)) == pagine.BG
    assert pagine.render_night(datetime(2026, 11, 25, 2, 0)).getpixel((5, 150))[0] < 20      # notte: scurissimo


# ------------------------------------------------------------------ l'app
def test_character_pagine_e_gli_altri(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    assert app.char_name == "pagine" and app.pagine and app.char is pagine
    assert app.pg.volley and app.wait_text == "un attimo..." and app.media_players == ["media_player.echo_camera"]
    alessio = make_app(dict(DAY, host=cube.host))
    assert not alessio.pagine and alessio.char_name == "alessio"
    assert alessio.pg.volley == {}                                     # senza blocco: nessun orario


def test_pagine_non_chiacchiera(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.add_fact("rain_soon", when="17:00", value=80, key="x")
    assert not app.queue


def test_il_cubo_riceve_la_pagina(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app._tick({})
    q, n = cube.frames[0]
    assert (q["w"], q["h"]) == (240, 200) and n > 240 * 200 * 2
    assert cube.channels and cube.channels[0] == {"name": "Pixel", "hold_s": 120}    # il canale si rinnova
    app.next_at = 0
    n_canali = len(cube.channels)
    app._tick({})
    assert len(cube.channels) == n_canali                                            # non a ogni secondo


def test_il_giro_delle_pagine(make_app, cube):
    """Una coda di turni: ogni pagina una volta per giro; "Lo sapevi?" e "Manca poco" a giri alterni."""
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.forecast = week([20, 21, 20, 19, 21, 20, 19, 19, 20, 22, 18, 19, 20, 21])
    app.mem["pagine_curio"] = {"giorno": date.today().isoformat(), "testo": "Un pianoforte ha 88 tasti."}
    mezzogiorno = datetime.now().replace(hour=12, minute=0)            # niente cielo: non e' sera
    visti = []
    for _k in range(30):
        nome, dati = app._pg_pagina(mezzogiorno)
        assert isinstance(dati, dict)
        if not visti or visti[-1] != nome:
            visti.append(nome)
        assert app._pg_pagina(mezzogiorno)[0] == nome                   # resta finche' non scade il turno
        app._pg_turno["fino"] = 0                                       # turno finito: la prossima
    assert visti[:4] == ["principale", "pallavolo", "meteo_settimana", "manca_poco"]       # giro 1
    assert visti[4:7] == ["principale", "pallavolo", "meteo_settimana"]                    # giro 2: nessuna
    assert visti[7:11] == ["principale", "pallavolo", "meteo_settimana", "sapevi"]         # giro 3
    assert visti.count("sapevi") >= 2 and visti.count("manca_poco") >= 2


def test_giro_con_pagine_scelte_e_aereo_davanti(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, character="pagine", pagine={"pages": ["meteo_settimana", "boh"]}))
    app.forecast = week([20] * 14)
    mezzogiorno = datetime.now().replace(hour=12, minute=0)
    assert app._pg_pagina(mezzogiorno)[0] == "meteo_settimana"           # "boh" e la pallavolo: ignorate
    app.planes = [{"km": 1.0, "alt_m": 3000, "flight": "RYR123", "type": "B738", "dx": 0.5, "dy": 0.8,
                   "route": ("Brindisi", "Bergamo")}]
    app.plane_until = time.time() + 90
    nome, d = app._pg_pagina(mezzogiorno)
    assert nome == "aerei" and d["da"] == "Brindisi" and "Ryanair" in d["nome"]
    app.plane_until = 0
    assert app._pg_pagina(mezzogiorno)[0] == "meteo_settimana"


def test_il_canale_resta_su_pixel_dopo_una_foto(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app._photo_show(Image.new("RGB", (200, 150)), "foto.jpg")
    assert cube.channels[-1] == {"name": "Pixel", "hold_s": 120}       # non i secondi della foto
    alessio = make_app(dict(DAY, host=cube.host), name="altro")
    alessio._photo_show(Image.new("RGB", (200, 150)), "foto.jpg")
    assert cube.channels[-1]["hold_s"] == int(alessio.photo_secs) + 2  # Alessio come prima


def test_canale_scaduto_si_riprende_subito(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app._tick({})
    n = len(cube.channels)
    cube.state["active"] = False                                        # il cubo e' passato a un altro canale
    app._pg_hold_at = time.time() - 11
    app.next_at = 0
    app._tick({})
    assert len(cube.channels) == n + 1 and cube.channels[-1]["hold_s"] == 120


def test_principale_ha_tutto(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.forecast = week([20, 21, 20, 19, 21, 20, 19, 19, 20, 22, 18, 19, 20, 21])
    d = app._pg_dati("principale", quando(0, 12), 0)
    assert d["meteo"]["citta"] == "Bologna" and d["meteo"]["temp"] == 21 and d["meteo"]["tipo"] == "sole"
    assert d["volley"][0]["squadra"] == "U12" and d["prova"] and d["riga"]
    assert pagine.principale(d).size == (240, 200)
    ms = app._pg_dati("meteo_settimana", quando(0, 12), 0)
    assert len(ms["giorni"]) == 7 and ms["riga"]
    assert app._pg_dati("pallavolo", quando(0, 12), 0)["colori"]
    assert app._pg_dati("aerei", quando(0, 12), 0) is None              # nessun aereo vicino


def test_manca_poco_e_cielo(make_app, cube, monkeypatch):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.forecast = week([20] * 14)                                       # sole 06:40, tramonto ~17:5x
    d = app._pg_dati("manca_poco", datetime.now(), 0)
    assert [c["nome"] for c in d["conti"]] == sorted([c["nome"] for c in d["conti"]], key=lambda n: next(
        c["giorni"] for c in d["conti"] if c["nome"] == n))
    mattina = datetime.now().replace(hour=9, minute=0)
    assert app._pg_dati("cielo", mattina, 0) is None                     # il cielo solo la sera
    sera = datetime.now().replace(hour=16, minute=0)
    assert app._pg_dati("cielo", sera, 0)["tramonto"] > sera


def test_avviso_una_volta_per_evento(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    adesso = datetime.now().replace(minute=5, second=0, microsecond=0)
    ore = [(adesso + timedelta(hours=k)).strftime("%Y-%m-%dT%H:00") for k in range(-1, 6)]
    app.forecast = {"hourly": {"time": ore, "precipitation_probability": [0, 0, 90, 90, 0, 0, 0],
                               "precipitation": [0, 0, 2, 2, 0, 0, 0], "wind_gusts_10m": [10] * len(ore)}}
    a = app._pg_avviso(adesso)
    assert a and a["tipo"] == "pioggia" and a["consiglio"] == "Ombrello!" and 1 <= a["resta_min"] <= 20
    nome, dati = app._pg_pagina(adesso)
    assert nome == "avviso"                                              # passa davanti al giro
    app._pg_avvisi[a["chiave"]] = time.time() - 1                        # i 20 minuti sono passati
    assert app._pg_avviso(adesso) is None and app._pg_pagina(adesso)[0] != "avviso"
    dopo = adesso + timedelta(hours=1)                                   # piove ancora: stesso episodio
    assert app._pg_avviso(dopo) is None


def test_niente_avviso_se_piove_gia():
    base = datetime(2026, 11, 25, 16, 0)
    ore = [(base + timedelta(hours=k)).strftime("%Y-%m-%dT%H:00") for k in range(1, 5)]
    w = {"current": {"precipitation": 1.2},
         "hourly": {"time": ore, "precipitation_probability": [90] * 4, "precipitation": [2] * 4,
                    "wind_gusts_10m": [10] * 4}}
    assert pagine.avviso_meteo(w, base) is None
    w["current"]["precipitation"] = 0
    assert pagine.avviso_meteo(w, base)["tipo"] == "pioggia"


def test_musica_dell_echo(make_app, cube):
    states = dict(STATES, **{
        "media_player.echo_camera": {"state": "playing", "attributes": {
            "media_title": "Titolo", "media_artist": "Artista", "media_position": 30, "media_duration": 180,
            "app_name": "Spotify"}},
        "media_player.salotto": {"state": "playing", "attributes": {"media_title": "Altro"}}})
    app = make_app(dict(DAY, host=cube.host, **PAGINE), states=states)
    nome, d = app._pg_pagina(datetime.now())
    assert nome == "musica" and d["titolo"] == "Titolo" and d["sorgente"] == "Spotify"
    del app.states["media_player.echo_camera"]["attributes"]["app_name"]
    app.states["media_player.echo_camera"]["attributes"]["media_album_name"] = "This Is Artista"
    assert app._pg_pagina(datetime.now())[1]["sorgente"] == "This Is Artista"   # l'Echo non dice l'app
    assert d["in_pausa"] is False and d["pos"] is not None and d["dur"] == 180
    assert pagine.musica(d).size == (240, 200)
    app.states["media_player.echo_camera"]["state"] = "paused"           # in pausa: resta 20 secondi
    nome, d = app._pg_pagina(datetime.now())
    assert nome == "musica" and d["in_pausa"] is True
    app._pg_music["t"] -= 30                                             # passati i 20 secondi
    assert app._pg_pagina(datetime.now())[0] != "musica"


def test_curiosita_del_giorno_senza_chiave(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, api_key=None, **PAGINE))
    app.api_key = ""
    assert app._pg_curio_oggi() is None and app._pg_dati("sapevi", datetime.now(), 0) is None
    app._pg_curio({})
    testo = app._pg_curio_oggi()
    assert testo in pagine.CURIOSITA
    d = app._pg_dati("sapevi", datetime.now(), 0)
    assert d["testo"] == testo and d["domani"] in ("musica", "serie TV")
    app._pg_curio({})                                                    # una sola volta al giorno
    assert app._pg_curio_oggi() == testo


def test_curiosita_da_claude(make_app, cube, monkeypatch):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.api_key = "chiave-finta"
    visto = {}

    risposte = ["<frase>Un pianoforte ha 88 tasti.</frase>", "SI"]

    class R:
        status_code = 200

        def __init__(self, testo):
            self.testo = testo

        def raise_for_status(self): pass

        def json(self):
            return {"content": [{"type": "text", "text": self.testo}],
                    "usage": {"input_tokens": 50, "output_tokens": 20}}

    def post(url, **k):
        visto.setdefault("system", []).append(k["json"]["system"])
        return R(risposte.pop(0))
    monkeypatch.setattr(coinquilino.requests, "post", post)
    app._pg_curio({})
    assert app._pg_curio_oggi() == "Un pianoforte ha 88 tasti."
    assert "Alessio" not in visto["system"][0] and "14 anni" in visto["system"][0]
    assert "SI o NO" in visto["system"][1]                              # la seconda chiamata controlla


def test_curiosita_bocciata_dal_controllo(make_app, cube, monkeypatch):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.api_key = "chiave-finta"
    risposte = ["<frase>Breaking Bad doveva durare due stagioni.</frase>", "NO"]

    class R:
        status_code = 200

        def __init__(self, testo):
            self.testo = testo

        def raise_for_status(self): pass

        def json(self):
            return {"content": [{"type": "text", "text": self.testo}], "usage": {}}
    monkeypatch.setattr(coinquilino.requests, "post", lambda *a, **k: R(risposte.pop(0)))
    app._pg_curio({})
    assert app._pg_curio_oggi() in pagine.CURIOSITA                      # meglio una frase pronta


def test_curiosita_troppo_lunga_scartata(make_app, cube, monkeypatch):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.api_key = "chiave-finta"

    class R:
        status_code = 200

        def raise_for_status(self): pass

        def json(self):
            return {"content": [{"type": "text", "text": "<frase>" + "parola " * 30 + "</frase>"}], "usage": {}}
    monkeypatch.setattr(coinquilino.requests, "post", lambda *a, **k: R())
    app._pg_curio({})
    assert app._pg_curio_oggi() in pagine.CURIOSITA                      # ripiega sulle frasi pronte


def test_risposta_in_chat_e_foto(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app._say_now("Allenamento alle quattro!", "chat", voice=False)
    page, _t, _m = app._bubble()
    assert page == "Allenamento alle quattro!"
    assert app._pg_img(page).size == (240, 200)
    assert app._bubble_life(app.msg) < 120                              # non resta 20 minuti
    foto = Image.new("RGB", (220, 180), (10, 120, 10))                  # la foto: a tutto schermo
    img = pagine.render_photo(foto)
    assert img.size == (240, 200)
    assert img.getpixel((120, 100)) == (10, 120, 10)                    # niente cameretta intorno
    r, g, b = img.getpixel((120, 1))
    assert r > 150 and g > 120 and b < 80                               # il filo giallo in alto


def test_la_notte_di_pagine(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    ora = quando(0, 2, 14)
    assert app._pg_night(ora)["etichetta"] == "OGGI" and "allenamento U12" in app._pg_night(ora)["testo"]
    assert app._pg_night(quando(0, 23, 0))["etichetta"] == "DOMANI"
    assert pagine.render_night(ora, app.font_path, app._pg_night(ora)).size == (240, 200)
    senza = make_app(dict(DAY, host=cube.host, character="pagine"), name="altro")
    assert senza._pg_night(ora) == {}


def test_il_font_c_e_si_adatta(make_app):
    f = pagine.font(900, 26)
    assert f.getbbox("17:00")[2] > 40
    pagina = pagine.Page()
    assert pagine.adatta(pagina, "x" * 200, pagine.f_txt(), 100).endswith("…")
    assert pagine.adatta(pagina, "ok", pagine.f_txt(), 100) == "ok"
    righe, tutto = pagine.a_capo(pagina, "una frase " * 30, pagine.f_txt(), 200, 2)
    assert len(righe) == 2 and tutto is False


@pytest.mark.parametrize("cond,tipo", [("sunny", "sole"), ("partlycloudy", "sole_nuvola"), ("cloudy", "nuvole"),
                                       ("rainy", "pioggia"), ("lightning-rainy", "temporale"), ("fog", "nebbia"),
                                       ("snowy", "neve"), (None, "nuvole")])
def test_tipo_del_cielo(cond, tipo):
    assert pagine.tipo_condizione(cond) == tipo
    assert pagine.tipo_giorno({"codice": 2}) == "sole_nuvola" and pagine.tipo_giorno({"codice": 0}) == "sole"


def test_le_foto_girano_con_le_pagine(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    app.forecast = week([20] * 14)
    app.album.aggiungi(Image.new("RGB", (400, 300), (200, 40, 40)))
    mezzogiorno = datetime.now().replace(hour=12, minute=0)
    visti = []
    for _k in range(20):
        nome, dati = app._pg_pagina(mezzogiorno)
        visti.append(nome)
        if nome == "foto":
            assert app._pg_img("").size == (240, 200) and app._pg_ultima == "foto"
        app._pg_turno["fino"] = 0
    assert "foto" in visti and visti[visti.index("foto") - 1] == "principale"   # dopo la principale
    assert visti.count("foto") >= 2                                            # anche oltre il tetto di Alessio
    app._photo_turn({})
    assert app.photo is None                                                   # niente giro a tempo in piu'


def test_le_pagine_sono_piu_scure(make_app, cube, monkeypatch):
    app = make_app(dict(DAY, host=cube.host, **PAGINE))
    assert app.pg.luce == 0.7
    visto = []
    vero = coinquilino.to_rgb565
    monkeypatch.setattr(coinquilino, "to_rgb565", lambda part: visto.append(part.getpixel((0, 0))) or vero(part))
    bianco = Image.new("RGB", (240, 200), (255, 255, 255))
    app._send(bianco, (0, 0, 240, 200))
    app._send(bianco, (0, 0, 240, 200), dim=False)                             # il quadrante della notte no
    assert visto[0][0] < 190 and visto[1][0] == 255
    chiaro = make_app(dict(DAY, host=cube.host, character="pagine", pagine={"brightness": 1}), name="chiaro")
    assert chiaro.pg.luce == 1.0
