# Simulatore di Alessio sulla scheda da 3,5"

Dalla cartella del ramo, con il venv del progetto:

```
C:\Scripts\smalltv-coinquilino\.venv\Scripts\python simulatore\servi.py
```

Poi aprire http://127.0.0.1:8766/ . Ctrl+C per fermare. Risponde solo a questo PC e usa solo dati finti.

- `servi.py` server, `cervello.py` la parte finta della app, `protocollo.py` + `PROTOCOLLO.md` il contratto.
- `web/scheda.js`, `gesti.js`, `scena.js`, `giochi.js`, `alessio.js`, `rete.js`, `base.js`: quello che un domani farà la scheda.
- `CONFRONTO.md`: chi disegna cosa, con i numeri; `web/misure.js` li rifà.
- `web/pagina.js`: comandi e contatori, non andrà sulla scheda.

Test: `python -m pytest -q tests/test_simulatore.py`. I gesti si provano dalla console della pagina, nelle due età:
`(await import('/prove.js')).tutte()`. Per guardarli tutti insieme: `(await import('/prove.js')).guarda('bimbo')`.

## Col dito

| Dove | Gesto | Cosa succede |
|---|---|---|
| Sole o nuvola | trascina a destra | le prossime 12 ore; lasciato, torna ad adesso |
| Alessio | tocco, pressione lunga | ride; ascolta |
| Alessio | strofina piano, in fretta | si calma; ride per il solletico |
| Alessio | tira via | lo prendi in mano |
| Bambino | tira il ciuccio | protesta finché non glielo ridai, o se lo riprende dopo 20 secondi |
| Bambino | due tocchi | cucù |
| Ora | tira giù | timer da 1 a 90 minuti |
| Foglio | su, giù, puntina | letto; «basta con questo argomento»; «ricordatelo» |
| Cielo vuoto | tocco | bolle da scoppiare |
| Casa | tocca una finestra | accende o spegne (finto) |
| Musica | gira il disco, trascina la copertina | avanti e indietro; volume |
| Disegno | disegna | si appende in terrazza o parte in bottiglia (finto) |
| Bottiglia in terrazza | tocco | si apre |
| Nel vuoto | scorri di lato | cambia pagina |

Cosa non simula è scritto in fondo alla pagina.
