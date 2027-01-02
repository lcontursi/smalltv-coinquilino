// Alessio senza niente in casa, solo internet: la scheda si fa da app da sola. Prende il meteo, prepara lo stesso `stato` della app vera e
// parla con frasi gia' registrate (servizi/cosette/pacco.py). C'e' solo se si compila con -DSOLA. Gira nel compito della rete.
#pragma once
#include <Arduino.h>

bool solaCe();
void solaCitta(const String &nome);                  // dal telefono; si cerca appena c'e' internet
String solaPosto();                                  // la citta' trovata; vuoto = nessuna
void solaRiceve(const char *json);                   // quello che la scheda direbbe alla app
char *solaPasso(bool daCapo);                        // il prossimo `stato`, da liberare con free(); nullptr = niente di nuovo. Puo' aspettare la rete
struct LogoSola { const uint8_t *dati; int largo, alto; uint32_t id; };
bool solaLogo(int i, LogoSola &l);                   // i loghi delle radio, dentro il pacco
