/*
 * CardioIA - Fase 3, Parte 1: Armazenamento e processamento local (Edge Computing)
 * Aluno: Marcello De Paoli Sobrinho - RM 567562
 *
 * Wearable cardíaco simulado no Wokwi com ESP32:
 *   - DHT22 (sensor 1): temperatura corporal e umidade.
 *   - Botão (sensor 2): cada aperto é um batimento; o código calcula os BPM.
 *   - Chave deslizante: simula o Wi-Fi (variável booleana wifiConectado).
 *   - LED verde: aceso quando "online".  LED vermelho: aceso quando há alerta.
 *
 * Fluxo a cada ciclo:  ler sensores -> processar (BPM + alertas) -> gravar no buffer local
 *                      -> se online, enviar o buffer para a "nuvem" (Serial) e apagar o que foi enviado.
 *
 * Onde fica o buffer:
 *   - ESP32 real: arquivo /leituras.csv no SPIFFS (sobrevive a reinício e falta de bateria).
 *   - Simulador: o Wokwi não tem partição SPIFFS, então SPIFFS.begin() falha e o código usa
 *     um buffer circular na RAM. A lógica de resiliência é a mesma nos dois casos.
 *   - Cada leitura também é impressa no Monitor Serial (resiliência alternativa sugerida no enunciado).
 */

#include <DHTesp.h>
#include <SPIFFS.h>

// ---------------- Pinos ----------------
const int PINO_DHT = 15;        // dados do DHT22
const int PINO_BOTAO = 4;       // botão de batimento (INPUT_PULLUP: apertado = LOW)
const int PINO_WIFI = 13;       // chave deslizante (INPUT_PULLUP: HIGH = online)
const int PINO_LED_ALERTA = 2;  // LED vermelho
const int PINO_LED_ONLINE = 14; // LED verde

// ---------------- Configuração ----------------
// Modelo de negócio: 1 leitura a cada 5 s no aparelho real (720 por hora).
// Na simulação usamos 2 s para a demonstração andar mais rápido.
const unsigned long INTERVALO_LEITURA_MS = 2000;

// Capacidade no SPIFFS: 8.640 amostras = 12 h offline a 1 leitura/5 s (uma noite sem Wi-Fi).
// Cada linha tem ~35 bytes -> ~300 KB, cabe com folga no SPIFFS de 1,3 MB do ESP32.
const int MAX_SPIFFS = 8640;
// Capacidade na RAM (plano B do simulador): 720 amostras = 1 h a 1 leitura/5 s (~9 KB).
const int MAX_RAM = 720;
// Reserva extra (10%) só para leituras com alerta: com o buffer cheio, leituras normais
// são descartadas, mas eventos clínicos continuam sendo guardados.
const float RESERVA_ALERTAS = 0.10;

// Limites clínicos usados nos alertas
const float TEMP_FEBRE = 38.0;
const float TEMP_HIPOTERMIA = 35.0;
const int BPM_TAQUICARDIA = 120;
const int BPM_BRADICARDIA = 50;
const unsigned long SEM_PULSO_MS = 10000;  // 10 s sem aperto = sem sinal de pulso

// Alertas guardados como bits (ocupa 1 byte por leitura)
const uint8_t A_TAQUI = 1, A_BRADI = 2, A_FEBRE = 4, A_HIPO = 8;

const char *ARQUIVO_BUFFER = "/leituras.csv";
const char *ARQUIVO_TEMP = "/resto.csv";

// Uma leitura compacta (12 bytes) para o buffer em RAM
struct Leitura {
  uint32_t seq;      // número da leitura (confere a ordem na nuvem)
  uint32_t tempoMs;  // millis() da captura
  int16_t temp10;    // temperatura x10 (36,6 °C -> 366)
  uint8_t umid;      // umidade %
  uint8_t bpm;       // batimentos por minuto (0 = sem sinal)
  uint8_t alertas;   // bits A_*
};

// ---------------- Estado ----------------
DHTesp dht;
bool fsOk = false;            // SPIFFS montou?
bool wifiConectado = false;   // conectividade simulada (lida da chave)
int capacidade = MAX_RAM;     // definida no setup conforme o armazenamento disponível
int amostrasNoBuffer = 0;     // quantas leituras esperando envio
unsigned long amostrasDescartadas = 0;
uint32_t sequencia = 0;
unsigned long ultimoCiclo = 0;

// Buffer circular em RAM (usado quando não há SPIFFS)
const int TAM_RAM = MAX_RAM + (int)(MAX_RAM * RESERVA_ALERTAS);
Leitura bufferRam[TAM_RAM];
int inicioRam = 0;  // posição da leitura mais antiga

// Batimentos: guardados pela interrupção do botão
volatile unsigned long batidas[5] = {0, 0, 0, 0, 0};  // instantes das últimas 5 batidas
volatile int totalBatidas = 0;
volatile unsigned long ultimaBatida = 0;

// Interrupção: roda a cada aperto do botão. Ignora apertos com menos de 250 ms
// (limite de 240 BPM) para filtrar o "bounce" do contato.
void IRAM_ATTR aoBater() {
  unsigned long agora = millis();
  if (agora - ultimaBatida < 250) return;
  ultimaBatida = agora;
  for (int i = 0; i < 4; i++) batidas[i] = batidas[i + 1];
  batidas[4] = agora;
  if (totalBatidas < 5) totalBatidas++;
}

// BPM = 60.000 / média dos intervalos entre as últimas batidas.
// Retorna 0 se ainda não há batidas suficientes ou se o pulso sumiu há mais de 10 s.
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

// Processamento local: compara com os limites clínicos e devolve os bits de alerta.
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

// Linha CSV: seq,tempo_ms,temperatura,umidade,bpm,alerta
String formatarLinha(const Leitura &l) {
  return String(l.seq) + "," + String(l.tempoMs) + "," + String(l.temp10 / 10.0, 1) + "," +
         String(l.umid) + "," + String(l.bpm) + "," + textoAlertas(l.alertas);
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

// Grava a leitura no buffer local, aplicando a política de armazenamento limitado.
void gravarNoBuffer(const Leitura &l) {
  int limiteAlertas = capacidade + (int)(capacidade * RESERVA_ALERTAS);
  bool cheio = amostrasNoBuffer >= capacidade;
  if ((cheio && l.alertas == 0) || amostrasNoBuffer >= limiteAlertas) {
    amostrasDescartadas++;
    Serial.printf("[EDGE] Buffer cheio (%d). Leitura normal descartada (total descartado: %lu)\n",
                  amostrasNoBuffer, amostrasDescartadas);
    return;
  }

  if (fsOk) {
    File f = SPIFFS.open(ARQUIVO_BUFFER, FILE_APPEND);
    if (!f) return;
    f.println(formatarLinha(l));
    f.close();
  } else {
    bufferRam[(inicioRam + amostrasNoBuffer) % TAM_RAM] = l;
  }
  amostrasNoBuffer++;

  if (!wifiConectado) {
    Serial.printf("[EDGE] Offline -> guardado no buffer (%d/%d): %s\n",
                  amostrasNoBuffer, capacidade, formatarLinha(l).c_str());
  }
}

// "Envia" uma linha para a nuvem. Na Parte 1 a nuvem é simulada pelo Serial.println.
// Retorna true se o envio deu certo (na Parte 2 esta função publica no MQTT).
bool enviarParaNuvem(const String &linha) {
  if (!wifiConectado) return false;
  Serial.println("[NUVEM] " + linha);
  return true;
}

// Sincroniza o buffer: envia tudo em ordem (mais antigo primeiro) e apaga o que foi enviado.
// Se a conexão cair no meio, o restante continua guardado para a próxima tentativa.
void sincronizarBuffer() {
  if (amostrasNoBuffer == 0) return;
  int antes = amostrasNoBuffer;
  if (antes > 1) Serial.printf("[SYNC] Conexão disponível: enviando %d leituras guardadas...\n", antes);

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
      } else {
        if (!falhou) {  // guarda o que sobrou em outro arquivo
          falhou = true;
          resto = SPIFFS.open(ARQUIVO_TEMP, FILE_WRITE);
        }
        resto.println(linha);
      }
    }
    f.close();
    SPIFFS.remove(ARQUIVO_BUFFER);  // enviado: apaga o arquivo local
    if (falhou) {
      resto.close();
      SPIFFS.rename(ARQUIVO_TEMP, ARQUIVO_BUFFER);
    }
    amostrasNoBuffer -= enviadas;
  } else {
    // RAM: envia a partir da mais antiga e "apaga" avançando o início do círculo
    while (amostrasNoBuffer > 0 && enviarParaNuvem(formatarLinha(bufferRam[inicioRam]))) {
      inicioRam = (inicioRam + 1) % TAM_RAM;
      amostrasNoBuffer--;
    }
  }

  if (antes > 1 || amostrasNoBuffer > 0) {
    Serial.printf("[SYNC] %d enviadas, %d continuam no buffer.\n", antes - amostrasNoBuffer, amostrasNoBuffer);
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== CardioIA - Wearable cardíaco (Edge Computing) ===");

  dht.setup(PINO_DHT, DHTesp::DHT22);
  pinMode(PINO_BOTAO, INPUT_PULLUP);
  pinMode(PINO_WIFI, INPUT_PULLUP);
  pinMode(PINO_LED_ALERTA, OUTPUT);
  pinMode(PINO_LED_ONLINE, OUTPUT);
  attachInterrupt(digitalPinToInterrupt(PINO_BOTAO), aoBater, FALLING);

  // Tenta o SPIFFS (formata na primeira vez). No Wokwi falha e usamos a RAM.
  fsOk = SPIFFS.begin(true);
  if (fsOk) {
    capacidade = MAX_SPIFFS;
    amostrasNoBuffer = contarLinhasArquivo();  // leituras que ficaram de antes de um reinício
    Serial.printf("[EDGE] Buffer no SPIFFS (%d amostras). Pendentes: %d\n", capacidade, amostrasNoBuffer);
  } else {
    capacidade = MAX_RAM;
    Serial.printf("[EDGE] Sem SPIFFS (simulador). Buffer circular na RAM: %d amostras + %d de reserva p/ alertas\n",
                  capacidade, TAM_RAM - capacidade);
  }
  Serial.println("Formato: seq,tempo_ms,temperatura_C,umidade_%,bpm,alerta");
  Serial.println("Aperte o botão no ritmo do coração. Use a chave para ligar/desligar o Wi-Fi.\n");
}

void loop() {
  // 1) Conectividade simulada: a chave define a variável booleana.
  bool novoEstado = digitalRead(PINO_WIFI) == HIGH;
  if (novoEstado != wifiConectado) {
    wifiConectado = novoEstado;
    Serial.println(wifiConectado ? "\n>>> Wi-Fi CONECTADO\n" : "\n>>> Wi-Fi DESCONECTADO (modo offline)\n");
  }
  digitalWrite(PINO_LED_ONLINE, wifiConectado ? HIGH : LOW);

  // Pequena pausa: deixa o simulador mais rápido e economiza bateria no aparelho real.
  // Os batimentos não se perdem porque são contados pela interrupção do botão.
  delay(10);
  if (millis() - ultimoCiclo < INTERVALO_LEITURA_MS) return;
  ultimoCiclo = millis();

  // 2) Leitura dos sensores
  TempAndHumidity th = dht.getTempAndHumidity();
  if (isnan(th.temperature) || isnan(th.humidity)) {
    Serial.println("[ERRO] Falha na leitura do DHT22, ciclo ignorado.");
    return;
  }
  int bpm = calcularBPM();

  // 3) Processamento local: o alerta acende na hora, mesmo sem internet
  Leitura l;
  l.seq = ++sequencia;
  l.tempoMs = millis();
  l.temp10 = (int16_t)lroundf(th.temperature * 10);
  l.umid = (uint8_t)lroundf(th.humidity);
  l.bpm = (uint8_t)bpm;
  l.alertas = verificarAlertas(th.temperature, bpm);
  digitalWrite(PINO_LED_ALERTA, l.alertas ? HIGH : LOW);
  if (l.alertas) Serial.println("[ALERTA] " + textoAlertas(l.alertas));
  if (bpm == 0) Serial.println("[AVISO] Sem sinal de pulso: aperte o botão no ritmo dos batimentos.");

  // 4) Toda leitura passa pelo buffer local
  gravarNoBuffer(l);

  // 5) Online: envia tudo o que está guardado e libera o espaço
  if (wifiConectado) sincronizarBuffer();
}
