# Riccardo, la voce di riserva senza internet

La voce di Alessio è quella di `servizi/cosette`. Riccardo pesa molto meno e serve dove quella è troppo lenta.

Un piccolo servizio **Wyoming** (lo stesso protocollo di Piper e Whisper): prende la voce italiana `riccardo` di Piper,
che è di un adulto, e la rende da ragazzino. Nessun account e nessuna chiave. Può fare anche da riserva a una voce su internet.
Le frasi restano in casa e non c'è un limite al giorno.

## Avviarlo

Serve Python 3.11 o più recente, sulla macchina di Home Assistant o su un'altra sempre accesa.

```
python -m venv venv
venv/bin/pip install piper-tts pyworld "setuptools<81"
venv/bin/python riccardo.py it_IT-riccardo-x_low.onnx
```

Il modello (28 MB) e il suo `.onnx.json` stanno su Hugging Face, `rhasspy/piper-voices`, cartella
`it/it_IT/riccardo/x_low`. Non sono nel repo. Dove `pyworld` non è già compilato (per esempio ARM) serve un compilatore C++.

Ascolta su `127.0.0.1:10210`. Il protocollo non ha password: usa `--indirizzo 0.0.0.0` solo se Home Assistant sta su
un'altra macchina o in un container con una rete sua, e mai su una porta aperta verso internet.

## In Home Assistant

Impostazioni → Dispositivi e servizi → Aggiungi integrazione → **Wyoming Protocol** → indirizzo e porta. Compare
un'entità `tts.…`: il nome esatto si legge lì.

## Nella app

Da sola (`voices` in `examples/coinquilino_personale.yaml`):

```yaml
voice_language: Riccardo
voices:
  Riccardo: {tts: tts.riccardo_ragazzino, language: it-IT}
```

Facoltativo: una voce su internet davanti, con Riccardo pronto quando non risponde. Per esempio Gemini, che chiede
l'integrazione Google Gemini di Home Assistant e una chiave:

```yaml
voice_language: Puck
voices:
  Puck: {tts: tts.google_ai_tts, language: it-IT, options: {voice: puck, style: "un ragazzino di dieci anni, tono normale"}}
  Riccardo: {tts: tts.riccardo_ragazzino, language: it-IT}
voice_fallback: [Riccardo]
```
