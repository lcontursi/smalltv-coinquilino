#pragma once
#include <Arduino.h>
bool suonoAccendi();                                // dopo Wire.begin: il codec sta sullo stesso filo del touch
void suonoVolume(int v);                            // 0-100
void suonoSuona(const int16_t *pcm, size_t n);      // 16 kHz mono; non aspetta la fine
bool suonoOccupato();
// Un suono continuo (la radio) sotto a tutto il resto: voce, suoni e microfono lo interrompono e poi riprende. dammi() rende n campioni mono, o 0.
void suonoFlusso(size_t (*dammi)(int16_t *, size_t), int hz);      // nullptr = finito
uint32_t suonoASecco();                             // quante volte il flusso non aveva niente da dare

// La voce di una frase, che arriva a blocchi mentre gia' suona. Numero = id della frase.
bool voceAccendi();
bool voceInizia(uint32_t id, size_t byte);          // dalla rete: ne sta arrivando una
uint8_t *voceDove(uint32_t id, size_t pos, size_t n);      // dove mettere il prossimo blocco, o nullptr se non serve
void voceArrivata(size_t n);
uint32_t voceDi();                                  // di quale frase e' la voce in memoria
bool vocePronta();                                  // ce n'e' abbastanza per partire
void voceParti(); void voceFerma();
// Il microfono: acceso solo fra ascoltaInizia e ascoltaSpegni. La registrazione sta nella memoria della voce e non va mai in quella fissa.
enum Ascolto { SPENTO, SENTE, FINITO, NULLA, INTERROTTO };      // NULLA: nessuno ha parlato
bool ascoltaInizia(bool tenuto = false);            // tenuto: non finisce da solo nel silenzio, aspetta ascoltaFine (al massimo 15 secondi)
void ascoltaFine();                                 // ha lasciato il tasto: basta cosi', quello che c'e' e' buono
void ascoltaFerma(); void ascoltaSpegni();
void ascoltaLibera();                               // la registrazione non serve piu': si cancella, e la memoria torna alla voce
Ascolto ascoltaStato(); float ascoltaForza();       // quanto e' forte adesso, 0-1
const uint8_t *ascoltaDati(); size_t ascoltaByte();
bool voceVa(); float voceA(); float voceForza();    // sta suonando; a che punto e' e quanto e' forte adesso, 0-1
