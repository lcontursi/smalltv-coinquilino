// Fredoka come curve, cosi' ogni misura esce nitida: dati/fredoka.bin, fatto da prepara.py.
#pragma once
#include "tela.h"
#include <string>
#include <vector>

using Testo = std::vector<uint16_t>;                 // un numero per lettera: le accentate non si spezzano
Testo testoDa(const char *utf8);
float scrittaLarga(const Testo &t, bool grassa, float px);
float adatta(const Testo &t, bool grassa, float px, float largo, float minimo = 13);      // la misura piu' grande che ci sta
// y = riga di base; centro 0 = da sinistra, .5 = in mezzo. quante = solo le prime lettere
void scrivi(Tela &c, const Testo &t, bool grassa, float px, float x, float y, uint32_t col, float centro = 0, int quante = 9999);
// lo stesso a pezzi pronti, per il testo del foglio: una copia sola per lettera (colore fisso, misura intera)
void scriviPronta(Tela &c, const Testo &t, int px, float x, float y, uint32_t col, int quante);
// una frase per pagina se ci sta: come impagina() di simulatore/web/base.js
std::vector<std::vector<Testo>> impagina(const char *utf8, float largo, int righe, float px);
