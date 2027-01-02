// Scegliere il Wi-Fi dal telefono: Alessio apre una rete sua, protetta, e mostra il codice QR per entrarci. Gira nel compito della rete.
#pragma once
#include <Arduino.h>

enum class Portale { SPENTO, CERCO, APERTO, PROVO, FALLITO, TELEFONO };      // TELEFONO: e' entrato, il codice adesso porta alla pagina, se non si e' aperta da sola. FALLITO: aperto di nuovo, perche' la rete scelta non ha risposto
Portale portale();
void portaleApri(); void portaleChiudi();            // dal dito; chiudendo si torna alla rete di prima
bool portaleVoluto();
bool portaleGira(bool scade, String &rete, String &chiave, String *citta = nullptr, const String &posto = String());      // blocca finche' non c'e' una rete che funziona (true) o si chiude (false). citta: si chiede anche quella; rete vuota = si cambia solo lei
const char *portaleNome(); const char *portaleChiave();
int portaleQr(); bool portaleQr(int x, int y);       // quanti quadretti di lato, e quali sono neri
