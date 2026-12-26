"""La 3.15: la schermata delle stanze (un anello per termometro) e i nomi delle stanze (rooms)."""
from conftest import STATES
from test_app import DAY

import coinquilino
import grafici

PIENO = (grafici.FULL_W, grafici.FULL_H)


def term(nome, valore):
    return {"state": str(valore), "attributes": {"device_class": "temperature", "friendly_name": nome}}


def _states(**extra):
    s = dict(STATES, **{"sensor.a": term("Sensore temperatura camera 1 Temperatura", 19.2),
                        "sensor.b": term("Echo dot di Anna Temperatura", 20.6),
                        "sensor.c": term("Shelly cucina", "unavailable")})
    s.update(extra)
    return s


def test_rooms_names_and_screen(make_app, cube):
    rooms = {"sensor.a": "Camera", "sensor.b": "Anna", "sensor.c": "Cucina"}
    app = make_app(dict(DAY, host=cube.host, rooms=rooms), states=_states())
    assert app._room_name("sensor.a") == "Camera"
    text, img = app._f_schermo_stanze()
    assert img.size == PIENO
    # la cucina non ha il dato: non c'e'
    assert text == "Stanze: la più calda è Anna (20,6 gradi), la più fresca Camera (19,2 gradi)."


def test_rooms_as_a_list_uses_ha_names(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, rooms=["sensor.a", "sensor.b"]), states=_states())
    assert app._room_name("sensor.b") == "Echo dot anna"
    assert app._f_schermo_stanze() is not None


def test_rooms_screen_needs_two_rooms_and_says_when_all_alike(make_app, cube):
    app = make_app(dict(DAY, host=cube.host, rooms={"sensor.a": "Camera", "sensor.c": "Cucina"}), states=_states())
    assert app._f_schermo_stanze() is None
    st = _states(**{"sensor.c": term("Shelly cucina", 19.4)})
    app = make_app(dict(DAY, host=cube.host, rooms={"sensor.a": "Camera", "sensor.c": "Cucina"}), states=st)
    assert app._f_schermo_stanze()[0] == "Stanze: tutte intorno a 19,4 gradi."


def test_rooms_screen_is_a_screen_with_its_own_topic():
    assert coinquilino.TOPIC["schermo_stanze"] == "screen.rooms"
    assert coinquilino.CHATTER_EVERY["schermo_stanze"] == 90 and coinquilino.CHATTER_DAY["schermo_stanze"] == 4


def test_rooms_screen_draws_up_to_eight_and_colours(make_app, cube):
    font = make_app(dict(DAY, host=cube.host)).font_path
    voci = [(f"Stanza {i}", 15 + i) for i in range(10)]
    assert grafici.schermata_stanze(voci, 14.2, font).size == PIENO
    assert grafici.colore_gradi(10) == grafici.BLUE and grafici.colore_gradi(30) == grafici.ORANGE
