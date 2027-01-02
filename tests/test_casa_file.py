"""La casa vera letta dai file: una cartella finta fatta come quella di Home Assistant. Tutto inventato."""
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from casa_file import CasaDaFile
from indagine import Indagine, Strumenti

LUCE, UTENTE = "light.faretti", b"u" * 16
LUNGA = "sensor.stampante_multifunzione_modello_4100_pagine_stampate"


@pytest.fixture
def casa(tmp_path):
    ora = datetime.now()
    dep = tmp_path / ".storage"
    dep.mkdir()

    def deposito(nome, **data):
        (dep / nome).write_text(json.dumps({"version": 1, "data": data}), encoding="utf-8")

    def ent(i, sistema="shelly", disp=None, area=None, uid=None):
        return {"entity_id": i, "platform": sistema, "device_id": disp, "area_id": area, "unique_id": uid or i,
                "id": "interno_" + i.replace(".", "_"), "name": None, "original_name": None}
    deposito("person", items=[{"name": "Mario Rossi", "user_id": "x"}, {"name": "Anna", "user_id": None}])
    deposito("core.area_registry", areas=[{"id": "corridoio", "name": "Corridoio"}])
    deposito("core.device_registry", devices=[{"id": "disp1", "area_id": "corridoio"}])
    deposito("core.entity_registry", entities=[
        ent(LUCE, disp="disp1"), ent(LUNGA),
        ent("switch.presa_mario"), ent("automation.spegni", "automation", uid="77"),
        ent("sensor.telefono_posizione", "mobile_app"), ent("person.mario", "person")])
    deposito("trace.saved_traces", **{"automation.77": [{"extended_dict": {
        "run_id": "r1", "script_execution": "finished", "trace": {"action/0": [{"result": {"ok": 1}}]}}}]})
    (tmp_path / "automations.yaml").write_text("""
- id: '77'
  alias: Spegni per Mario
  triggers: [{trigger: device, device_id: disp1, entity_id: interno_light_faretti}]
  conditions: [{condition: state, entity_id: person.mario, state: home}]
  actions: [{action: notify.x, data: {token: !secret segreto, chat_id: 123456789}}]
- {id: '78', alias: Altra, actions: [{action: light.turn_on, target: {area_id: corridoio}}]}
- {id: '79', alias: Non c'entra, actions: [{action: light.turn_on, target: {entity_id: light.altra}}]}
- {id: '80', alias: Casa vuota, use_blueprint: {path: io/vuota.yaml, input: {minuti: 10}}}
- {id: '81', alias: Furba, use_blueprint: {path: ../../secrets.yaml}}
""", encoding="utf-8")
    (tmp_path / "blueprints/automation/io").mkdir(parents=True)
    (tmp_path / "blueprints/automation/io/vuota.yaml").write_text(
        "blueprint: {name: x}\nactions: [{action: light.turn_off, minuti: !input minuti}]", encoding="utf-8")
    (tmp_path / "secrets.yaml").write_text("zucca: barbabietola", encoding="utf-8")
    (tmp_path / "home-assistant.log").write_text(
        f"{ora:%Y-%m-%d %H:%M:%S}.047+01:00 WARNING (SyncWorker_0) [x.y] Mario Rossi non risponde, password=zucca99\n",
        encoding="utf-8")
    db = sqlite3.connect(tmp_path / "home-assistant_v2.db")
    db.executescript("""
create table states_meta (metadata_id integer primary key, entity_id text);
create table state_attributes (attributes_id integer primary key, shared_attrs text);
create table states (state_id integer primary key, state text, last_changed_ts float, last_updated_ts float,
  attributes_id int, context_id_bin blob, context_user_id_bin blob, metadata_id int);
create table event_types (event_type_id integer primary key, event_type text);
create table event_data (data_id integer primary key, shared_data text);
create table events (event_id integer primary key, event_type_id int, data_id int, time_fired_ts float,
  context_id_bin blob);
insert into event_types values (1, 'automation_triggered'), (2, 'altro');""")

    def stato(i, *cambi, **attr):
        n = db.execute("insert into states_meta (entity_id) values (?)", (i,)).lastrowid
        a = db.execute("insert into state_attributes (shared_attrs) values (?)", (json.dumps(attr),)).lastrowid
        for minuti, s, contesto, utente in cambi:
            t = (ora - timedelta(minutes=minuti)).timestamp()
            db.execute("insert into states (state, last_updated_ts, attributes_id, context_id_bin, "
                       "context_user_id_bin, metadata_id) values (?,?,?,?,?,?)", (s, t, a, contesto, utente, n))
    stato(LUCE, (9, "on", b"a", UTENTE), (8, "on", b"a", UTENTE), (7, "off", b"b", None), friendly_name="Faretti")
    stato("switch.presa_mario", (30, "on", None, None), friendly_name="Presa di Mario", mac="1a:2b:3c:4d:5e:6f")
    stato("automation.spegni", (7, "on", None, None))
    stato("sensor.telefono_posizione", (5, "Via Roma 1", None, None))
    stato("zone.home", (40, "1", None, None), (12, "0", None, None), persons=["person.mario"], latitude=45.1,
          friendly_name="Casa di Mario")
    stato("zone.ufficio", (5, "1", None, None), persons=["person.mario"])
    stato("person.mario", (5, "home", None, None))
    stato(LUNGA, (5, "12", None, None), friendly_name="Pagine")
    stato("light.tolta", (5, None, None, None))
    for k, run in enumerate(("r1", "r2")):
        n = db.execute("insert into event_data (shared_data) values (?)", (json.dumps(
            {"name": "Spegni per Mario", "entity_id": "automation.spegni", "source": f"state of {LUCE}",
             "run_id": run}),)).lastrowid
        db.execute("insert into events (event_type_id, data_id, time_fired_ts, context_id_bin) values (1,?,?,?)",
                   (n, ora.timestamp() - 420 - k, b"b" if k == 0 else b"z"))
    db.commit()
    db.close()
    c = CasaDaFile(str(tmp_path), ["Verdi"])
    yield c
    c.chiudi()


def leggi(casa, nome, **dati):
    testo, errore = Strumenti(casa).usa(nome, dati)
    assert not errore, testo
    return testo


def test_il_database_non_si_puo_scrivere(casa):
    for sql in ("delete from states", "create table x (a)", "update states set state = 'x'"):
        with pytest.raises(sqlite3.OperationalError):
            casa._db.execute(sql)


def test_oggetti_con_stanza_e_senza_persone(casa):
    assert {x["id"] for x in casa.oggetti()} == {LUCE, LUNGA, "zone.home", "switch.presa_mario", "automation.spegni"}
    t = leggi(casa, "stato", id=LUCE)
    assert "Faretti | Corridoio | off" in t and "sistema: shelly" in t
    assert Strumenti(casa).usa("stato", {"id": "sensor.telefono_posizione"})[1]


def test_un_id_lungo_resta_una_chiave_lunga_no(casa):
    assert LUNGA in leggi(casa, "cerca", parole="pagine") and "| 12 |" in leggi(casa, "cerca", parole="pagine")
    assert "x9" not in Strumenti(casa).ripulito("chiave " + "x9" * 25)


def test_persone_in_casa_solo_quante(casa):
    storia = leggi(casa, "storia", id="zone.home")
    t = leggi(casa, "stato", id="zone.home") + storia
    assert "Persone in casa (solo quante) | senza stanza | 0 |" in t and len(storia.split("\n")) == 2
    assert not any(x in t for x in ("mario", "Mario", "persona1", "person.", "45.1", "[tolto]"))
    assert Strumenti(casa).usa("stato", {"id": "zone.ufficio"})[1]
    assert "zone.home" in leggi(casa, "cerca", parole="persone casa")


def test_storia_dice_chi(casa):
    righe = leggi(casa, "storia", id=LUCE).split("\n")
    assert len(righe) == 2                               # il secondo "on" era solo un cambio di attributi
    assert "off (automazione: Spegni per persona1)" in righe[0] and "on (comando dall'app" in righe[1]


def test_automazioni_per_dispositivo_e_per_stanza(casa):
    t = leggi(casa, "automazioni", id=LUCE)
    assert "automation.spegni" in t and "automation.78" in t and "automation.79" not in t
    assert "[!secret]" not in t and "123456789" not in t and "person.persona1" in t


def test_il_modello_si_legge_ma_solo_dalla_sua_cartella(casa):
    c = {a["id"]: a["config"] for a in casa.automazioni()}
    assert c["automation.80"]["regole del modello"]["actions"][0]["action"] == "light.turn_off"
    assert "[input minuti]" in str(c["automation.80"])
    assert "regole del modello" not in c["automation.81"] and "barbabietola" not in str(c)


def test_automazione_chiesta_per_nome_e_altri_nomi(casa):
    assert leggi(casa, "automazioni", id="automation.spegni").startswith("automation.spegni")
    prima = {a["id"]: a["ultima"] for a in casa.automazioni()}
    assert 400 < (datetime.now() - prima["automation.spegni"]).total_seconds() < 440
    assert prima["automation.78"] is None
    assert casa.vela("Presa di Verdi") == "Presa di nome1" and casa.svela("nome1") == "Verdi"


def test_tracce_coi_passi_solo_se_ci_sono(casa):
    t = leggi(casa, "tracce", id="automation.spegni")
    assert "action/0" in t and "passi non salvati" in t and f"state of {LUCE}" in t


def test_log_col_fuso_orario(casa):
    t = leggi(casa, "registro")
    assert "persona1 cognome1 non risponde" in t and "zucca99" not in t


def test_i_nomi_non_escono_e_tornano(casa):
    t = leggi(casa, "cerca", parole="presa mario")
    assert t.startswith("switch.presa_persona1 | Presa di persona1") and "ario" not in t
    s = leggi(casa, "stato", id="switch.presa_persona1")
    assert "1a:2b" not in s and "persona1" in s
    viste = []

    def chiedi(corpo):
        viste.append(json.dumps(corpo))
        return {"stop_reason": "end_turn", "content": [{"type": "text", "text":
                "<breve>La presa di persona1 va.</breve><resoconto>persona1 e persona2.</resoconto>"}]}
    e = Indagine(casa, chiedi).chiedi("Perché la presa di Mario non va?")
    assert "Mario" not in viste[0] and e["breve"] == "La presa di Mario va." and e["resoconto"] == "Mario e Anna."
    assert casa.vela("marionetta, annata, device_tracker.telefono") == "marionetta, annata, device_tracker.[tolto]"


@pytest.mark.parametrize("dove, chi", [("core.entity_registry", "entities"), ("core.device_registry", "devices"),
                                       ("core.area_registry", "areas")])
def test_l_etichetta_alessio_no_nasconde(casa, dove, chi):
    dep = Path(casa.cartella) / ".storage"
    (dep / "core.label_registry").write_text(json.dumps(
        {"data": {"labels": [{"label_id": "alessio_no", "name": "Alessio no"}]}}), encoding="utf-8")
    j = json.loads((dep / dove).read_text(encoding="utf-8"))
    j["data"][chi][0]["labels"] = ["alessio_no"]
    (dep / dove).write_text(json.dumps(j), encoding="utf-8")
    for nome, si_vede in (("alessio NO", False), ("", True), ("altra", True)):
        c = CasaDaFile(casa.cartella, nascosta=nome)
        try:
            assert (LUCE in {x["id"] for x in c.oggetti()}) is si_vede
            assert Strumenti(c).usa("stato", {"id": LUCE})[1] is not si_vede
            assert "switch.presa_mario" in {x["id"] for x in c.oggetti()}
        finally:
            c.chiudi()
