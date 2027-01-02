# Protocollo fra la app e la scheda, versione 1

La scheda apre un WebSocket verso la app: `/app/alessio` sulla porta 5050 di AppDaemon, `/scheda` nel simulatore. Testo = JSON con il campo `t`. Binario = pezzi d'immagine.
Il codice che lo parla: `apps/coinquilino/protocollo.py` (lo stesso per app e simulatore), `apps/coinquilino/scheda.py` (app vera) e `web/rete.js` (scheda). Sulla scheda vera: `firmware/freenove/src/alessio/rete.cpp` e
`dati.cpp`: usa tutto. Il microfono c'è solo sulla scheda vera: nella pagina si scrive.

## Apertura

1. Scheda: `{"t":"ciao","v":1,"token":"…","pezzi":[id, …]}`, dove `pezzi` sono le immagini che ha già.
   Chi ha un altoparlante aggiunge `"suono":true`.
2. App: `{"t":"benvenuto","v":1}`, poi lo `stato` completo, poi solo le immagini che mancano.
   Token o versione sbagliati: `{"t":"errore","perche":"token"}` (o `"versione"`) e chiusura.

## Dalla app

| `t` | Campi | Note |
|---|---|---|
| `stato` | tutto quello che c'è da mostrare | sempre completo, mai a differenze: basta l'ultimo |
| `pezzo` | `id`, `uso` (`foto`, `copertina`, `logo0`–`logo3`), `largo`, `alto`, `formato`, `byte` | annuncia i blocchi che seguono |
| `aereo` | `da`, `a` | passa e basta: se la rete manca, o si guarda un'altra pagina, si perde. Massimo 24 lettere per nome; se ne manca uno non passa |
| `suono` | `frase`, `byte` | annuncia la voce di quella frase, a blocchi di tipo 2 |
| `vivo` | | ogni 5 secondi |
| `errore` | `perche` | |

Campi di `stato`: `ora` (null = orologio della scheda; un numero solo nel simulatore), `eta` (`ragazzo`, `bimbo`; se nelle
impostazioni della scheda se ne è scelta una, vale quella),
`umore`, `festa`, `voce`, `notte` (`[inizio, fine]` in minuti, o null), `meteo` (`dal`, `cielo`, `gradi`, `settimana`, `ore`),
`persone`, `stanze` (`[nome, gradi, luce, avviso]`), `piani`, `musica` (anche `volume`, 0–100, `dove`, `altre`), `radio` (elenco di `nome`, `url`, `logo`, o vuoto), `guasti`, `fuori`, `avviso`, `foto`, `domanda` (`id`, `testo`),
`frase` (`id`, `testo`, `tema` o null), `bottiglia` (`id`, `da`, `testo`, `tratti`, o null), `pensa`.

`stanze`: `gradi` null = nessun termometro, `luce` null = nessuna luce da comandare,
`"muta"` = le luci ci sono ma non rispondono (la scheda non manda comandi), `avviso` = la cosa fuori posto in due
o tre parole (può mancare). `piani` = `[["Piano terra", 8], …]`: quante stanze di fila stanno in ogni piano, dal basso.
Se manca o è null, la scheda mostra una pagina sola con le prime sei stanze. **Gli oggetti non arrivano mai alla scheda**,
solo le stanze: con 400 o 800 oggetti lo stato resta di circa 1600 byte.

`sola` vero = nessuna casa dietro, solo internet: la scheda nasconde casa, musica, foto e microfono. Lo `stato` lo prepara la scheda stessa
(`firmware/freenove/src/alessio/sola.cpp`), senza WebSocket.

`guasti` = i sistemi interi che non rispondono, per nome (`["Vantage"]`): si dicono una volta nel riassunto, non stanza per
stanza. `musica.dove` = in quali stanze suona la musica mostrata, `musica.altre` = quante altre musiche diverse suonano in
casa. Possono mancare: con un altoparlante solo la pagina resta com'era.

`radio` = le radio della scheda, al massimo quattro. `url` è `http://`, al massimo 190 caratteri, MP3 o AAC; senza, la scheda non mostra
la radio. Vedi «La radio».

`fuori` = le cose fuori posto che non stanno in una stanza, già scritte (`["Cancello da chiudere"]`): righe del riassunto.

`avviso` = `{"id", "titolo", "dove", "visto"}` o null: gas, fumo, acqua, allarme. Con `visto` falso è un cartello davanti a
tutto, anche alla sveglia e di notte (a piena luce), e il microfono si spegne. «Ho visto» manda `vista` con quell'`id`; se la
rete manca aspetta e parte al ritorno. Con `visto` vero resta un «!» a riposo e di notte finché dura: toccandolo si rilegge.
Finito senza che nessuno l'abbia visto, resta con «finito alle 18:44» in `dove`. La voce ha l'`id` dell'avviso e segue le regole
di sempre: solo con l'interruttore acceso, mai di notte. Non si salva in memoria fissa.

`meteo.dal` è la data del primo giorno di `settimana`, `AAAA-MM-GG`: senza rete la scheda toglie i giorni passati.
Ogni giorno di `settimana` = `[massima, minima, cielo, pioggia, vento, alba, tramonto]`: probabilità in %, raffiche in km/h,
alba e tramonto in minuti dalla mezzanotte. Gli ultimi quattro possono mancare o essere null: quello che non c'è non si scrive.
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
| `tocco` | `cosa` (`alessio`, `musica`), `gesto` (`tocco`, `lungo`, `pausa`, `avanti`, `altra` = mostra l'altra musica) | la reazione è già partita sulla scheda |
| `risposta` | `id`, `si` | Sì / No a una domanda |
| `vista` | `id` | frase letta o chiusa, bottiglia letta, avviso visto |
| `foglio` | `id`, `gesto` (`ricorda`, `basta`) | puntina o strappo. Dopo `basta` la app **chiede conferma** |
| `luce` | `stanza`, `accesa` | dito su una finestra. La finestra cambia solo quando lo dice lo `stato` |
| `musica_va` | `secondi` | disco girato, quando si lascia |
| `volume` | `valore`, 0–100 | copertina trascinata, quando si lascia |
| `voce` | `accesa` | dito su «Voce» nelle Impostazioni |
| `disegno` | `dove` (`terrazza`, `amico`), `tratti` | disegno finito |
| `testo` | `testo`, massimo 300 caratteri | quello che ha detto la persona, già scritto (solo nella pagina) |
| `parlato` | `byte`, pari, massimo 480.000 | annuncia quello che ha sentito il microfono, a blocchi di tipo 3 |
| `vivo` | | ogni 10 secondi |

## Regole che evitano i blocchi

- Quando una scheda si collega, la app prende lo `stato` e la mette fra quelle da avvisare in un colpo solo: se la casa
  cambia proprio in mezzo, la novità si perderebbe.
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
- Dopo 3 ore senza collegamento gradi, luci e presenze diventano «?» e il costume della festa sparisce.
- Timer e disegno appeso stanno in memoria fissa: funzionano senza rete e restano dopo uno spegnimento.
- L'ora viene dall'orologio della scheda. Se si accende senza rete non la conosce: mostra «--:--»
  finché non arriva da internet. Intanto non può sapere quanto è vecchio lo stato salvato: tiene età, stanze e
  impostazioni, ma meteo, gradi, luci e presenze sono «non lo so».
- Foto e copertine non si salvano: la pagina dice «Senza rete niente foto».

## Proposte, non ancora nel simulatore

- **Disegni:** in `ciao` la versione del pacco (`"pacco":"…"`), così la app sa che cosa può chiedere alla scheda.

## La voce

- Blocchi binari di tipo 2, stessa testa delle immagini, `id` = quello della frase. PCM 16 bit mono a 16 kHz, 32 KB/s,
  al massimo 900 KB (28 secondi): una frase più lunga resta scritta.
- La app prepara la voce **prima** di mandare la frase, così foglio e voce partono insieme. Parte solo con `voce` vera e
  una volta sola: chi si collega dopo trova la frase scritta. Se nel frattempo si spegne o si legge, smette a metà.
- Le parole compaiono insieme al suono. Un tocco sul foglio ferma quella frase; la voce resta accesa.
- **Spegnere** vale subito sulla scheda, anche senza rete e dopo un riavvio, e si ripete finché lo `stato` non lo conferma.
  **Accendere** vale solo quando lo dice lo `stato`; senza conferma entro 4 secondi resta spenta.
- **Il muto è un'altra cosa:** l'altoparlante in basso zittisce tutta la scheda (radio, timer, voce), vive sulla scheda e la app non lo sa.
  Cambiare il volume o premere play sulla radio lo toglie.
- Il volume della voce sta sulla scheda e non c'entra con `volume`, che è quello della musica.

## La radio

- La scheda si collega da sola all'emittente: la app dice solo nome e indirizzo, e non riceve niente. Con l'ultimo stato in
  memoria funziona anche senza Home Assistant; serve internet.
- Play e pausa: in pausa si stacca, e al play riparte dalla diretta. Dopo un riavvio resta spenta. Un flusso fermo da 15 secondi si
  ricollega da solo, per tre volte; poi «Non risponde».
- Tace mentre Alessio parla o ascolta, e riprende dalla diretta. Spegnere la voce non la ferma. Un volume solo per tutti e due.
- `logo` = l'id dell'immagine, al massimo 250x84, già sul colore del foglio. Se manca si scrive il nome.
- Ha la sua icona nella barra. Toccando il logo o il nome si passa alla radio dopo; la scheda si ricorda l'ultima.
- La pagina della musica, quando c'è la radio, esiste solo mentre suona qualcosa in casa: si apre da sola, da Altro o di lato.
- Di notte: se suona basta un tocco per aprirla, altrimenti due (il primo fa luce).

## Il microfono

- **Acceso solo mentre si vede «Ti ascolto»**, dopo aver tenuto premuto Alessio, anche mentre
  parla. Non c'è una parola che lo sveglia. Senza
  rete non si accende: la scheda lo dice e basta.
- Finisce da solo 1,3 secondi dopo l'ultima parola, al massimo 15 secondi. Un tocco lascia perdere e non si manda niente.
  Nessuna parola in 5 secondi: «Non ho sentito niente», e non si manda niente.
- **Anche con la barra** in alto sulla custodia (o col tasto BOOT, o col pulsantone sullo schermo): tenuta premuta ascolta, e lasciandola manda, senza aspettare il silenzio (sempre 15 secondi al
  massimo). Un colpo breve è il muto; se suona solo il timer ferma quello. Con solo internet è sempre il muto.
- PCM 16 bit mono a 16 kHz. Prima `parlato`, poi blocchi binari di tipo 3 con la stessa testa delle immagini (`id` = 0),
  in fila: uno fuori posto e la app butta tutto. Se il collegamento cade a metà si butta: una domanda vecchia non riparte.
- Sulla scheda la registrazione sta nella memoria della voce e si cancella appena mandata. Mai in memoria fissa.
- La app risponde subito con `pensa`, poi con la `frase`. Senza risposta in 20 secondi la scheda lo dice.
- Nella casa vera le parole le dà Home Assistant (`stt_entity`), in italiano almeno con il modello `small`. Nel simulatore lo fa Whisper, se si accende con
  `--orecchio` (`orecchio.py`); altrimenti nessuno. L'ultima registrazione resta in memoria per riascoltarla dalla pagina, e sparisce quando si chiude.

## Deciso: il tocco comanda solo le luci

- Unica eccezione: `voce`, che riguarda Alessio e non la casa. Muove l'interruttore della voce e niente altro.
  Anche la radio non tocca la casa: suona sulla scheda.
- L'unico comando alla casa è `luce`, accesa o spenta. Niente clima, prese, serrature o altro: la app rifiuta il resto,
  anche se la scheda lo chiedesse, perché un tocco non dice chi è stato.
- Valgono solo le stanze presenti nello `stato` e le luci in lista bianca. Dopo il comando la app rilegge lo stato vero
  e solo allora lo manda alla scheda.

## Da decidere prima del firmware

- Il token viaggia in chiaro sulla rete di casa.
- La bottiglia fra due case ha bisogno di un collegamento sicuro, ancora da scegliere. Il testo e il disegno che
  arrivano sono di un'altra persona: si mostrano e basta, non vanno mai allo strumento che comanda la casa.
