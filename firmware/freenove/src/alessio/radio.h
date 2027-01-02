// La radio di casa: una sola, presa direttamente dall'emittente (http, MP3 o AAC). Quando Alessio parla o ascolta tace, e poi riprende dalla diretta.
#pragma once
#include <Arduino.h>
enum class Radio { FERMA, COLLEGO, SUONA, ERRORE };      // ERRORE: tre tentativi a vuoto, si riprova col tasto
void radioAccendi();
void radioSuona(const String &url); void radioFerma();
Radio radioStato();
void radioRapporto();                                // sulla seriale, quando e' accesa
