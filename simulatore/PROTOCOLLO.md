# Protocollo fra la app e la scheda, versione 1

La scheda apre un WebSocket verso la app (`/scheda`). Testo = JSON con il campo `t`. Binario = pezzi d'immagine.
Il codice che lo parla: `protocollo.py` (app) e `web/rete.js` (scheda). **Bozza provata solo nel simulatore.**

## Apertura

1. Scheda: `{"t":"ciao","v":1,"token":"…","pezzi":[id, …]}`, dove `pezzi` sono le immagini che ha già.
2. App: `{"t":"benvenuto","v":1}`, poi lo `stato` completo, poi solo le immagini che mancano.
   Token o versione sbagliati: `{"t":"errore","perche":"token"}` (o `"versione"`) e chiusura.

## Dalla app

| `t` | Campi | Note |
|---|---|---|
| `stato` | tutto quello che c'è da mostrare | sempre completo, mai a differenze: basta l'ultimo |
| `pezzo` | `id`, `uso` (`foto`, `copertina`), `largo`, `alto`, `formato`, `byte` | annuncia i blocchi che seguono |
| `aereo` | `da`, `a` | passa e basta: se la rete manca si perde |
| `vivo` | | ogni 5 secondi |
| `errore` | `perche` | |

Campi di `stato`: `ora` (null = orologio della scheda; un numero solo nel simulatore), `eta` (`ragazzo`, `bimbo`),
`umore`, `festa`, `voce`, `notte` (`[inizio, fine]` in minuti, o null), `meteo` (`dal`, `cielo`, `gradi`, `settimana`, `ore`),
`persone`, `stanze` (`[nome, gradi, luce]`), `musica` (anche `volume`, 0–100), `foto`, `domanda` (`id`, `testo`),
`frase` (`id`, `testo`, `tema` o null), `bottiglia` (`id`, `da`, `testo`, `tratti`, o null), `pensa`.

`meteo.dal` è la data del primo giorno di `settimana`, `AAAA-MM-GG`: senza rete la scheda toglie i giorni passati.
`meteo.ore` = `{"gradi":[…],"cielo":"…"}`, 48 ore dalla mezzanotte di `dal`; una lettera per ora: `s` sole, `n` nuvole,
`p` pioggia, `t` temporale, `g` neve. Se mancano, il sole non si trascina.

`tratti` = `[[colore, x, y, x, y, …], …]`, numeri interi su un foglio 312×222, colori 0–2. Al massimo 200 tratti e
1500 punti in tutto: chi riceve rifiuta il resto.

**`voce` vale solo se è esattamente `true`.** Interruttore spento, mancante o `unavailable`: la frase resta scritta.

### Blocchi d'immagine

16 byte di testa, little-endian: `"AL"`, versione (1 byte), tipo (1 = immagine), `id` (4), posizione (4), totale (4).
Poi al massimo 4096 byte. Pixel RGB565, byte alto per primo. L'`id` è il CRC-32 di tutti i byte dell'immagine.

## Dalla scheda

| `t` | Campi | Quando |
|---|---|---|
| `ciao` | `v`, `token`, `pezzi` | per primo |
| `tocco` | `cosa` (`alessio`, `musica`), `gesto` (`tocco`, `lungo`, `pausa`, `avanti`) | la reazione è già partita sulla scheda |
| `risposta` | `id`, `si` | Sì / No a una domanda |
| `vista` | `id` | frase letta o chiusa, bottiglia letta |
| `foglio` | `id`, `gesto` (`ricorda`, `basta`) | puntina o strappo. Dopo `basta` la app **chiede conferma** |
| `luce` | `stanza`, `accesa` | dito su una finestra. La finestra cambia solo quando lo dice lo `stato` |
| `musica_va` | `secondi` | disco girato, quando si lascia |
| `volume` | `valore`, 0–100 | copertina trascinata, quando si lascia |
| `disegno` | `dove` (`terrazza`, `amico`), `tratti` | disegno finito |
| `testo` | `testo`, massimo 300 caratteri | quello che ha detto la persona |
| `vivo` | | ogni 10 secondi |

## Regole che evitano i blocchi

- Un'immagine si mostra solo se completa e con il CRC giusto. Fino ad allora resta quella di prima.
- Tre secondi senza dati con un'immagine a metà: la scheda butta il pezzo, chiude e ricomincia da `ciao`.
- Dodici secondi di silenzio: collegamento perso. La app chiude dopo 30 secondi senza messaggi.
- Riprova dopo 0,5 secondi, poi raddoppia fino a 5.
- `luce` senza conferma entro 4 secondi: la scheda dice «non risponde» e la finestra resta com'era.
- `foglio` e `vista` della bottiglia, se la rete manca, aspettano sulla scheda e partono al ritorno. `luce`, `volume`,
  `musica_va` e `disegno` per l'amico no: un comando vecchio non deve partire dopo.
- `vista` e `risposta` si ripetono se lo `stato` contiene ancora lo stesso `id`. La app ignora gli `id` vecchi, quindi
  ripetere non fa danni. Gli `id` non si ripetono dopo un riavvio della app.

## Quando la rete manca

- La scheda salva l'ultimo `stato` in memoria fissa: subito se cambiano `eta`, `voce` o `notte`, altrimenti al massimo
  ogni 10 minuti. All'accensione riparte da lì, senza frasi, domande o musica di allora.
- Dopo 3 ore senza collegamento gradi, luci e presenze diventano «?».
- Timer e disegno appeso stanno in memoria fissa: funzionano senza rete e restano dopo uno spegnimento.
- L'ora viene dall'orologio della scheda. Se si accende senza rete non la conosce: **da risolvere nel firmware**
  (mostrare «--:--» finché non arriva).

## Proposte, non ancora nel simulatore

- **Audio:** blocchi binari con tipo 2, stessa testa, PCM 16 bit mono a 16 kHz (32 KB/s). Partono solo con `voce` vera,
  dopo un annuncio `{"t":"suono","id":…,"frase":…,"byte":…}`. Un tocco sul foglio li ferma. Se un blocco si perde si
  tace e la frase resta scritta.
- **Disegni:** in `ciao` la versione del pacco (`"pacco":"…"`), così la app sa che cosa può chiedere alla scheda.

## Da decidere prima del firmware

- Il token viaggia in chiaro sulla rete di casa.
- Un tocco non dice chi è stato: i comandi veri alla casa (`luce`) aspettano una decisione. Nella app vera passano
  comunque dalla lista bianca, e valgono solo le stanze che ci sono.
- La bottiglia fra due case ha bisogno di un collegamento sicuro, ancora da scegliere. Il testo e il disegno che
  arrivano sono di un'altra persona: si mostrano e basta, non vanno mai allo strumento che comanda la casa.
- `meteo.ore`: da controllare che cosa scarica già la app.
