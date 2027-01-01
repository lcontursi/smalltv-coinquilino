# Alessio sulla Freenove ESP32-S3 Display 3,5" (FNK0104N)

- `src/comune/`: schermo ST77922 (QSPI), touch, altoparlante (ES8311).
- `src/alessio/`: `tela` è una piccola canvas a curve, `scritte` il carattere Fredoka come curve, `alessio` il bambino,
  `terrazza` cielo, meteo, ora e foglio, `pagine` previsioni, casa, musica, foto, disegno, timer e domanda, `scheda` che cosa
  mostrare e che cosa fa il dito, `dati` quello che manda la app, `rete` Wi-Fi, ora vera, messaggi e immagini, `ricordo` l'ultimo stato nella memoria fissa.
  Ha in più il microfono: tieni premuto Alessio e parla. Le parole le capisce Home Assistant, o il simulatore acceso con `--orecchio`.
  Curve, colori e molle sono quelli di `simulatore/web/`: chi cambia l'uno cambia l'altro.
- `icone.py`: scrive `src/alessio/icone.h`, le icone della barra e delle impostazioni, da quelle del simulatore.
- `src/prova/`: prova di schermo, touch e altoparlante (`-e prova`).
- `dati/`: immagini e voce di prova. `prepara.py` ne fa i `.bin` (non nel repo) e va lanciato prima di compilare.

```
.venv/Scripts/python -m pip install fonttools
.venv/Scripts/python firmware/freenove/prepara.py
python -m platformio run -e alessio -t upload --upload-port COM8
```

## Collegarla

1. `python firmware/freenove/collega.py --token FILE_DEL_TOKEN`: chiede nome e password del Wi-Fi (2,4 GHz) e li scrive sulla scheda dal cavo.
   Nessun file del PC li contiene. Serve una volta sola; si rifà se cambia la rete o l'indirizzo del PC.
   Di suo la collega al simulatore; per la app vera: `--casa INDIRIZZO --porta 5050 --via app/alessio`.
   `--sposta` cambia solo la app e lascia il Wi-Fi com'è: niente password.
   `--dimentica` cancella tutto dalla scheda. La memoria della scheda non è cifrata.
2. `python simulatore/servi.py --scheda INDIRIZZO_DEL_PC --token FILE_DEL_TOKEN` (il file lo crea `collega.py`).

L'ora viene da internet (NTP), con l'ora legale italiana. Finché non arriva la scheda mostra `--:--`.

## Dalla seriale

`r` tempi, `b` cambia età, `t` risata, `a` volta il foglio, `z` tocca l'altoparlante, `+`/`-` volume, `0`…`8` apre una pagina, `q` toglie il disegno appeso, `f` fotografia dello schermo,
`S{…}` uno `stato` del protocollo, per provare le scene senza rete; `Gx,y` appoggia o sposta un dito finto, `G` lo alza (ognuno su una riga).
`n` spegne il Wi-Fi e fa dimenticare l'ora, anche dopo un riavvio, per provare un'accensione senza rete; `N` rimette tutto a posto.
Timer, disegno appeso, volume, voce spenta, luci, ragazzino o bambino e ultimo stato restano dopo un riavvio. Lo stato si scrive in un file (LittleFS, zona `spiffs`) in circa 0,1 secondi, mentre nessuno tocca e Alessio non parla; dopo un blocco la scheda riparte senza leggerlo.

Prima di scrivere su una scheda nuova: copia completa della flash (`esptool read-flash 0 0x1000000 copia.bin`).

Misure (01/01/2027), collegata, a pagina ferma: riposo 29 ms a fotogramma, previsioni 21–27, casa 32, foto 31–38, musica che suona
47 (ragazzino) e 56 (bimbo). Mentre una pagina si apre, 60–80 ms con qualche salto fino a 0,2 secondi. Restano 63 KB di memoria interna.
Le `Via` sono grandi (3,4 KB): mai `static`, si usa `c.altra()`.
