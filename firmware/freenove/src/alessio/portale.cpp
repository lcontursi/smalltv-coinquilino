#include "portale.h"
#include <DNSServer.h>
#include <WebServer.h>
#include <WiFi.h>
#include <qrcode.h>

static constexpr uint32_t SCADE = 600000, PROVA = 20000;
static volatile bool voluto = false; static volatile Portale fase = Portale::SPENTO; static char nome[16], chiaveAp[12]; static uint8_t qr[2][41][41]; static volatile int lati[2]; static int faccio = 0;      // due codici pronti: per entrare nella rete, e per la pagina

Portale portale() { return fase; }
void portaleApri() { voluto = true; fase = Portale::CERCO; }
void portaleChiudi() { voluto = false; }
bool portaleVoluto() { return voluto; }
const char *portaleNome() { return nome; }
const char *portaleChiave() { return chiaveAp; }
static int quale() { return fase == Portale::TELEFONO; }
int portaleQr() { return lati[quale()]; }
bool portaleQr(int x, int y) { return qr[quale()][y][x]; }

static void tieniQr(esp_qrcode_handle_t q) { const int n = esp_qrcode_get_size(q); lati[faccio] = 0; if (n > 41) return; for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) qr[faccio][y][x] = esp_qrcode_get_module(q, x, y); lati[faccio] = n; }
static String html(const String &s) { String o; for (char c : s) { if (c == '&') o += "&amp;"; else if (c == '<') o += "&lt;"; else if (c == '>') o += "&gt;"; else if (c == '"') o += "&quot;"; else if (c == '\'') o += "&#39;"; else o += c; } return o; }

static const char TESTA[] PROGMEM = R"(<!doctype html><html lang=it><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Il Wi-Fi di Alessio</title>
<style>body{font:18px system-ui,sans-serif;background:#fff6e0;color:#26324d;max-width:26em;margin:auto;padding:1.2em}h1{font-size:1.5em;margin:.2em 0 .8em}label.r{display:flex;gap:.7em;align-items:center;background:#fff;border-radius:12px;padding:.85em;margin:.4em 0}input[type=radio],input[type=checkbox]{width:1.3em;height:1.3em}input.t{box-sizing:border-box;width:100%;font:inherit;padding:.8em;border:2px solid #2c7e93;border-radius:12px;margin:.3em 0 .6em}button{width:100%;font:inherit;font-weight:700;color:#fff;background:#2e8b6a;border:0;border-radius:12px;padding:1em;margin-top:1em}.e{background:#c8372d;color:#fff;border-radius:12px;padding:.8em}</style>)";
static const char CODA[] PROGMEM = R"(<label class=r><input type=radio name=r value="">Un'altra rete</label><input class=t name=altra maxlength=32 placeholder="Nome, solo se non è in elenco" autocapitalize=none autocorrect=off>
<p>Password<input class=t id=k type=password name=k maxlength=63 autocomplete=off autocapitalize=none autocorrect=off><label><input type=checkbox onclick="document.getElementById('k').type=this.checked?'text':'password'"> Mostra</label>
<button>Collega Alessio</button></form><p>Serve una rete a 2,4 GHz.</html>)";

/* le reti che si sentono, la piu' forte per prima, senza doppioni */
static String elenco() {
  const int n = WiFi.scanNetworks(); String o; std::vector<String> gia;
  for (int i = 0; i < n && gia.size() < 15; i++) { const String s = WiFi.SSID(i); if (!s.length() || std::find(gia.begin(), gia.end(), s) != gia.end()) continue; gia.push_back(s); const String h = html(s); o += "<label class=r><input type=radio name=r value=\"" + h + "\"" + (gia.size() == 1 ? " checked>" : ">") + h + "</label>"; }
  WiFi.scanDelete(); return o;
}

bool portaleGira(bool scade, String &rete, String &chiave, String *citta, const String &posto) {
  uint8_t m[6]; WiFi.macAddress(m); snprintf(nome, sizeof nome, "Alessio-%02X%02X", m[4], m[5]); snprintf(chiaveAp, sizeof chiaveAp, "%08u", unsigned(esp_random() % 100000000u));
  esp_qrcode_config_t c = {tieniQr, 6, ESP_QRCODE_ECC_LOW}; const String dentro = String("WIFI:T:WPA;S:") + nome + ";P:" + chiaveAp + ";;"; for (faccio = 0; faccio < 2; faccio++) if (esp_qrcode_generate(&c, faccio ? "http://192.168.4.1" : dentro.c_str()) != ESP_OK) lati[faccio] = 0;
  bool fallito = false, bene = false; const String CAMPO = "<p>La tua città, per il meteo<input class=t name=citta maxlength=60 value=\"" + html(posto) + "\">";
  while (voluto && !bene) {
    WiFi.disconnect(); WiFi.mode(WIFI_STA); const String reti = elenco(); if (!voluto) break;
    WiFi.mode(WIFI_AP); if (!WiFi.softAP(nome, chiaveAp, 1, 0, 2)) { Serial.println("portale: non si apre"); break; }
    bool inviato = false; DNSServer dns; WebServer web(80); const IPAddress qui = WiFi.softAPIP(); dns.start(53, "*", qui);      // qualunque indirizzo porta qui: il telefono apre la pagina da solo
    bool vista = false; auto pagina = [&](const char *errore) { if (!vista) { vista = true; Serial.println("portale: pagina aperta"); } String p = FPSTR(TESTA); p += "<h1>Il Wi-Fi di Alessio</h1>"; if (errore) p += String("<p class=e>") + errore; if (citta && posto.length()) p += "<form method=post action=/citta>" + CAMPO + "<button>Cambia solo la città</button></form><h1>Oppure il Wi-Fi</h1>"; p += "<form method=post action=/wifi>"; if (citta && !posto.length()) p += CAMPO; p += reti; p += FPSTR(CODA); web.sendHeader("Cache-Control", "no-store"); web.send(200, "text/html; charset=utf-8", p); };
    web.on("/", HTTP_GET, [&] { pagina(fallito ? "Non mi sono collegato. Controlla la password e riprova." : nullptr); });
    web.on("/wifi", HTTP_POST, [&] {
      String r = web.arg("r"), k = web.arg("k"); if (!r.length()) { r = web.arg("altra"); r.trim(); }
      if (!r.length() || r.length() > 32) return pagina("Scegli una rete, o scrivi il suo nome."); if (k.length() > 63 || (k.length() && k.length() < 8)) return pagina("La password di un Wi-Fi ha almeno 8 caratteri.");
      if (citta && web.hasArg("citta")) { *citta = web.arg("citta"); citta->trim(); if (citta->length() > 60) *citta = String(); } rete = r; chiave = k; inviato = true; String p = FPSTR(TESTA); p += "<h1>Ci provo!</h1><p>Guarda lo schermo di Alessio: ti dice lui se si è collegato. Se non va, ti mostra di nuovo il codice.</html>"; web.send(200, "text/html; charset=utf-8", p);
    });
    if (citta) web.on("/citta", HTTP_POST, [&] { String t = web.arg("citta"); t.trim(); if (!t.length() || t.length() > 60) return pagina("Scrivi il nome della città."); *citta = t; rete = String(); inviato = bene = true; String p = FPSTR(TESTA); p += "<h1>Fatto!</h1><p>Guarda lo schermo di Alessio.</html>"; web.send(200, "text/html; charset=utf-8", p); });
    web.onNotFound([&] { web.sendHeader("Location", "http://" + qui.toString() + "/"); web.send(302, "text/plain", ""); });
    web.begin(); fase = fallito ? Portale::FALLITO : Portale::APERTO; Serial.printf("portale: aperto, ram interna libera %u KB\n", heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024);
    const uint32_t da = millis(); while (voluto && !inviato) { dns.processNextRequest(); web.handleClient(); delay(5); const bool c_ = WiFi.softAPgetStationNum(); if (c_ != (fase == Portale::TELEFONO)) { fase = c_ ? Portale::TELEFONO : fallito ? Portale::FALLITO : Portale::APERTO; Serial.println(c_ ? "portale: telefono entrato" : "portale: telefono uscito"); } if (scade && millis() - da > SCADE) voluto = false; }
    if (inviato) for (const uint32_t t = millis(); millis() - t < 1500;) { dns.processNextRequest(); web.handleClient(); delay(5); }      // il telefono finisce di leggere la risposta
    web.stop(); dns.stop(); WiFi.softAPdisconnect(true); if (!inviato || bene) break;
    fase = Portale::PROVO; WiFi.mode(WIFI_STA); WiFi.setSleep(false); WiFi.begin(rete.c_str(), chiave.length() ? chiave.c_str() : nullptr);
    for (const uint32_t t = millis(); voluto && !bene && millis() - t < PROVA; delay(50)) bene = WiFi.status() == WL_CONNECTED;
    fallito = !bene; Serial.println(bene ? "portale: rete buona" : "portale: la rete scelta non risponde");
  }
  voluto = false; fase = Portale::SPENTO; return bene;
}
