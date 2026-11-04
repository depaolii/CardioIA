/*
 * CardioIA - Fase 3, Parte 2: Transmissão para a nuvem via MQTT (Fog/Cloud Computing)
 * Aluno: Marcello De Paoli Sobrinho - RM 567562
 *
 * Evolução da Parte 1. O mesmo wearable (DHT22 + botão de batimento) agora:
 *   - conecta no Wi-Fi do Wokwi ("Wokwi-GUEST") e no broker MQTT público da HiveMQ;
 *   - publica cada leitura em JSON no tópico  cardioia/rm567562/paciente01/leitura;
 *   - publica o status (online/offline) com mensagem retida e "Last Will";
 *   - continua guardando tudo no buffer local quando a conexão cai (chave Wi-Fi desligada,
 *     Wi-Fi fora do ar ou broker inacessível) e sincroniza quando ela volta.
 * O Node-RED assina esses tópicos e monta o dashboard (gráfico, gauge e alerta).
 *
 * Buffer: SPIFFS no chip real; buffer circular na RAM no Wokwi (que não tem partição SPIFFS).
 */

#include <WiFi.h>
#include <PubSubClient.h>
#include <DHTesp.h>
#include <SPIFFS.h>
#include <time.h>

// ---------------- Rede e MQTT ----------------
const char *WIFI_SSID = "Wokwi-GUEST";          // rede aberta do simulador
const char *WIFI_SENHA = "";
const char *MQTT_BROKER = "broker.hivemq.com";  // broker público da HiveMQ (sem cadastro)
const int MQTT_PORTA = 1883;
const char *TOPICO_LEITURA = "cardioia/rm567562/paciente01/leitura";
const char *TOPICO_STATUS = "cardioia/rm567562/paciente01/status";

// ---------------- Pinos ----------------
const int PINO_DHT = 15;
const int PINO_BOTAO = 4;
const int PINO_WIFI = 13;       // chave: simula a perda de conexão (HIGH = conexão liberada)
const int PINO_LED_ALERTA = 2;
const int PINO_LED_ONLINE = 14;

// ---------------- Configuração (igual à Parte 1) ----------------
const unsigned long INTERVALO_LEITURA_MS = 2000;  // real: 5 s; simulação: 2 s
const int MAX_SPIFFS = 8640;                      // 12 h offline a 1 leitura/5 s
const int MAX_RAM = 720;                          // plano B do simulador: 1 h
const float RESERVA_ALERTAS = 0.10;               // +10% só para leituras com alerta
const float TEMP_FEBRE = 38.0;
const float TEMP_HIPOTERMIA = 35.0;
const int BPM_TAQUICARDIA = 120;
const int BPM_BRADICARDIA = 50;
const unsigned long SEM_PULSO_MS = 10000;
const uint8_t A_TAQUI = 1, A_BRADI = 2, A_FEBRE = 4, A_HIPO = 8;

const char *ARQUIVO_BUFFER = "/leituras.jsonl";   // uma leitura JSON por linha
const char *ARQUIVO_TEMP = "/resto.jsonl";

struct Leitura {
  uint32_t seq;
  uint32_t ts;       // hora real (epoch, via NTP); 0 se ainda não sincronizou
  int16_t temp10;    // temperatura x10
  uint8_t umid;
  uint8_t bpm;
  uint8_t alertas;   // bits A_*
  uint8_t offline;   // 1 = capturada sem conexão (vai chegar atrasada)
};

// ---------------- Estado ----------------
WiFiClient clienteWifi;
PubSubClient mqtt(clienteWifi);
DHTesp dht;
bool fsOk = false;
bool online = false;           // chave ligada + Wi-Fi + broker
int capacidade = MAX_RAM;
int amostrasNoBuffer = 0;
unsigned long amostrasDescartadas = 0;
uint32_t sequencia = 0;
unsigned long ultimoCiclo = 0;
unsigned long ultimaTentativaMqtt = 0;
unsigned long ultimaTentativaWifi = 0;
char idCliente[32];

const int TAM_RAM = MAX_RAM + (int)(MAX_RAM * RESERVA_ALERTAS);
Leitura bufferRam[TAM_RAM];
int inicioRam = 0;

volatile unsigned long batidas[5] = {0, 0, 0, 0, 0};
volatile int totalBatidas = 0;
volatile unsigned long ultimaBatida = 0;

// Interrupção do botão: cada aperto válido (>= 250 ms do anterior) é uma batida.
void IRAM_ATTR aoBater() {
  unsigned long agora = millis();
  if (agora - ultimaBatida < 250) return;
  ultimaBatida = agora;
  for (int i = 0; i < 4; i++) batidas[i] = batidas[i + 1];
  batidas[4] = agora;
  if (totalBatidas < 5) totalBatidas++;
}

// BPM pela média dos intervalos das últimas batidas (0 = sem sinal).
int calcularBPM() {
  noInterrupts();
  unsigned long copia[5];
  for (int i = 0; i < 5; i++) copia[i] = batidas[i];
  int n = totalBatidas;
  unsigned long ultima = ultimaBatida;
  interrupts();
  if (n < 2 || millis() - ultima > SEM_PULSO_MS) return 0;
  unsigned long intervaloMedio = (copia[4] - copia[5 - n]) / (n - 1);
  return min(255, (int)(60000UL / intervaloMedio));
}

uint8_t verificarAlertas(float temp, int bpm) {
  uint8_t a = 0;
  if (bpm > BPM_TAQUICARDIA) a |= A_TAQUI;
  if (bpm > 0 && bpm < BPM_BRADICARDIA) a |= A_BRADI;
  if (temp >= TEMP_FEBRE) a |= A_FEBRE;
  if (temp < TEMP_HIPOTERMIA) a |= A_HIPO;
  return a;
}

String textoAlertas(uint8_t a) {
  if (a == 0) return "OK";
  String t = "";
  if (a & A_TAQUI) t += "TAQUICARDIA ";
  if (a & A_BRADI) t += "BRADICARDIA ";
  if (a & A_FEBRE) t += "FEBRE ";
  if (a & A_HIPO) t += "HIPOTERMIA ";
  t.trim();
  return t;
}

// JSON publicado no MQTT (e guardado no SPIFFS, uma linha por leitura)
String formatarJson(const Leitura &l) {
  char json[200];
  snprintf(json, sizeof(json),
           "{\"seq\":%lu,\"ts\":%lu,\"temp\":%.1f,\"umid\":%u,\"bpm\":%u,\"alerta\":\"%s\",\"offline\":%u}",
           (unsigned long)l.seq, (unsigned long)l.ts, l.temp10 / 10.0, l.umid, l.bpm,
           textoAlertas(l.alertas).c_str(), l.offline);
  return String(json);
}

// ---------------- Conexão ----------------
// Mantém a conexão com o broker sem travar o loop: uma tentativa a cada 5 s.
void manterConexao(bool chaveLigada) {
  if (!chaveLigada) {
    if (mqtt.connected()) {
      mqtt.publish(TOPICO_STATUS, "offline", true);
      mqtt.disconnect();  // simula a queda do link
    }
    return;
  }
  if (WiFi.status() != WL_CONNECTED) {
    // Sem Wi-Fi: tenta reconectar a cada 10 s, sem travar a coleta
    if (millis() - ultimaTentativaWifi > 10000) {
      ultimaTentativaWifi = millis();
      Serial.println("[WIFI] Sem conexão, tentando reconectar...");
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_SENHA, 6);
    }
    return;
  }
  if (mqtt.connected()) {
    mqtt.loop();
    return;
  }
  if (millis() - ultimaTentativaMqtt < 5000) return;
  ultimaTentativaMqtt = millis();
  Serial.print("[MQTT] Conectando ao broker... ");
  // Last Will: se o wearable sumir sem avisar, o broker publica "offline" por ele.
  if (mqtt.connect(idCliente, TOPICO_STATUS, 1, true, "offline")) {
    Serial.println("ok");
    mqtt.publish(TOPICO_STATUS, "online", true);
  } else {
    Serial.printf("falhou (estado %d), tento de novo em 5 s\n", mqtt.state());
  }
}

// ---------------- Buffer local ----------------
int contarLinhasArquivo() {
  File f = SPIFFS.open(ARQUIVO_BUFFER, FILE_READ);
  if (!f) return 0;
  int n = 0;
  while (f.available()) {
    if (f.read() == '\n') n++;
  }
  f.close();
  return n;
}

void gravarNoBuffer(const Leitura &l) {
  int limiteAlertas = capacidade + (int)(capacidade * RESERVA_ALERTAS);
  bool cheio = amostrasNoBuffer >= capacidade;
  if ((cheio && l.alertas == 0) || amostrasNoBuffer >= limiteAlertas) {
    amostrasDescartadas++;
    Serial.printf("[EDGE] Buffer cheio. Leitura normal descartada (%lu)\n", amostrasDescartadas);
    return;
  }
  if (fsOk) {
    File f = SPIFFS.open(ARQUIVO_BUFFER, FILE_APPEND);
    if (!f) return;
    f.println(formatarJson(l));
    f.close();
  } else {
    bufferRam[(inicioRam + amostrasNoBuffer) % TAM_RAM] = l;
  }
  amostrasNoBuffer++;
  if (!online) {
    Serial.printf("[EDGE] Offline -> buffer (%d/%d): %s\n", amostrasNoBuffer, capacidade, formatarJson(l).c_str());
  }
}

// Publica uma leitura no broker. Também imprime no Serial para acompanhar.
bool enviarParaNuvem(const String &json) {
  if (!online || !mqtt.connected()) return false;
  bool ok = mqtt.publish(TOPICO_LEITURA, json.c_str());
  if (ok) Serial.println("[MQTT] -> " + json);
  return ok;
}

// Envia o buffer em ordem (mais antiga primeiro) e apaga o que foi enviado.
void sincronizarBuffer() {
  if (amostrasNoBuffer == 0) return;
  int antes = amostrasNoBuffer;
  if (antes > 1) Serial.printf("[SYNC] Enviando %d leituras guardadas...\n", antes);

  if (fsOk) {
    File f = SPIFFS.open(ARQUIVO_BUFFER, FILE_READ);
    if (!f) return;
    File resto;
    bool falhou = false;
    int enviadas = 0;
    while (f.available()) {
      String linha = f.readStringUntil('\n');
      linha.trim();
      if (linha.length() == 0) continue;
      if (!falhou && enviarParaNuvem(linha)) {
        enviadas++;
        if (enviadas % 20 == 0) mqtt.loop();  // mantém a conexão viva em lotes grandes
      } else {
        if (!falhou) {
          falhou = true;
          resto = SPIFFS.open(ARQUIVO_TEMP, FILE_WRITE);
        }
        resto.println(linha);
      }
    }
    f.close();
    SPIFFS.remove(ARQUIVO_BUFFER);
    if (falhou) {
      resto.close();
      SPIFFS.rename(ARQUIVO_TEMP, ARQUIVO_BUFFER);
    }
    amostrasNoBuffer -= enviadas;
  } else {
    int enviadas = 0;
    while (amostrasNoBuffer > 0 && enviarParaNuvem(formatarJson(bufferRam[inicioRam]))) {
      inicioRam = (inicioRam + 1) % TAM_RAM;
      amostrasNoBuffer--;
      if (++enviadas % 20 == 0) mqtt.loop();
    }
  }
  if (antes > 1 || amostrasNoBuffer > 0) {
    Serial.printf("[SYNC] %d enviadas, %d continuam no buffer.\n", antes - amostrasNoBuffer, amostrasNoBuffer);
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== CardioIA - Wearable cardíaco + MQTT ===");

  dht.setup(PINO_DHT, DHTesp::DHT22);
  pinMode(PINO_BOTAO, INPUT_PULLUP);
  pinMode(PINO_WIFI, INPUT_PULLUP);
  pinMode(PINO_LED_ALERTA, OUTPUT);
  pinMode(PINO_LED_ONLINE, OUTPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_BOTAO), aoBater, FALLING);
  Serial.printf("[WIFI] Chave: %s\n", digitalRead(PINO_WIFI) == HIGH ? "ligada (online)" : "desligada (offline)");

  fsOk = SPIFFS.begin(true);
  if (fsOk) {
    capacidade = MAX_SPIFFS;
    amostrasNoBuffer = contarLinhasArquivo();
    Serial.printf("[EDGE] Buffer no SPIFFS (%d amostras). Pendentes: %d\n", capacidade, amostrasNoBuffer);
  } else {
    capacidade = MAX_RAM;
    Serial.printf("[EDGE] Sem SPIFFS (simulador). Buffer circular na RAM: %d amostras\n", capacidade);
  }

  // ID único do cliente MQTT (evita derrubar outro dispositivo que use o mesmo nome)
  snprintf(idCliente, sizeof(idCliente), "cardioia-%08X", (uint32_t)ESP.getEfuseMac());

  Serial.print("[WIFI] Conectando em Wokwi-GUEST");
  WiFi.begin(WIFI_SSID, WIFI_SENHA, 6);  // canal 6 conecta mais rápido no Wokwi
  unsigned long inicio = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - inicio < 15000) {
    delay(250);
    Serial.print(".");
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? " ok" : " sem Wi-Fi (seguindo offline)");

  // Hora real via NTP para carimbar cada leitura (espera até 5 s; se não vier, segue sem hora)
  configTime(0, 0, "pool.ntp.org");
  struct tm agora;
  Serial.println(getLocalTime(&agora, 5000) ? "[NTP] Hora sincronizada" : "[NTP] Sem hora (ts = 0)");

  mqtt.setServer(MQTT_BROKER, MQTT_PORTA);
  mqtt.setBufferSize(512);
  Serial.println("Chave Wi-Fi à direita = online. Aperte o botão no ritmo dos batimentos.\n");
}

void loop() {
  bool chaveLigada = digitalRead(PINO_WIFI) == HIGH;
  manterConexao(chaveLigada);

  bool agoraOnline = chaveLigada && mqtt.connected();
  if (agoraOnline != online) {
    online = agoraOnline;
    Serial.println(online ? "\n>>> ONLINE (broker conectado)\n" : "\n>>> OFFLINE: guardando no buffer local\n");
  }
  digitalWrite(PINO_LED_ONLINE, online ? HIGH : LOW);

  delay(10);  // deixa o simulador mais rápido; batimentos são contados pela interrupção
  if (millis() - ultimoCiclo < INTERVALO_LEITURA_MS) return;
  ultimoCiclo = millis();

  TempAndHumidity th = dht.getTempAndHumidity();
  if (isnan(th.temperature) || isnan(th.humidity)) {
    Serial.println("[ERRO] Falha na leitura do DHT22, ciclo ignorado.");
    return;
  }
  int bpm = calcularBPM();

  Leitura l;
  l.seq = ++sequencia;
  time_t t = time(nullptr);
  l.ts = t > 1700000000 ? (uint32_t)t : 0;
  l.temp10 = (int16_t)lroundf(th.temperature * 10);
  l.umid = (uint8_t)lroundf(th.humidity);
  l.bpm = (uint8_t)bpm;
  l.alertas = verificarAlertas(th.temperature, bpm);
  l.offline = online ? 0 : 1;
  digitalWrite(PINO_LED_ALERTA, l.alertas ? HIGH : LOW);  // alerta local, mesmo sem internet
  if (l.alertas) Serial.println("[ALERTA] " + textoAlertas(l.alertas));

  gravarNoBuffer(l);
  if (online) sincronizarBuffer();
}
