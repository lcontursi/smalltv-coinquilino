"""Dice alla scheda a quale Wi-Fi e a quale PC collegarsi. Lo lancia chi conosce la password:

    python firmware/freenove/collega.py --token FILE      (--dimentica per cancellare tutto dalla scheda)

La password si scrive qui, non si vede e non finisce in nessun file del PC: passa dal cavo alla memoria della scheda.
Li' resta leggibile a chi ha la scheda in mano, come in quasi tutti gli oggetti di casa.
Il token invece e' un codice inventato adesso: resta in un file fuori dal progetto, e lo legge anche il simulatore.
"""
import argparse
import getpass
import json
import secrets
import socket
import sys
import time
from pathlib import Path


def indirizzo():
    """L'indirizzo di questo PC sulla rete di casa (non si manda niente: si guarda solo da dove uscirebbe)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]


def main():
    import serial

    p = argparse.ArgumentParser(description="Collega la scheda al Wi-Fi e al simulatore")
    p.add_argument("--com", default="COM8")
    p.add_argument("--casa", help="indirizzo del PC col simulatore (se manca, questo PC)")
    p.add_argument("--porta", type=int, default=8767, help="8767 il simulatore, 5050 AppDaemon")
    p.add_argument("--via", default="scheda", help="scheda = il simulatore, app/alessio = la app vera")
    p.add_argument("--token", type=Path, help="file del token, fuori dal progetto: se non c'e' lo crea")
    p.add_argument("--dimentica", action="store_true")
    p.add_argument("--sposta", action="store_true", help="cambia solo la app a cui collegarsi: il Wi-Fi resta quello")
    a = p.parse_args()
    if not a.dimentica and not a.token:
        p.error("serve --token FILE")
    if a.dimentica:
        riga = "{}"
    else:
        wifi = {}
        if not a.sposta:
            wifi = {"rete": input("Nome della rete Wi-Fi (2,4 GHz): ").strip(),
                    "chiave": getpass.getpass("Password (non si vede mentre scrivi): ")}
            if not wifi["rete"]:
                sys.exit("Manca il nome della rete: non ho cambiato niente.")
        if not a.token.exists():
            a.token.write_text(secrets.token_urlsafe(16), encoding="ascii")
        riga = json.dumps({**wifi, "casa": a.casa or indirizzo(), "porta": a.porta, "via": "/" + a.via.strip("/"),
                           "token": a.token.read_text(encoding="ascii").strip()}, ensure_ascii=False)
    s = serial.Serial(timeout=.2)
    s.port, s.baudrate, s.dtr, s.rts = a.com, 115200, False, False
    try:
        s.open()
    except serial.SerialException:
        sys.exit(f"Non riesco ad aprire {a.com}: scheda scollegata, o porta gia' usata da un altro programma.")
    with s:
        s.reset_input_buffer()
        dati = ("W" + riga + "\n").encode()
        for i in range(0, len(dati), 48):            # a pezzetti: la scheda legge fra un fotogramma e l'altro
            s.write(dati[i:i + 48])
            time.sleep(.05)
        fine = time.time() + 30
        while time.time() < fine:
            t = s.readline().decode("utf-8", "replace").strip()
            if t.startswith("rete:"):
                print(t)
                if "collegata alla app" in t or "non impostata" in t:
                    return
    print("Mezzo minuto senza risposta dalla app: il simulatore e' acceso?")


if __name__ == "__main__":
    main()
