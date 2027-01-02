# Le indagini di Alessio con il proprio Claude Code

Alessio risponde a domande sulla casa («perché la luce del corridoio era accesa?», «ci sono problemi nel log?») leggendo Home
Assistant, senza cambiare niente. A ragionare è il **Claude Code di chi abita lì**, su un suo PC acceso. Ogni casa usa il
proprio, con il proprio accesso: questo programma non legge, non chiede e non conserva nessuna credenziale.

```
Alessio (AppDaemon) ── domanda ──▶ PC (indagini.py) ──▶ claude -p, senza strumenti suoi
        ◀── «leggi questo» ──            fino a 24 letture
        ── testo ripulito ──▶
```

Le letture le fa Alessio a casa sua e partono senza nomi delle persone, chiavi e indirizzi. Claude Code non ha né file, né comandi, né rete:
se all'avvio dichiara uno strumento in più, la risposta si butta.

## Sul PC

Servono Python 3.11 o più recente, questo progetto e Claude Code con l'accesso già fatto (`claude`, poi `/login`).

1. Un gettone di almeno 16 caratteri in un file, fuori dal progetto.
2. `python servizi/indagini/indagini.py --gettone FILE --indirizzo 0.0.0.0` (senza `--indirizzo` risponde solo allo stesso PC).
3. Il firewall deve far entrare la porta **10230** dalla rete di casa, e mai da internet. Il collegamento non è cifrato.
4. Per averlo sempre acceso: un'attività all'accesso (Windows) o un servizio utente (Linux, Mac).

L'accesso di Claude Code scade: quando succede il programma scrive «non riuscita» e Alessio passa all'API, se ha la chiave.
Ogni domanda consuma i limiti dell'abbonamento, non soldi.

## Nella app

`house_config`, `house_notes`, `claude_code_url` e `claude_code_token`: sono spiegati in `examples/coinquilino_personale.yaml`.
