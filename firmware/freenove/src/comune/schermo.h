// Pannello ST77922, 320x480, QSPI. Sequenza d'accensione dal driver di Freenove (libreria TFT_eSPI per FNK0104N).
#pragma once
#include <Arduino.h>

constexpr int LARGO = 480, ALTO = 320;
extern uint16_t *tela;                              // PSRAM, gia' girata come il pannello e coi byte scambiati
inline uint16_t colore(uint32_t c) { uint16_t v = (c >> 8 & 0xF800) | (c >> 5 & 0x7E0) | (c >> 3 & 0x1F); return v << 8 | v >> 8; }
inline uint16_t &punto(int x, int y) { return tela[x * ALTO + ALTO - 1 - y]; }

bool schermoAccendi();
void schermoMostra(int x, int y, int w, int h);     // manda al pannello solo quel pezzo della tela
// lo stesso da un riquadro di lavoro: prima riga r0 (x), prima colonna c0 (multiplo di 8), passo = colonne del riquadro
void schermoMostraDa(const uint16_t *da, int r0, int c0, int passo, int x, int y, int w, int h);
