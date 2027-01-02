# La voce di Alessio, in casa

Un servizio **Wyoming** (come Piper e Whisper) per Home Assistant. Usa [Pocket TTS](https://github.com/kyutai-labs/pocket-tts)
di Kyutai con la voce pronta Cosette, ritoccata da ragazzino. Nessun account, nessuna chiave, niente scheda grafica: le
frasi restano in casa.

- `cosette.py`: il servizio; tiene acceso `pocket-tts`, solo su questo computer, e lo riaccende se cade.
- `parole.py`: scrive a parole numeri e unità. Pocket TTS le cifre le storpia.
- `giovane.py`: nota e timbro. Toglie anche «Allora.», che il servizio mette davanti perché la voce inciampa sulle prime
  parole. Se non trova il punto giusto rifà la frase senza.

## Cosa serve

Python 3.11 o più recente con `numpy`, le cartelle `servizi/cosette` e `servizi/riccardo` una accanto all'altra, e:

1. il programma `pocket-tts` 4.0.1 per il proprio sistema (Windows, Linux x86_64 o aarch64), dalle release del progetto;
2. una cartella `modello` presa da Hugging Face, `kyutai/pocket-tts-without-voice-cloning`, `languages/italian_24l`:
   `model.safetensors` (672 MB), `tokenizer.json`, `embeddings/cosette.safetensors` (25 MB).

```
python -m venv venv
venv/bin/pip install numpy
venv/bin/python cosette.py ./pocket-tts ./modello
```

Ascolta su `127.0.0.1:10211`. Il protocollo non ha password: `--indirizzo 0.0.0.0` solo se Home Assistant sta su un'altra
macchina o in un container con una rete sua, e mai su una porta aperta verso internet.

Misure (02/01/2027) su un Intel i3-1220P: 20 frasi, 55 secondi di voce pronti in 29, con 0,6 GB di memoria. Con `--pieno`
50 secondi e 1,6 GB. Su altri computer va misurato: se l'attesa supera la durata della frase, meglio `servizi/riccardo`.

Il modello è CC BY 4.0: chi lo passa ad altri deve citare Kyutai. Kyutai presenta questa versione italiana come anteprima.

## In Home Assistant e nella app

Impostazioni → Dispositivi e servizi → Aggiungi integrazione → **Wyoming Protocol** → indirizzo e porta. Il nome esatto
dell'entità `tts.…` si legge lì. Poi (`voices` in `examples/coinquilino_personale.yaml`):

```yaml
voice_language: Alessio
voices:
  Alessio: {tts: tts.alessio, language: it-IT}
```

## Una scheda senza Home Assistant

Dove non c'è un computer la voce non si può creare al momento: `pacco.py` registra prima le frasi e le chiude in un file che va dentro la
scheda. Vedi `firmware/freenove/LEGGIMI.md`, «Senza Home Assistant».
