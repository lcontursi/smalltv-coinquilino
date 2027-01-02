"""La casa vera per le indagini (indagine.py), letta dai file di Home Assistant. Niente token, niente comandi.

Si apre la cartella della configurazione e si legge soltanto: il database in sola lettura, le automazioni, i registri e
il log. Resta fuori quello che riguarda le persone (posizioni, telefoni, calendari, messaggi), e i nomi di chi abita in
casa diventano persona1, persona2... prima di uscire.

Limiti: si vedono solo gli oggetti che il recorder registra; i passi di un'automazione si conoscono solo se Home
Assistant li ha salvati, cosa che fa quando si spegne.
"""
import json
import os
import re
import sqlite3
import time
from datetime import datetime

import yaml

DOMINI_PRIVATI = ("person", "device_tracker", "camera", "image", "calendar", "todo", "notify", "conversation", "tts",
                  "stt", "ai_task", "zone", "input_text", "event", "geo_location")
SISTEMI_PRIVATI = ("mobile_app", "life360", "proximity", "google", "google_calendar", "telegram_bot", "shopping_list",
                   "local_todo", "seventeentrack", "nmap_tracker", "marketplace", "person", "ping", "imap",
                   "hass_claude_usage")
QUANTI = "zone.home"                                     # quante persone in casa: esce il numero, mai chi
FRESCO = 20                                              # secondi: dentro una domanda non si rilegge tutto ogni volta
LUNGO_VALORE = 200
COMANDATI = ("light", "switch", "climate", "cover", "fan", "lock", "media_player")
MANUALE = "non registrato: pulsante, app del produttore o il dispositivo da solo"
_POSTO = re.compile(r"\b(" + "|".join(DOMINI_PRIVATI[:2]) + r")\.(\w+)")


class _Yaml(yaml.SafeLoader):
    """I tag di Home Assistant (!secret, !include...) non si aprono: resta scritto che ci sono."""


_Yaml.add_multi_constructor("!", lambda carica, tag, nodo: f"[{tag}]")
_Yaml.add_constructor("!input", lambda carica, nodo: f"[input {nodo.value}]")


class CasaDaFile:
    def __init__(self, cartella, altri_nomi=(), nascosta=""):
        """altri_nomi: nomi e cognomi che Home Assistant non ha tra le persone ma usa altrove.
        nascosta: l'etichetta di Home Assistant messa a cio' che non si legge mai (oggetto, dispositivo o stanza)."""
        self.cartella, self.nascosta = cartella, nascosta.strip().lower()
        self._letto, self._ogg, self._aut = 0., [], []
        db = os.path.join(cartella, "home-assistant_v2.db").replace("\\", "/")
        self._db = sqlite3.connect("file:" + db.replace("?", "%3f").replace("#", "%23") + "?mode=ro", uri=True,
                                   timeout=10)
        self._db.execute("pragma query_only = on")
        self.nomi, cognomi = {}, []                      # nome -> persona1, cognome -> cognome1
        for p in self._deposito("person").get("items", []):
            primo = str(p.get("name") or "").split()
            if primo and len(primo[0]) > 2:
                self.nomi.setdefault(primo[0].lower(), f"persona{len(self.nomi) + 1}")
            cognomi += [c.lower() for c in primo[1:] if len(c) > 2]
        for n, c in enumerate(dict.fromkeys(c for c in cognomi if c not in self.nomi), 1):
            self.nomi[c] = f"cognome{n}"
        for n, a in enumerate((a.lower() for a in altri_nomi if a.lower() not in self.nomi), 1):
            self.nomi[a] = f"nome{n}"

    def chiudi(self):
        self._db.close()

    # ---------------------------------------------------------------- i nomi
    def vela(self, testo):
        for nome, al_posto in self.nomi.items():
            testo = re.sub(rf"(?<![^\W\d_]){re.escape(nome)}(?![^\W\d_])", al_posto, testo, flags=re.I)
        return _POSTO.sub(lambda m: m[0] if m[2].startswith("persona") else f"{m[1]}.[tolto]", testo)

    def svela(self, testo, slug=False):
        for nome, al_posto in self.nomi.items():
            testo = re.sub(rf"(?<![^\W\d_]){al_posto}(?!\d)", nome if slug else nome.capitalize(), testo, flags=re.I)
        return testo

    # ---------------------------------------------------------------- i file
    def _deposito(self, nome):
        try:
            with open(os.path.join(self.cartella, ".storage", nome), encoding="utf-8") as f:
                return json.load(f).get("data") or {}
        except FileNotFoundError:
            return {}

    def _yaml(self, nome):
        try:
            with open(os.path.join(self.cartella, nome), encoding="utf-8") as f:
                return yaml.load(f, _Yaml)  # noqa: S506  (e' un SafeLoader)
        except FileNotFoundError:
            return None

    def _col_modello(self, c, genere):
        """Un'automazione fatta con un blueprint ha solo i valori: le regole stanno nel file del modello."""
        usa = c.get("use_blueprint")
        nome = str(usa.get("path") or "") if isinstance(usa, dict) else ""
        if not nome or ".." in nome or os.path.isabs(nome):
            return c
        m = self._yaml(os.path.join("blueprints", genere, nome))
        return {**c, "regole del modello": {k: v for k, v in m.items() if k != "blueprint"}} if m else c

    @staticmethod
    def _accorcia(v):
        t = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
        return v if len(t) <= LUNGO_VALORE else t[:LUNGO_VALORE] + " [tagliato]"

    def _rileggi(self):
        if time.monotonic() - self._letto < FRESCO and self._letto:
            return
        zone = {a["id"]: a for a in self._deposito("core.area_registry").get("areas", [])}
        aree = {k: a["name"] for k, a in zone.items()}
        via = {x["label_id"] for x in self._deposito("core.label_registry").get("labels", [])
               if self.nascosta and str(x.get("name") or "").strip().lower() == self.nascosta}
        disp = {d["id"]: d for d in self._deposito("core.device_registry").get("devices", [])}
        reg = {e["entity_id"]: e for e in self._deposito("core.entity_registry").get("entities", [])}
        righe = self._db.execute(
            "select m.entity_id, s.state, coalesce(s.last_changed_ts, s.last_updated_ts), a.shared_attrs from states s "
            "join states_meta m on m.metadata_id = s.metadata_id "
            "left join state_attributes a on a.attributes_id = s.attributes_id "
            "where s.state_id in (select max(state_id) from states group by metadata_id)").fetchall()
        ogg, attive = [], {}
        for i, stato, da, attr in righe:
            e = reg.get(i, {})
            if i == QUANTI and str(stato).isdigit():     # gli attributi no: dentro c'e' l'elenco delle persone
                ogg.append({"id": i, "nome": "Persone in casa (solo quante)", "stanza": None, "stato": stato,
                            "sistema": "presenza", "da": datetime.fromtimestamp(da), "attributi": {}})
                continue
            if stato is None or i.split(".")[0] in DOMINI_PRIVATI or e.get("platform") in SISTEMI_PRIVATI:
                continue
            a = json.loads(attr) if attr else {}
            d = disp.get(e.get("device_id"), {})
            z = zone.get(e.get("area_id") or d.get("area_id"), {})
            if via and any(via & set(x.get("labels") or ()) for x in (e, d, z)):
                continue
            ogg.append({"id": i, "nome": a.pop("friendly_name", None) or e.get("name") or e.get("original_name") or i,
                        "stanza": aree.get(e.get("area_id") or d.get("area_id")), "stato": self._accorcia(stato),
                        "sistema": e.get("platform") or "", "da": datetime.fromtimestamp(da),
                        "attributi": {k: self._accorcia(v) for k, v in a.items()
                                      if k not in ("entity_picture", "icon", "supported_features")}})
            if i.startswith("automation."):
                attive[i] = stato != "off"
        self._ogg, self._aut = ogg, self._automazioni_lette(reg, attive)
        self._letto = time.monotonic()

    def _automazioni_lette(self, reg, attive):
        partite = {}                                     # last_triggered non sta nel database: valgono gli eventi
        for quando, dati in self._partenze():
            partite.setdefault(json.loads(dati).get("entity_id"), datetime.fromtimestamp(quando))
        per_id = {str(e["unique_id"]): i for i, e in reg.items() if i.startswith("automation.")}
        interni = {e["id"]: i for i, e in reg.items()}                    # le automazioni dell'editor usano questi
        di_disp, di_area = {}, {}
        disp_area = {d["id"]: d.get("area_id") for d in self._deposito("core.device_registry").get("devices", [])}
        for i, e in reg.items():
            di_disp.setdefault(e.get("device_id"), set()).add(i)
            di_area.setdefault(e.get("area_id") or disp_area.get(e.get("device_id")), set()).add(i)
        scritte = [(per_id.get(str(c.get("id")), f"automation.{c.get('id')}"), str(c.get("alias") or ""),
                    self._col_modello(c, "automation"))
                   for c in self._yaml("automations.yaml") or [] if isinstance(c, dict)]
        scritte += [(f"script.{k}", str(c.get("alias") or k), self._col_modello(c, "script"))
                    for k, c in (self._yaml("scripts.yaml") or {}).items()
                    if isinstance(c, dict)]
        fuori = []
        for i, nome, c in scritte:
            parole = set(re.findall(r"[\w.]+", json.dumps(c, ensure_ascii=False, default=str)))
            nomina = {p for p in parole if "." in p} | {interni[p] for p in parole & interni.keys()}
            for gruppi in (di_disp, di_area):
                for p in parole & {k for k in gruppi if k}:
                    nomina |= gruppi[p]
            fuori.append({"id": i, "nome": nome, "attiva": attive.get(i, True), "config": c, "nomina": nomina,
                          "ultima": partite.get(i)})
        return fuori

    def _partenze(self):
        """Automazioni e script partiti, dal piu' recente: (quando, dati)."""
        return self._db.execute(
            "select e.time_fired_ts, d.shared_data from events e join event_types t using (event_type_id) "
            "join event_data d on d.data_id = e.data_id where t.event_type in ('automation_triggered', "
            "'script_started') order by e.time_fired_ts desc")

    # ---------------------------------------------------------------- quello che chiedono gli strumenti
    def adesso(self):
        return datetime.now()

    def oggetti(self):
        self._rileggi()
        return self._ogg

    def automazioni(self):
        self._rileggi()
        return self._aut

    def storia(self, id, dal):
        righe = self._db.execute(
            "select s.state, s.last_updated_ts, s.context_id_bin, s.context_user_id_bin from states s "
            "join states_meta m on m.metadata_id = s.metadata_id where m.entity_id = ? and s.last_updated_ts >= ? "
            "order by s.last_updated_ts", (id, dal.timestamp())).fetchall()
        fuori, prima = [], None
        for stato, t, contesto, utente in righe:
            if stato is None or stato == prima:          # sono cambiati solo gli attributi
                continue
            prima = stato
            fuori.append((datetime.fromtimestamp(t), self._accorcia(stato), self._chi(contesto, utente)
                          or (MANUALE if id.split(".")[0] in COMANDATI else "")))
        return fuori

    def _chi(self, contesto, utente):
        if contesto:
            for tipo, dati in self._db.execute(
                    "select t.event_type, d.shared_data from events e join event_types t using (event_type_id) "
                    "left join event_data d on d.data_id = e.data_id where e.context_id_bin = ? "
                    "and t.event_type in ('automation_triggered', 'script_started')", (contesto,)):
                nome = json.loads(dati or "{}").get("name", "")
                return f"{'automazione' if tipo.startswith('auto') else 'script'}: {nome}"
        return "comando dall'app, dalla plancia o da un programma collegato" if utente else ""

    def tracce(self, id):
        """Le partenze dal registro degli eventi, sempre aggiornate; i passi solo se Home Assistant li ha salvati."""
        salvate = {}
        for lista in self._deposito("trace.saved_traces").values():
            for x in lista if isinstance(lista, list) else []:
                t = x.get("extended_dict") or {}
                salvate[t.get("run_id")] = t
        fuori = []
        for quando, dati in self._partenze():
            d = json.loads(dati)
            if d.get("entity_id") != id:
                continue
            t = salvate.get(d.get("run_id"))
            passi = [f"{k}: {self._accorcia(v[-1].get('error') or v[-1].get('result') or 'fatto')}"
                     for k, v in (t["trace"] if t else {}).items() if v]
            fuori.append({"quando": datetime.fromtimestamp(quando), "causa": d.get("source") or "non detta",
                          "passi": passi or ["passi non salvati"],
                          "esito": (t.get("error") or t.get("script_execution") or "?") if t else "non si sa"})
            if len(fuori) == 15:
                break
        return fuori

    def registro(self):
        righe = []
        for nome in ("home-assistant.log.1", "home-assistant.log"):
            try:
                with open(os.path.join(self.cartella, nome), encoding="utf-8", errors="replace") as f:
                    righe += f.read().splitlines()
            except FileNotFoundError:
                pass
        return righe
