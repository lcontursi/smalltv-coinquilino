# Una casa con centinaia di oggetti

Prova con una casa inventata: 20 stanze, 4 piani, 400 o 800 oggetti. **Niente Home Assistant e niente Claude**: al suo
posto risponde un programma che riconosce solo stanza e tipo di oggetto. I token sono stimati (3,5 caratteri l'uno).

## Il problema

La app di oggi legge tutti gli oggetti esposti in ordine di nome e taglia a 6000 caratteri senza dirlo.

| Oggetti | Esposti | Quanti ne vede la app di oggi | Riassunto per stanza |
|---|---|---|---|
| 400 | 183 | 66 | circa 210 token |
| 800 | 268 | 66 | circa 210 token |

## Come si riduce

1. **In vista** (90 oggetti): luci, un termometro e le finestre di ogni stanza, più quello che interessa davvero. Non si
   mandano uno per uno: diventano una riga per stanza e l'elenco delle cose fuori posto.
2. **A richiesta** (93, o 178 con 800 oggetti): si leggono solo per rispondere, per stanza o per tipo.
3. **Mai**: consumi, segnale, aggiornamenti e altra diagnostica. Non si leggono e non escono di casa.

Se una lettura è troppo lunga, la prima riga dice quanti oggetti mancano («mostrati 79 su 145»): mai tagliare in silenzio,
mai un oggetto a metà.

## Che cosa non si vede dal riassunto

- Gli oggetti **senza una stanza** (84 su 400 in questa casa finta) non ci entrano. Va sistemato in Home Assistant.
- Una stanza ha un solo avviso, il più importante: acqua, finestra, sensore muto, batteria.

## Da fare nella app vera

- Da dove prendere i livelli: etichette di Home Assistant per "in vista", "esponi agli assistenti" per "a richiesta".
- Stanze e piani dal registro di Home Assistant, non da un file scritto a mano.
- Leggere con i filtri `area` e `domain` di `GetLiveContext`: ci sono nel codice di Home Assistant (ramo dev), da
  controllare sulla versione installata.
- Provare con Claude vero se sceglie da solo la lettura giusta: qui non è dimostrato.

## Tre livelli con un impianto Vantage

Seconda casa inventata (`casa_vantage.py`): seminterrato, piano terra, primo piano e il fuori; 24 stanze, 720 oggetti.
Gli oggetti Vantage seguono il codice dell'[integrazione](https://github.com/loopj/home-assistant-vantage) letto il
01/01/2027. Che una casa vera usi proprio questa, e in che versione, è da chiedere.

| Che cosa fa l'integrazione | Regola |
|---|---|
| I contatti arrivano senza tipo: finestra, porta o movimento non si distinguono | Alessio non indovina: finché non hanno un tipo in Home Assistant restano fuori, e dice quanti sono |
| I gruppi di carichi sono luci in più | non si contano e non si comandano: si usano le luci singole |
| Termostato e sonda della stessa stanza, più i sensori nuovi | un valore solo per stanza, quello di mezzo fra quelli che rispondono |
| Relè e motori sono interruttori, non luci | fuori dai comandi |
| Tasti e scene non sono oggetti, le variabili sono nascoste | non si leggono |
| Se cade il collegamento, tutti gli oggetti diventano muti insieme | un avviso solo, «Vantage non risponde»; le luci sono «non si sa», mai «spente» |

### Musica in più stanze

- Ogni altoparlante dice il suo gruppo (`group_members`): un gruppo è una musica sola.
- Si mostra la musica che suona nella stanza della scheda; se lì non suona niente, l'ultima partita. Il dito sul titolo
  passa all'altra.
- Pausa, avanti e volume valgono per il gruppo mostrato. Il volume sposta tutte le stanze insieme e lascia la differenza.
- Una musica messa in pausa resta sulla pagina; passando a un'altra non ci si torna finché non riparte.

### Non dimostrato qui

- Se gli altoparlanti veri usano `group_members`: non tutte le marche lo fanno.
- Chi comanda quando Vantage e un componente nuovo muovono la stessa luce.
- Quanto ci mette una stanza intera di luci Vantage a rispondere.
