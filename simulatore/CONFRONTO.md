# Chi disegna Alessio: la app o la scheda?

**Raccomandazione: il modo misto (C), con i disegni già dentro la scheda.** La app manda solo lo stato (meno di 1 KB) e le
foto. I disegni si preparano una volta sul PC e si caricano nella memoria fissa insieme al firmware, invece di
arrivare dalla rete come nella proposta di partenza. Così Alessio parte anche se si accende senza rete.

Numeri presi dal simulatore il 30/12/2026, a 25 fotogrammi al secondo. **Niente è provato sulla scheda.**

## I tre modi

| | A. Solo pixel | B. Tutto sulla scheda | C. Misto, disegni in memoria fissa |
|---|---|---|---|
| Dalla rete, a riposo | 123–137 KB/s sempre, compressi | 575 byte quando cambia qualcosa | come B |
| Dalla rete, in un giorno | circa 10 GB | meno di 1 MB, più le foto | come B |
| Cambio di scena | 260–740 KB in 1,4 s | 0 | 0 |
| Foto nuova | 125 KB | 125 KB | 125 KB |
| Se cade la rete | si ferma all'istante | vive | vive |
| Se si accende senza rete | schermo vuoto | vive | vive |
| Reazione al dito | aspetta la rete | immediata | immediata |
| Disegno di Alessio | uno solo, in Python | tutto da riscrivere in C++ | corpo, testa, sfondi già pronti; in C++ solo le parti mobili |
| Ritoccare un disegno | si cambia la app | nuovo firmware | nuovo pacco di disegni |

Per confronto, il cubo di oggi riceve al massimo circa 20 KB/s.

A è fuori: non rispetta il primo requisito, restare vivo senza rete. Fra B e C la rete è la stessa. C vince perché la
parte più curata (volumi, capelli, vestiti, sfondi) resta un'immagine fatta sul PC, identica a quella approvata.

## La memoria basta

- **Fissa (flash):** un giro completo usa circa 260 disegni. Compressi pesano 616 KB (ragazzino) e 648 KB (bambino);
  con le parti in comune contate una volta, circa 830 KB per tutti e due. La scheda ha 8 o 16 MB, da leggere.
- **Veloce (PSRAM):** espansi sarebbero 17–18 MB, quindi se ne tengono pronti 4 MB. A regime, in 30 secondi se ne
  rifanno da 0 a 2 per scena. Totale nel simulatore: circa 4,6 MB su 8.
- Magliette, cifre e nuvola cambiano con i gradi: nel pacco va la forma vuota, i numeri li scrive la scheda.
- Per la notte conviene abbassare la retroilluminazione invece di tenere copie scure di ogni disegno.

## Quanto schermo cambia

Lo schermo è verticale di natura e lo usiamo in orizzontale: una nostra **colonna** è una sua riga. Contano le colonne.

| Scena | Righe | **Colonne**, ragazzino | **Colonne**, bambino |
|---|---|---|---|
| Riposo | 51% | **34%** | **39%** |
| Settimana | 40% | **20%** | **28%** |
| Casa, foto | 24% | **11%** | **26%** |
| Musica | 45% | **32%** | **40%** |
| Parla | 29% | **23%** | **31%** |
| Notte | 19% | **14%** | **19%** |

Le righe sono quelle del ragazzino. Nel caso peggiore, il 40%, servono circa 6 ms teorici per fotogramma sui 40 a
disposizione. Nei cambi di scena si ridisegna quasi tutto: circa 15 ms.

Resta da misurare il costo vero: comporre. Ridisegnando tutto a ogni fotogramma si copiano circa 2 schermate di
pixel, più la rotazione. **È il rischio principale.** Se non ci sta, nell'ordine: ridisegnare solo la zona cambiata,
fermare mare e pioggia, scendere a 15 fotogrammi.

## Senza rete, provato nel simulatore

- Si accende con l'ultima età e le ultime impostazioni; una memoria rovinata non la blocca.
- Dopo 3 ore mostra «?» al posto di gradi, luci e presenze. Le previsioni perdono i giorni passati.
- Alle 23 si addormenta da sola.
- Lo stato si scrive in memoria fissa al massimo ogni 10 minuti, per non consumarla; subito se cambia l'età, l'orario
  della notte o l'interruttore della voce.

## Cosa manca a C

Nel simulatore anche i disegni pronti nascono nel browser, la prima volta che servono. Prima del firmware va scritto
il programma che li esporta nel pacco. In C++ vanno portati: braccia, gambe, occhi e bocca, pioggia e neve, testi,
molle, scene e tocco (`scheda.js`), rete (`rete.js`).

## Come rifare le misure

Nella console della pagina: `const m = await import('/misure.js'); await m.tutte()`. Le foto di prova sono tinte
unite: con foto vere il modo A sarebbe più pesante, gli altri no.
