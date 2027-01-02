# Simulatore di Alessio sulla scheda da 3,5"

Dalla cartella del ramo, con il venv del progetto:

```
C:\Scripts\smalltv-coinquilino\.venv\Scripts\python simulatore\servi.py
```

Poi aprire http://127.0.0.1:8766/ . Ctrl+C per fermare. Risponde solo a questo PC e usa solo dati finti.

Con `--orecchio CARTELLA` capisce quello che si dice alla scheda vera: Whisper sul PC, senza rete (vedi `orecchio.py`).
Con `--bocca CARTELLA` parla con Piper invece che con la voce di Windows, sempre senza rete (vedi `bocca.py`).

Con `--scheda INDIRIZZO --token FILE` apre anche la porta 8767 sulla rete di casa, per la scheda vera: accetta solo lei,
col suo token, e non mostra la pagina (`firmware/freenove/LEGGIMI.md`). I comandi della pagina arrivano a tutte e due.

- `servi.py` server, `cervello.py` la parte finta della app, `protocollo.py` + `PROTOCOLLO.md` il contratto.
- `voce.py`: la voce di prova, quella italiana di Windows. Suona solo sulla scheda vera, non dal PC.
- `casona.py`: la casa finta da 400 o 800 oggetti e come ridurla (`CASA-GRANDE.md`).
- `casa_vantage.py`: la casa finta su tre livelli, con Vantage e musica in più stanze.
- `guasti.py`: guasti messi apposta in quella casa, con storia, automazioni e un log di seimila righe.
- `indaga.py`: prova le indagini su quei guasti con Claude vero, e dice costo e tempo.

**Indagini in sola lettura.** Nella casa a tre livelli scegli un guasto, poi scrivi o di' «perché la lampada della
cameretta non si accende?». Serve una chiave di Claude in un file fuori dal progetto: `servi.py --chiave FILE`. La
domanda e i dati della casa finta vanno a Claude, a pagamento. Senza chiave non esce niente, e Alessio lo dice. Con
`--claude-code` indaga invece il Claude Code di questo PC, con l'accesso di chi lo usa, e la chiave resta di riserva:
gli arrivano solo le letture della casa, nessuno dei suoi strumenti.
`--appunti FILE` è la memoria della casa (`examples/appunti-casa.md`). `--casa-vera FILE` aggiunge il bottone che manda
tutte le domande a una casa vera (`--ricorda FILE` conserva voce, età e casa scelte fra un avvio e l'altro): un programma tuo, fuori dal progetto, con una funzione `strumenti()`. Solo lettura. Gli
strumenti (`apps/coinquilino/indagine.py`) leggono soltanto: un comando non esiste proprio.
- `web/scheda.js`, `gesti.js`, `scena.js`, `giochi.js`, `alessio.js`, `rete.js`, `base.js`: quello che un domani farà la scheda.
- `CONFRONTO.md`: chi disegna cosa, con i numeri; `web/misure.js` li rifà.
- `web/pagina.js`: comandi e contatori, non andrà sulla scheda.

Test: `python -m pytest -q tests/test_simulatore.py`. I gesti si provano dalla console della pagina, nelle due età:
`(await import('/prove.js')).tutte()`. Per guardarli tutti insieme: `(await import('/prove.js')).guarda('bimbo')`.

## La app vera, con una casa finta

`ha_finto.py` è un Home Assistant finto su 127.0.0.1:8123 (token `casa-finta`): dieci stanze, musica, voce e, con `--orecchio`,
riconoscimento delle parole. Si usa con AppDaemon vero, in un venv a parte (`pip install appdaemon pillow`):
in `appdaemon.yaml` il plugin `hass` con quell'indirizzo, `http:` su `http://0.0.0.0:5050` e `api:`; in `apps/` la cartella
`apps/coinquilino`; nel file personale `display: board`. `POST /prova` cambia un'entità o manda un evento, `GET /prova` elenca
i comandi ricevuti.

## Col dito

| Dove | Gesto | Cosa succede |
|---|---|---|
| Sole o nuvola | tocca | la settimana, col foglio del giorno: pioggia, vento, alba e tramonto; toccando un altro giorno cambia |
| Sole o nuvola | trascina a destra | le prossime 12 ore; lasciato, torna ad adesso |
| Alessio | tocco, pressione lunga | ride; ascolta |
| Alessio | strofina piano, in fretta | si calma; ride per il solletico |
| Alessio | tira via | lo prendi in mano |
| Bambino | tira il ciuccio | protesta finché non glielo ridai, o se lo riprende dopo 20 secondi |
| Bambino | due tocchi | cucù |
| Ora grande | tira giù | timer da 1 a 90 minuti |
| Altoparlante | tocco; trascina | muto di tutta la scheda; volume (su o destra alza) |
| Foglio | su, giù, puntina | letto; «basta con questo argomento»; «ricordatelo» |
| Cielo vuoto | tocco | bolle da scoppiare |
| Cartello rosso | «Ho visto» | se ne va; finché dura resta un «!», che lo riapre |
| Casa | tocca una finestra | accende o spegne tutta la stanza (finto) |
| Casa | tieni premuta una finestra | com'è la stanza |
| Musica in più stanze | tocca il titolo | passa all'altra musica, se ce n'è una |
| Casa grande | trascina in giù o in su, o le frecce | cambia piano |
| Musica | gira il disco, trascina la copertina | avanti e indietro; volume |
| Radio | tocca play, − o + | dall'altoparlante della scheda; toccando il nome si cambia. La musica di casa sta in Altro, solo mentre suona. Nel simulatore è muta |
| Disegno | disegna | si appende in terrazza o parte in bottiglia (finto) |
| Bottiglia in terrazza | tocco | si apre |
| Icone in basso | tocca | meteo, casa, radio, altro, muto; a riposo compaiono al primo tocco e spariscono dopo 6 secondi |
| Ora piccola | tocca | torna a riposo; anche dal disegno |
| Altro | tocca | foto, disegno, timer (5, 10, 15, 30 minuti o a scelta), musica se suona, impostazioni |
| Impostazioni | tocca − o + | volume, luce di giorno, luce di notte (si vede per due secondi e mezzo); restano sulla scheda |
| Impostazioni | «Voce sì», «Voce no» | la voce di Alessio; radio e timer non c'entrano |
| Impostazioni | «Pulsantone sì», «Pulsantone no» | un tasto rotondo e grande a riposo, a destra, spento di fabbrica: fa quello che fa la barra in alto (breve muto, tenuto parli ad Alessio) |
| Impostazioni | «Ragazzino», «Bambino» | cambia Alessio; vince su quello che dice la app e resta sulla scheda |
| Nel vuoto | scorri di lato | cambia pagina: una scorciatoia, non serve saperla |

Cosa non simula è scritto in fondo alla pagina.
