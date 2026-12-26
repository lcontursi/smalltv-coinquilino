"""3.13 (EV): Alessio guarda il riscaldamento e avvisa. Non comanda niente.

Calcoli puri, senza Home Assistant: l'app passa un campione al minuto (`campione`) e riceve
gli avvisi da mandare. Lo stato (medie del giorno, episodi gia' avvisati) si salva in memoria
con `to_json` / `from_json`.

Il gas e' una STIMA tarata sulle bollette (gas del giorno ≈ k × (dentro − fuori − apporti),
k 0,61–0,86, centrale 0,72): le ore in cui il termostato chiede caldo non sono fiamma (la
caldaia modula e si spegne sul suo termostato dell'acqua), servono solo per confrontare i giorni.
"""
from datetime import datetime

K = (0.61, 0.72, 0.86)       # Smc per °C·giorno: minimo, centrale, massimo
APPORTI = 3.0                 # °C regalati da persone, sole, elettrodomestici
GIORNI_TENUTI = 400

DEFAULT = {
    "away_minutes": 15,       # Tado in "Fuori casa" con gente in casa da...
    "empty_minutes": 60,      # tutti fuori e riscaldamento acceso da...
}


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def stima(dentro, fuori):
    """(minimo, centrale, massimo) in Smc per un giorno con queste medie; None senza dati."""
    if dentro is None or fuori is None:
        return None
    gradi = max(0.0, dentro - fuori - APPORTI)
    return tuple(round(k * gradi, 1) for k in K)


class Riscaldamento:
    def __init__(self, cfg=None, stato=None):
        cfg = cfg or {}
        self.cfg = {k: (_f(cfg.get(k)) if _f(cfg.get(k)) is not None else v) for k, v in DEFAULT.items()}
        self.giorni = {}          # "AAAA-MM-GG" -> {"s": secondi, "di": °C·s dentro, "sd": s con dentro,
                                  #                  "fu": °C·s fuori, "sf": s con fuori, "r": s di richiesta}
        self.ep = {}              # episodi: nome -> {"da": inizio, "detto": bool}
        self.ultimo = None
        if stato:
            self.from_json(stato)

    # ── stato ────────────────────────────────────────────────────────────────
    def to_json(self):
        return {"giorni": self.giorni, "ep": self.ep}

    def from_json(self, d):
        self.giorni = dict((d or {}).get("giorni") or {})
        self.ep = dict((d or {}).get("ep") or {})

    # ── campioni ─────────────────────────────────────────────────────────────
    def campione(self, now, dentro=None, fuori=None, richiesta=False, acceso=False,
                 preset=None, in_casa=None, notte=False):
        """Un campione (di solito al minuto). in_casa: quanti sono in casa (None = non si sa).
        Restituisce gli avvisi da mandare adesso (di notte nessuno: aspettano la mattina)."""
        ts = now.timestamp()
        dt = 0.0 if self.ultimo is None else min(max(ts - self.ultimo, 0.0), 300.0)
        self.ultimo = ts
        g = self.giorni.setdefault(now.date().isoformat(), {"s": 0, "di": 0, "sd": 0, "fu": 0, "sf": 0, "r": 0})
        if dt:
            g["s"] += dt
            if dentro is not None:
                g["di"] += dentro * dt
                g["sd"] += dt
            if fuori is not None:
                g["fu"] += fuori * dt
                g["sf"] += dt
            if richiesta:
                g["r"] += dt
        for d in sorted(self.giorni)[:-GIORNI_TENUTI]:
            del self.giorni[d]

        c = self.cfg
        avvisi = []
        via = preset == "away" and bool(in_casa)
        if self._episodio("fuori_casa", via, ts, c["away_minutes"] * 60, notte):
            avvisi.append("Il Tado è in \"Fuori casa\" ma qualcuno è in casa: se avete freddo, "
                          "rimettetelo su \"In casa\".")
        # 3.15.1 (FG): gia' in "Fuori casa" (l'automazione di HA, o qualcuno a mano): niente da dire
        vuota = in_casa == 0 and acceso and preset != "away"
        if self._episodio("vuota", vuota, ts, c["empty_minutes"] * 60, notte):
            avvisi.append(f"Siete tutti fuori da più di {c['empty_minutes']:g} minuti e il riscaldamento "
                          "è acceso. Se starete fuori a lungo, conviene metterlo in \"Fuori casa\".")
        return avvisi

    def _episodio(self, nome, vero, ts, durata, notte):
        """Vero da almeno `durata` secondi e non ancora detto: True una volta sola."""
        if not vero:
            self.ep.pop(nome, None)
            return False
        e = self.ep.setdefault(nome, {"da": ts, "detto": False})
        if e["detto"] or notte or ts - e["da"] < durata:
            return False
        e["detto"] = True
        return True

    # ── conti ────────────────────────────────────────────────────────────────
    def giorno(self, d):
        """Medie e stima di un giorno ("AAAA-MM-GG"), o None."""
        g = self.giorni.get(d)
        if not g or not g["s"]:
            return None
        dentro = g["di"] / g["sd"] if g["sd"] else None
        fuori = g["fu"] / g["sf"] if g["sf"] else None
        return {"dentro": dentro, "fuori": fuori, "ore": g["r"] / 3600, "coperto": g["s"] / 86400,
                "gas": stima(dentro, fuori)}

    def periodo(self, giorni):
        """Somma delle stime su una lista di giorni (solo quelli con i dati)."""
        tot = [0.0, 0.0, 0.0]
        ore, n = 0.0, 0
        for d in giorni:
            x = self.giorno(d)
            if not x:
                continue
            ore += x["ore"]
            if x["gas"]:
                n += 1
                for i in range(3):
                    tot[i] += x["gas"][i]
        return {"gas": tuple(round(v, 1) for v in tot) if n else None, "giorni": n, "ore": ore}

    def testo(self, now=None):
        """Riassunto per la chat: oggi (finora), ieri, questo mese. Sempre come stima."""
        now = now or datetime.now()
        oggi = now.date().isoformat()
        righe = []

        def gas(t):
            return f"circa {t[1]:.1f} Smc (tra {t[0]:.1f} e {t[2]:.1f})"

        x = self.giorno(oggi)
        if x:
            pezzi = [f"il termostato ha chiesto caldo per {x['ore']:.1f} ore"]
            if x["dentro"] is not None:
                pezzi.append(f"in casa in media {x['dentro']:.1f} gradi")
            if x["fuori"] is not None:
                pezzi.append(f"fuori {x['fuori']:.1f}")
            righe.append("Oggi finora: " + ", ".join(pezzi) + ".")
        ieri = sorted(d for d in self.giorni if d < oggi)[-1:]
        if ieri:
            y = self.giorno(ieri[0])
            if y and y["gas"] and y["coperto"] > 0.8:
                righe.append(f"Ieri: gas stimato {gas(y['gas'])}, caldo chiesto per {y['ore']:.1f} ore.")
        mese = [d for d in self.giorni if d.startswith(oggi[:7]) and d < oggi]
        p = self.periodo(mese)
        if p["gas"]:
            righe.append(f"Questo mese ({p['giorni']} giorni misurati): gas stimato {gas(p['gas'])}.")
        if righe:
            righe.append("Il gas è una stima dalle temperature, tarata sulle bollette dell'inverno "
                         "scorso: le ore di richiesta non sono fiamma accesa.")
        return " ".join(righe)
