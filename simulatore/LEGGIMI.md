# Simulatore di Alessio sulla scheda da 3,5"

Dalla cartella del ramo, con il venv del progetto:

```
C:\Scripts\smalltv-coinquilino\.venv\Scripts\python simulatore\servi.py
```

Poi aprire http://127.0.0.1:8766/ . Ctrl+C per fermare. Risponde solo a questo PC e usa solo dati finti.

- `servi.py` server, `cervello.py` la parte finta della app, `protocollo.py` + `PROTOCOLLO.md` il contratto.
- `web/scheda.js`, `scena.js`, `alessio.js`, `rete.js`, `base.js`: quello che un domani farà la scheda.
- `CONFRONTO.md`: chi disegna cosa, con i numeri; `web/misure.js` li rifà.
- `web/pagina.js`: comandi e contatori, non andrà sulla scheda.

Test: `python -m pytest -q tests/test_simulatore.py`. Il disegno e il tocco si provano a mano nel browser.
Cosa non simula è scritto in fondo alla pagina.
