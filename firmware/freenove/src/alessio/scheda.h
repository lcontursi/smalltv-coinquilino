// Che cosa mostrare e che cosa fa il dito: la logica di simulatore/web/scheda.js e gesti.js. Se cambia la', va cambiata anche qui.
// Tutto parte sulla scheda, senza aspettare la rete.
#pragma once
#include "terrazza.h"

extern Tela c; extern Alessio al; extern Stato S; extern Casa casa; extern Terrazza terra;
void schedaAccendi();                                // volume, timer e disegno appeso: dalla memoria fissa
void schedaRicorda();                                // l'ultimo stato salvato, dopo aver preparato i disegni
void schedaStato(const char *json);                  // dalla app
void schedaDito(bool giu, int x, int y);
void schedaTasto(bool giu);                         // il tasto BOOT, sul bordo: breve = muto, tenuto = parlagli
void schedaPasso(float dt);
void schedaComando(char q);                          // le lettere dalla seriale
void eta(bool bimbo);
bool schedaFerma();                                  // non succede niente: si possono preparare le altre pagine
