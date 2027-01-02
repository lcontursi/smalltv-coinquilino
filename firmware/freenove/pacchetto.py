"""Prepara la cartella da dare a chi riceve la scheda: il programma compilato, i sorgenti, le impronte SHA-256.

    python firmware/freenove/pacchetto.py CARTELLA_NUOVA --istruzioni FILE.md [--vietate FILE]

Prima si compila (python -m platformio run -e alessio). --vietate: un file con una parola per riga, nomi o indirizzi che
non devono uscire: se una compare, il pacchetto non si fa. Il decodificatore della radio e' GPL-3.0: chi riceve il
programma compilato deve ricevere anche i sorgenti, e qui ci sono.
"""
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
RADICE = QUI.parent.parent
FATTO = QUI / ".pio" / "build" / "alessio"
LIBRERIA = QUI / ".pio" / "libdeps" / "alessio" / "libhelix"
INDIRIZZI = re.compile(rb"[A-Za-z]:[\\/]+Users[\\/]+\w+")
SCRIVERE = """# Scrivere Alessio sulla scheda

Scheda: Freenove ESP32-S3 Display 3,5" (FNK0104N), 16 MB. Serve `pip install esptool`. Prima la
copia di quello che c'e':

    esptool --port PORTA read-flash 0 0x1000000 copia.bin

**Scheda nuova, o da rifare da capo** (cancella Wi-Fi, collegamento e disegni):

    esptool --chip esp32s3 --port PORTA write-flash 0x0 alessio-completo.bin

**Scheda che ha gia' Alessio** (Wi-Fi e scelte restano):

    esptool --chip esp32s3 --port PORTA write-flash 0x10000 alessio-aggiorna.bin

Le impronte sono in `SHA256SUMS.txt`. I sorgenti sono in `progetto/` (licenza MIT) e in `sorgenti-terzi/`
(codec-helix, GPL-3.0; i file di RealNetworks hanno la loro licenza in testa). Il programma compilato li contiene
entrambi, quindi chi lo passa ad altri deve dare anche questi sorgenti. Si ricompila come spiega
`progetto/firmware/freenove/LEGGIMI.md`.
"""


def impronta(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def controlla(cartella, vietate):
    """I file in cui c'e' una parola vietata o la cartella personale di chi compila -> [(file, perche')]"""
    parole = [re.compile(rb"(?<![A-Za-z0-9])" + re.escape(p.encode()) + rb"(?![A-Za-z0-9])", re.I) for p in vietate]
    male = []
    for f in sorted(x for x in cartella.rglob("*") if x.is_file()):
        b, nome = f.read_bytes(), str(f.relative_to(cartella))
        if INDIRIZZI.search(b):
            male.append((nome, "una cartella personale"))
        male += [(nome, f"parola vietata n. {n}") for n, p in enumerate(parole, 1) if p.search(b)]
    return male


def completo(uscita):
    """Un file solo, da scrivere all'inizio della memoria: avvio, tabella delle zone e programma."""
    pacchetti = Path.home() / ".platformio" / "packages"
    avvio = pacchetti / "framework-arduinoespressif32" / "tools" / "partitions" / "boot_app0.bin"
    subprocess.run([sys.executable, str(pacchetti / "tool-esptoolpy" / "esptool.py"), "--chip", "esp32s3", "merge_bin",
                    "-o", str(uscita), "--flash_mode", "keep", "--flash_freq", "keep", "--flash_size", "keep",
                    "0x0", str(FATTO / "bootloader.bin"), "0x8000", str(FATTO / "partitions.bin"),
                    "0xe000", str(avvio), "0x10000", str(FATTO / "firmware.bin")],
                   check=True, stdout=subprocess.DEVNULL)


def main():
    a = argparse.ArgumentParser(description="Il pacchetto per chi riceve la scheda")
    a.add_argument("cartella", type=Path, help="una cartella che non esiste ancora, fuori dal progetto")
    a.add_argument("--istruzioni", type=Path, required=True)
    a.add_argument("--vietate", type=Path)
    o = a.parse_args()
    dove = o.cartella.resolve()
    if dove.exists() or RADICE in dove.parents:
        sys.exit("La cartella deve essere nuova e fuori dal progetto: non ho toccato niente.")
    testo = o.istruzioni.read_text(encoding="utf-8")
    if "[MANCA" in testo:
        sys.exit("Nelle istruzioni c'e' ancora un [MANCA]: non ho fatto niente.")
    righe = o.vietate.read_text(encoding="utf-8-sig").splitlines() if o.vietate else []
    vietate = [r.strip() for r in righe if r.strip()]
    progetto = dove / "progetto"
    elenco = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=RADICE, check=True,
                            capture_output=True).stdout.decode("utf-8").split("\0")
    for nome in filter(None, elenco):
        if (RADICE / nome).is_file():                    # cancellato ma non ancora tolto da git
            (progetto / nome).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(RADICE / nome, progetto / nome)
    shutil.copytree(LIBRERIA, dove / "sorgenti-terzi" / "codec-helix", ignore=shutil.ignore_patterns(".git", ".piopm"))
    completo(dove / "alessio-completo.bin")
    shutil.copyfile(FATTO / "firmware.bin", dove / "alessio-aggiorna.bin")
    (dove / "SCRIVERE-LA-SCHEDA.md").write_text(SCRIVERE, encoding="utf-8", newline="\n")
    if male := controlla(dove, vietate):                 # le istruzioni no: sono scritte per quella casa
        shutil.rmtree(dove)
        sys.exit("Non fatto, ci sono cose che non devono uscire:\n" + "\n".join(f"  {f}: {p}" for f, p in male[:40]))
    (dove / o.istruzioni.name).write_text(testo, encoding="utf-8", newline="\n")
    righe = [f"{impronta(f)}  {f.name}" for f in sorted(dove.glob("*.bin"))]
    (dove / "SHA256SUMS.txt").write_text("\n".join(righe) + "\n", encoding="ascii", newline="\n")
    print("\n".join(righe) + f"\nPronto: {dove}")


if __name__ == "__main__":
    main()
