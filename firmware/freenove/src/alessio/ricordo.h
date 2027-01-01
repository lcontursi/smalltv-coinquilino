// L'ultimo stato della app nella memoria fissa (un file solo), per ripartire quando la app o la rete non ci sono.
#pragma once
#include <Arduino.h>

bool ricordoAccendi();
char *ricordoLeggi();                                // da liberare con free(); nullptr = niente
bool ricordoScrivi(const char *testo);
