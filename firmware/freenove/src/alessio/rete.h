// Wi-Fi, ora vera (NTP) e collegamento alla app: simulatore/PROTOCOLLO.md. Sta su un suo nucleo: Alessio non si ferma mai ad aspettare.
#pragma once
#include <Arduino.h>

#include "portale.h"

void reteAccendi();
bool reteCollegata();                                // la app risponde
bool reteScrivi(const String &json);                 // false = non collegata: il messaggio si perde
bool reteParlato(const uint8_t *pcm, size_t n);      // quello che ha sentito il microfono; false = non collegata. Non copia: i dati restano li' finche' va
enum Invio { INVIA, MANDATO, PERSO }; Invio reteInvio();
char *reteLeggi();                                   // il prossimo messaggio JSON, da liberare con free(); nullptr = niente
struct Immagine { uint32_t id = 0; bool foto = false; int8_t logo = -1; int largo = 0, alto = 0; uint16_t *dati = nullptr; };      // gia' girata come il pannello
size_t reteVuole();                                  // byte di fila che servono a un'immagine in arrivo; 0 = niente
bool reteImmagine(Immagine &i);                     // la prossima arrivata intera; da liberare con free(i.dati)
void reteHo(int quale, uint32_t id);                // le immagini gia' in memoria (0-7): la app non le rimanda
bool reteImposta(const char *json);                  // {"rete","chiave","casa","porta","via","token"}: dalla seriale, una volta sola
int reteSegnale();                                   // dBm; 0 = senza Wi-Fi
const char *reteNome();                              // solo per lo schermo: mai sulla seriale
bool reteNuova();                                    // nessuno le ha mai detto una rete
void reteDimentica();
void reteProva(bool spenta);                         // per le prove: Wi-Fi spento e ora dimenticata, anche dopo un riavvio, come dopo un blackout; le impostazioni restano
