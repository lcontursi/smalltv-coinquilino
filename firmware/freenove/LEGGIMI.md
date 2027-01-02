# Alessio sulla Freenove ESP32-S3 Display 3,5" (FNK0104N)

- `src/comune/`: schermo ST77922 (QSPI), touch, altoparlante (ES8311).
- `src/alessio/`: `tela` è una piccola canvas a curve, `scritte` il carattere Fredoka come curve, `alessio` il bambino,
  `terrazza` cielo, meteo, ora e foglio, `pagine` previsioni, casa, musica, foto, disegno, timer e domanda, `scheda` che cosa
  mostrare e che cosa fa il dito, `dati` quello che manda la app, `rete` Wi-Fi, ora vera, messaggi e immagini, `ricordo` l'ultimo stato nella memoria fissa,
  `portale` il Wi-Fi scelto dal telefono, `radio` la radio presa dall'emittente (http, MP3 o AAC).
  Ha in più il microfono: tieni premuto Alessio e parla. Le parole le capisce Home Assistant, o il simulatore acceso con `--orecchio`.
  Curve, colori e molle sono quelli di `simulatore/web/`: chi cambia l'uno cambia l'altro.
- **La barra in alto** sulla custodia (due interruttori in parallelo fra IO45, filo verde, e GND, filo nero: gli stessi fili di Rouse), e il tasto BOOT: un colpo breve zittisce tutta la scheda e il successivo rimette l'audio; se suona solo il timer
  ferma quello. Tenuto premuto si parla ad Alessio, e quando si lascia lui risponde. L'altro tasto è RESET: riavvia, non si può cambiare.
- I decodificatori della radio sono di [codec-helix](https://github.com/pschatzmann/codec-helix) 0.9.5, che PlatformIO scarica
  da solo. È GPL-3.0: chi dà ad altri il firmware compilato deve dare anche i sorgenti.
- **Il pulsantone**: la stessa cosa sullo schermo, a riposo, a destra sopra l'ora. È spento di fabbrica e si accende dalle Impostazioni.
- `icone.py`: scrive `src/alessio/icone.h`, le icone della barra e delle impostazioni, da quelle del simulatore.
- `src/prova/`: prova di schermo, touch e altoparlante (`-e prova`).
- `dati/`: immagini e voce di prova. `prepara.py` ne fa i `.bin` (non nel repo) e va lanciato prima di compilare.

```
.venv/Scripts/python -m pip install fonttools
.venv/Scripts/python firmware/freenove/prepara.py
python -m platformio run -e alessio -t upload --upload-port COM8
```

## Il Wi-Fi dal telefono

`…` → **Wi-Fi** dice a che rete è collegata e con che segnale. «Cambia rete» (o la prima accensione, se non ne conosce nessuna)
spegne la radio, apre una rete protetta `Alessio-XXXX` con una password nuova ogni volta e ne mostra il codice QR: il telefono
entra, la pagina si apre da sola e lì si scelgono rete e password. Se non si apre, lo schermo mostra un secondo codice che ci porta
(`http://192.168.4.1`). La rete nuova si salva **solo se funziona**; se no resta
quella di prima e il codice ricompare. Uscendo dalla pagina, o dopo dieci minuti, la rete di Alessio si spegne. Solo 2,4 GHz.
Rete e password non passano mai dalla seriale. Indirizzo e token della app si danno ancora dal cavo, qui sotto.

## Senza Home Assistant: solo internet

`-e sola` è lo stesso firmware, ma la app la fa la scheda (`src/alessio/sola.cpp`): prende il meteo da Open-Meteo (dati CC BY 4.0) ogni mezz'ora,
prepara lo stesso `stato` del protocollo e parla con **frasi già registrate**. Restano ora, meteo, radio, timer, disegno e impostazioni;
casa, musica, foto e microfono non si vedono. Se alla scheda si dà anche l'indirizzo di una app, usa quella.

- **Città:** si scrive nella pagina che si apre col codice del Wi-Fi, o dal cavo con `CRoma`. Il meteo viaggia in http: chi sta sulla stessa
  rete può vedere la città.
- **Quando parla:** se lo tocchi (gradi adesso, cielo, massima; il primo tocco del giorno saluta), alle 8 il tempo di oggi, alle 20 solo se domani
  serve saperlo: pioggia, temporale, neve, gelo, vento forte o un salto di temperatura. Voce muta dalle 23 alle 7; si spegne dalle Impostazioni.
- **Le frasi:** le registra `servizi/cosette/pacco.py`, che dice anche come usarlo, col nome di chi ha la scheda. Il pacco va copiato in
  `dati/pacco.bin`: contiene un nome vero, quindi non sta nel repo. Occupa circa 8 KB al secondo di voce. Si carica con
  `python -m platformio run -e sola -t upload --upload-port PORTA`.

## Collegarla

1. `python firmware/freenove/collega.py --token FILE_DEL_TOKEN`: chiede nome e password del Wi-Fi (2,4 GHz) e li scrive sulla scheda dal cavo.
   Nessun file del PC li contiene. Serve una volta sola; si rifà se cambia la rete o l'indirizzo del PC.
   Di suo la collega al simulatore; per la app vera: `--casa INDIRIZZO --porta 5050 --via app/alessio`.
   `--sposta` cambia solo la app e lascia il Wi-Fi com'è: niente password.
   `--dimentica` cancella tutto dalla scheda. La memoria della scheda non è cifrata.
2. `python simulatore/servi.py --scheda INDIRIZZO_DEL_PC --token FILE_DEL_TOKEN` (il file lo crea `collega.py`).

L'ora viene da internet (NTP), con l'ora legale italiana. Finché non arriva la scheda mostra `--:--`.

## Dalla seriale

`r` tempi, `b` cambia età, `t` risata, `a` volta il foglio, `z` tocca l'altoparlante (muto), `v` la voce di Alessio, `w` la pagina del Wi-Fi, `+`/`-` volume, `0`…`9` apre una pagina, `Yhttp://…` accende una radio e `Y` la spegne, `q` toglie il disegno appeso, `f` fotografia dello schermo, `k` preme il tasto BOOT e `l` lo lascia, `i` per due minuti dice se la barra o BOOT arrivano alla scheda,
`S{…}` uno `stato` del protocollo, per provare le scene senza rete; `Gx,y` appoggia o sposta un dito finto, `G` lo alza (ognuno su una riga).
`n` spegne il Wi-Fi e fa dimenticare l'ora, anche dopo un riavvio, per provare un'accensione senza rete; `N` rimette tutto a posto.
Timer, disegno appeso, volume, muto, voce spenta, luci, ragazzino o bambino e ultimo stato restano dopo un riavvio. Lo stato si scrive in un file (LittleFS, zona `spiffs`) in circa 0,1 secondi, mentre nessuno tocca e Alessio non parla; dopo un blocco la scheda riparte senza leggerlo.

Per darla a qualcuno: `pacchetto.py` mette in una cartella il programma compilato, i sorgenti (anche quelli GPL) e le impronte, e si
ferma se trova nomi o indirizzi che non devono uscire.

Prima di scrivere su una scheda nuova: copia completa della flash (`esptool read-flash 0 0x1000000 copia.bin`).

Misure (01/01/2027), collegata, a pagina ferma: riposo 29 ms a fotogramma, previsioni 21–27, casa 32, foto 31–38, musica che suona
47 (ragazzino) e 56 (bimbo). Mentre una pagina si apre, 60–80 ms con qualche salto fino a 0,2 secondi. Restano 63 KB di memoria interna.
Le `Via` sono grandi (3,4 KB): mai `static`, si usa `c.altra()`.
