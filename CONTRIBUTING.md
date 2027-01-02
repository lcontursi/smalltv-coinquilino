# Lavorare insieme ad Alessio

*In English: open an issue first, work on your own branch, send a small pull request, keep tests and ruff green, and never commit
personal data (names, addresses, tokens, entity ids of a real home). Code comments and Alessio's texts are in Italian.*

Ognuno può lavorare con il proprio Claude Code: le regole per lui stanno in `CLAUDE.md` e le legge da solo.

## Il giro

1. **Una segnalazione** (issue) dice che cosa non va o che cosa si vuole. Chi la prende se la assegna, così non ci si lavora in due.
2. **Un ramo proprio**, partendo da `main` aggiornato: `git switch main`, `git pull`, `git switch -c nome-breve`.
3. **Modifiche piccole**, una cosa per volta, con le prove.
4. **Una pull request.** Entra in `main` solo con le prove verdi e l'ok di chi tiene il progetto. Mai spinte dirette su `main`.
5. Dopo l'unione il ramo si cancella, e per il lavoro dopo se ne fa uno nuovo.

Se due rami toccano gli stessi file, ci si accorda nella segnalazione prima di scrivere codice.

## Chi tocca che cosa

| Parte | Regola |
|---|---|
| Installazione, Vantage, avvisi, guide | libera: meglio chi ha la casa vera su cui provarle |
| Personaggio, grafica, testi di Alessio, voce | prima si concorda nella segnalazione |
| Protocollo fra app e scheda | cambia insieme in `protocollo.py`, simulatore e firmware, nella stessa pull request |
| Che cosa Alessio può comandare | non si allarga senza l'ok di chi tiene il progetto |
| Numero di versione e `CHANGELOG.md` | li cambia chi pubblica la versione |

## Niente dati personali: il repo è pubblico

Quello che si pubblica resta visibile anche dopo averlo cancellato. Vale per codice, prove, commit, rami, segnalazioni, schermate e log.

- **Mai:** nomi di famiglia, indirizzi di rete, token, chiavi, chat ID, nomi veri degli oggetti di casa, foto.
- **Le impostazioni vere** stanno in `coinquilino_personale.yaml`, che git ignora.
- **I valori finti ammessi** sono quelli già usati: `192.168.1.50`, `person.mario`, `light.studio`.
- **Le istruzioni private per il proprio Claude Code** stanno in `CLAUDE.local.md`, che git ignora.
- **Il proprio elenco:** in un file `personali.txt` nella cartella del progetto (git lo ignora) si mettono, una per riga, le parole che non
  devono uscire. `tests/test_personali.py` si ferma se ne trova una, e anche se trova indirizzi, chiavi o email non di esempio.
- Se qualcosa è già uscito: la chiave o il token si cambiano subito, poi si avvisa chi tiene il progetto.

## Preparare il PC

```
git clone https://github.com/lcontursi/smalltv-coinquilino.git
cd smalltv-coinquilino
python -m venv .venv
.venv/Scripts/python -m pip install pillow requests pyyaml aiohttp numpy pytest ruff fonttools
.venv/Scripts/python -m pytest -q
```

Su Linux e Mac è `.venv/bin/python`. Serve Python 3.11 o più recente. Per il firmware della scheda: `firmware/freenove/LEGGIMI.md`.
Per provare senza casa e senza scheda: `simulatore/LEGGIMI.md`.

Il codice è sotto licenza MIT: chi manda una modifica accetta che esca con la stessa licenza.
