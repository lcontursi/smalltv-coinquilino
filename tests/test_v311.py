"""La 3.11: controllo dei fatti anche per le curiosita' di Alessio (EF), la frase senza <frase>
recuperata (EG), le curiosita' di Alessio sul cubo a pagine, a pagine con la foto (EH)."""
import io
import time

from PIL import Image

import coinquilino
import pagine
from test_app import DAY, FakeClaude, Resp
from test_v37 import PAGINE

BANH = "Sai che a Hong Kong mangiano il bánh bao a colazione da più di cento anni?"


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (300, 200), (200, 80, 20)).save(buf, "PNG")
    return buf.getvalue()


def _regista(app):
    app._argomento = lambda: ("curiosita", "il cibo")
    return app._ask_claude({"kind": "regista", "key": "x"})


def test_alessio_curiosity_rejected_by_the_check(make_app, cube, monkeypatch):
    fake = FakeClaude(monkeypatch, f"<umore>happy</umore><frase>{BANH}</frase><foto>Baozi", verdetto="NO")
    app = make_app(dict(DAY, host=cube.host, anthropic_api_key="k", cards=False))
    assert _regista(app) is None
    assert len(fake.checks) == 1 and BANH in str(fake.checks[0]["json"]["messages"])
    assert not getattr(app, "fired", [])                        # al cubo non arriva niente


def test_alessio_curiosity_passes_and_goes_to_other_instances(make_app, cube, monkeypatch):
    FakeClaude(monkeypatch, "<umore>happy</umore><frase>Amundsen arrivò al Polo Sud nel 1911.</frase><foto>Amundsen")
    app = make_app(dict(DAY, host=cube.host, anthropic_api_key="k", cards=False))
    assert _regista(app) == "Amundsen arrivò al Polo Sud nel 1911."
    ev, kw = app.fired[-1]
    assert ev == "coinquilino_curiosita" and kw["testo"].startswith("Amundsen") and kw["da"] == app.inst


def test_curiosity_without_frase_tag_is_recovered(make_app, cube, monkeypatch):
    FakeClaude(monkeypatch, "<umore>happy</umore>\nLa Dionaea chiude le foglie solo se un insetto tocca i peli "
                            "due volte.\n<foto>Dionaea muscipula")
    app = make_app(dict(DAY, host=cube.host, anthropic_api_key="k", cards=False))
    r = _regista(app)
    assert r and r.startswith("La Dionaea chiude"), app.logs[-4:]


def test_without_tags_and_without_foto_still_discarded(make_app, cube, monkeypatch):
    FakeClaude(monkeypatch, "Ecco una frase senza nessun tag")
    app = make_app(dict(DAY, host=cube.host, anthropic_api_key="k"))
    assert app._ask_claude({"kind": "random", "key": "x"}) is None


def test_curiosity_pages_split_text():
    lungo = " ".join(["parola"] * 60)
    con, senza = pagine.curiosita_pagine(lungo, True), pagine.curiosita_pagine(lungo, False)
    assert len(con) > len(senza) >= 2
    assert all(len(x) <= pagine.CURIO_RIGHE_FOTO for x in con)
    assert " ".join(" ".join(x) for x in con) == lungo                  # niente perso fra le pagine
    img = pagine.curiosita({"righe": con[0], "pagina": 0, "di": len(con), "img": Image.new("RGB", (50, 40))})
    assert img.size == (240, 200)
    assert pagine.curiosita({"righe": senza[0], "pagina": 1, "di": 2, "img": None}).size == (240, 200)


def test_cube_receives_and_shows_alessio_curiosity(make_app, cube, monkeypatch):
    png = _png()

    def get(url, **kw):
        r = Resp({})
        r.content = png
        return r
    monkeypatch.setattr(coinquilino.requests, "get", get)
    cubo = make_app(dict(DAY, host=cube.host, **PAGINE), name="cubo")
    cubo._pg_curio_arriva("coinquilino_curiosita", {"testo": " ".join(["Amundsen"] * 30),
                                                     "foto": "https://x/a.jpg", "da": "coinquilino"}, {})
    al = cubo._pg_al
    assert al["img"] is not None and len(al["pagine"]) >= 2
    assert "curiosita" in cubo._pg_giro()
    cubo._pg_coda = ["curiosita"]
    cubo._pg_turno = None
    nome, d = cubo._pg_pagina(__import__("datetime").datetime.now())
    assert nome == "curiosita" and d["pagina"] == 0 and d["di"] == len(al["pagine"])
    assert cubo._pg_turno["fino"] - time.time() >= d["di"] * cubo.PG_CURIO_S - 1
    cubo._pg_al_da -= cubo.PG_CURIO_S + 0.5                              # passano 8 secondi: pagina dopo
    assert cubo._pg_dati("curiosita", __import__("datetime").datetime.now())["pagina"] == 1
    cubo._pg_img(None)                                                    # si disegna


def test_cube_ignores_its_own_and_stops_after_three(make_app, cube):
    cubo = make_app(dict(DAY, host=cube.host, **PAGINE), name="cubo")
    cubo._pg_curio_arriva("coinquilino_curiosita", {"testo": "Ciao", "da": "cubo"}, {})
    assert cubo._pg_al is None
    cubo._pg_curio_arriva("coinquilino_curiosita", {"testo": "Una curiosità vera.", "da": "coinquilino"}, {})
    cubo._pg_al["viste"] = 3
    assert "curiosita" not in cubo._pg_giro()


def test_cube_option_off(make_app, cube):
    p = {**PAGINE, "pagine": {**PAGINE["pagine"], "alessio_curiosities": False}}
    assert make_app(dict(DAY, host=cube.host, **p), name="cubo").pg.curio_alessio is False


def test_preview_written_atomically(make_app, cube, tmp_path):
    app = make_app(dict(DAY, host=cube.host, preview=str(tmp_path / "anteprima.png")))
    app.preview_at = 0
    app._save_preview(Image.new("RGB", (240, 200)))
    assert Image.open(tmp_path / "anteprima.png").size == (240, 200)
    assert not (tmp_path / "anteprima.png.tmp").exists()
