# Parte 2: Transmissão para a nuvem e visualização (Fog/Cloud Computing)

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

**Projeto no Wokwi:** https://wokwi.com/projects/479785489909378049

| Arquivo | O que é |
|---|---|
| [sketch.ino](sketch.ino) | Código do ESP32 com Wi-Fi + MQTT (evolução da Parte 1) |
| [diagram.json](diagram.json) / [libraries.txt](libraries.txt) | Circuito e bibliotecas do Wokwi (DHTesp e PubSubClient) |
| [node-red/flows.json](node-red/flows.json) | Export do fluxo e do dashboard do Node-RED |
| [testar_mqtt.py](testar_mqtt.py) | Ferramenta de teste: publica leituras falsas ou escuta o tópico |
| [prints/](prints/) | Prints do dashboard e do Wokwi |

## 1. Arquitetura

```
 ESP32 (Wokwi)  ──Wi-Fi──>  Broker MQTT  ──>  Node-RED  ──>  Dashboard /ui
  Edge                       Cloud              Fog            Visualização
  - lê DHT22 e botão         broker.hivemq.com  - valida JSON   - gráfico BPM
  - calcula BPM e alertas    porta 1883         - aplica limites- gauge temperatura
  - guarda offline (buffer)                     - histórico     - LED de alerta
```

Cada camada tem uma função clara:

- **Edge (ESP32):** captura, calcula BPM, acende o LED de alerta local e guarda as leituras quando não há
  conexão. Mesmo sem internet o paciente tem o alerta no próprio aparelho.
- **Cloud (broker MQTT):** só entrega mensagens. Desacopla quem publica de quem consome: o ESP32 não sabe quantos
  painéis estão olhando os dados.
- **Fog (Node-RED):** fica perto do usuário (aqui, no próprio PC). Valida os dados, aplica de novo os limites
  clínicos e decide o que mostrar. Se o grupo mudar um limite, muda só aqui, sem regravar o firmware.

## 2. Fluxo de comunicação MQTT

**Broker:** `broker.hivemq.com`, porta 1883, o broker público da HiveMQ. Escolhi o público porque não exige
cadastro e funciona direto no Wokwi. Para produção, a seção 5 explica a troca pelo HiveMQ Cloud com TLS.

**Tópicos** (hierarquia `projeto/aluno/paciente/tipo`, para não misturar com outros usuários do broker público):

| Tópico | Quem publica | Conteúdo | QoS / retain |
|---|---|---|---|
| `cardioia/rm567562/paciente01/leitura` | ESP32 | JSON de cada leitura | QoS 0 / não |
| `cardioia/rm567562/paciente01/status` | ESP32 e broker | `online` ou `offline` | QoS 0 (Last Will com QoS 1) / **sim** |

O PubSubClient só publica com QoS 0. A perda de mensagens é compensada pelo `seq` e pelo buffer local.

**Formato da leitura:**

```json
{"seq":42,"ts":1793820000,"temp":36.6,"umid":55,"bpm":78,"alerta":"OK","offline":0}
```

| Campo | Significado |
|---|---|
| `seq` | Número da leitura. Permite à nuvem ver se faltou alguma |
| `ts` | Hora real da captura (epoch, via NTP). Leituras do buffer chegam atrasadas, mas com a hora certa |
| `temp`, `umid`, `bpm` | Sinais vitais |
| `alerta` | Alertas calculados no ESP32 (`OK`, `TAQUICARDIA`, `FEBRE`...) |
| `offline` | `1` se foi capturada sem conexão e veio do buffer |

**Sequência de conexão no ESP32:**

1. Conecta no Wi-Fi `Wokwi-GUEST`. Se falhar, segue coletando offline e tenta de novo a cada 10 s.
2. Sincroniza o relógio por NTP (`pool.ntp.org`).
3. Conecta no broker com um ID único (`cardioia-` + MAC do chip) e registra o **Last Will**: se o ESP32
   cair sem avisar, o próprio broker publica `offline` no tópico de status.
4. Publica `online` com *retain*: quem abrir o dashboard depois já recebe o último status.
5. A cada leitura, grava no buffer e, se estiver online, envia tudo o que está guardado, em ordem.

**Simulação de queda.** A chave "Wi-Fi" continua existindo: à esquerda, o ESP32 publica `offline`,
desconecta do broker e passa a guardar as leituras no buffer. À direita, reconecta e o `[SYNC]` envia o
que ficou pendente com `"offline":1`. O mesmo vale se o Wi-Fi ou o broker caírem de verdade, porque
`online` só é verdadeiro com a chave ligada **e** `mqtt.connected()`.

**Por que MQTT e não HTTP?** O cabeçalho do MQTT tem 2 bytes, a conexão fica aberta (sem novo *handshake*
a cada envio) e o modelo publicar/assinar deixa vários consumidores lerem o mesmo dado. Para um wearable a
bateria isso significa menos rádio ligado e menos energia.

## 3. Configuração do dashboard no Node-RED

Usei o Node-RED 4 com o pacote `node-red-dashboard`. O fluxo tem 2 entradas MQTT, 2 funções e 7 widgets.

| Nó | Tipo | Configuração |
|---|---|---|
| Leituras do ESP32 | `mqtt in` | tópico `.../leitura`, saída "JSON parseado" |
| Status do ESP32 | `mqtt in` | tópico `.../status`, saída texto |
| Fog: validar e aplicar limites | `function` (6 saídas) | descarta JSON inválido, calcula alertas, contadores e histórico |
| Gráfico BPM | `ui_chart` (linha) | eixo 0–250 bpm, últimos 10 minutos |
| Temperatura corporal | `ui_gauge` | 33–42 °C, azul < 35, verde 35–38, vermelho ≥ 38 |
| Umidade | `ui_gauge` (donut) | 0–100 % |
| LED virtual de alerta | `ui_template` | círculo verde; vermelho piscando com alerta |
| Histórico de alertas | `ui_template` | últimos 8 alertas, marcando os que vieram do buffer |
| Wearable / Última leitura | `ui_text` | status online/offline e resumo (`#seq`, hora, total recebido) |

**Limites de alerta definidos pelo grupo** (os mesmos do firmware):

| Alerta | Regra |
|---|---|
| Taquicardia | BPM > 120 |
| Bradicardia | 0 < BPM < 50 |
| Febre | temperatura ≥ 38 °C |
| Hipotermia | temperatura < 35 °C |

A função Fog separa **tempo real** de **dados atrasados**: leituras com `"offline":1` não mexem no gráfico
nem no LED (senão o painel mostraria um alerta de horas atrás como se fosse agora), mas entram no contador
e no histórico de alertas, marcadas como "do buffer offline".

**Como rodar:**

```bash
npm install -g node-red            # ou: npx node-red
cd ~/.node-red && npm install node-red-dashboard
node-red
```

Depois, no editor (http://127.0.0.1:1880): menu ☰ → Import → selecionar `node-red/flows.json` → Deploy.
O dashboard fica em **http://127.0.0.1:1880/ui**. Com o Wokwi rodando e a chave à direita, os dados aparecem
em poucos segundos. Para testar o painel sem o Wokwi: `pip install paho-mqtt` e `python testar_mqtt.py publicar`.

## 4. Evidências

Teste feito com o ESP32 no Wokwi publicando no broker e o Node-RED rodando no PC. Roteiro: iniciar com a
chave desligada (offline), apertar o botão rápido (taquicardia), ligar a chave e ver a sincronização.
Monitor Serial dessa execução:

```
[WIFI] Chave: desligada (offline)
[EDGE] Sem SPIFFS (simulador). Buffer circular na RAM: 720 amostras
[WIFI] Conectando em Wokwi-GUEST..... ok
[NTP] Hora sincronizada
[EDGE] Offline -> buffer (1/720): {"seq":1,"ts":1793819384,"temp":36.6,"umid":55,"bpm":0,"alerta":"OK","offline":1}
[ALERTA] TAQUICARDIA
[EDGE] Offline -> buffer (2/720): {"seq":2,"ts":1793819386,"temp":36.6,"umid":55,"bpm":225,"alerta":"TAQUICARDIA","offline":1}
[MQTT] Conectando ao broker... ok
>>> ONLINE (broker conectado)
[SYNC] Enviando 3 leituras guardadas...
[MQTT] -> {"seq":1,...,"bpm":0,"alerta":"OK","offline":1}
[MQTT] -> {"seq":2,...,"bpm":225,"alerta":"TAQUICARDIA","offline":1}
[MQTT] -> {"seq":3,...,"bpm":225,"alerta":"TAQUICARDIA","offline":0}
[SYNC] 3 enviadas, 0 continuam no buffer.
[MQTT] -> {"seq":6,...,"bpm":80,"alerta":"OK","offline":0}
[MQTT] -> {"seq":7,...,"bpm":133,"alerta":"TAQUICARDIA","offline":0}
```

| Print | O que mostra |
|---|---|
| ![wokwi](prints/wokwi_mqtt.png) | Wokwi: LEDs de alerta e online acesos e o `[SYNC]` enviando o buffer ao broker |
| ![alerta](prints/dashboard_alerta.png) | Dashboard logo após a sincronização: LED vermelho (taquicardia), 2 leituras vindas do buffer offline e o histórico marcando a que chegou atrasada |
| ![dashboard](prints/dashboard_normal.png) | Dashboard com novas leituras: gráfico de BPM, gauges e LED verde quando os sinais voltam ao normal |
| ![fluxo](prints/fluxo_node_red.png) | Fluxo no editor do Node-RED |

> No PC usado no teste o Wokwi rodou a ~3% do tempo real. Por isso os BPM do botão saíram exagerados
> (apertos com segundos de intervalo viram frações de segundo no tempo simulado). Só para esse teste, foi
> acrescentado `mqtt.setKeepAlive(120);` depois de `mqtt.setBufferSize(512);`: com o padrão de 15 s, o broker
> (que conta o tempo real) derrubava a conexão do simulador lento. Em um PC com o Wokwi a 100% não é preciso.

## 5. Segurança e boas práticas em IoT médico

- **Broker público é só para o protótipo.** Qualquer um que souber o tópico lê os dados. Em produção:
  HiveMQ Cloud (ou similar) na porta 8883 com **TLS**, usuário e senha por dispositivo e ACL que só deixa
  cada wearable publicar no próprio tópico. No ESP32 isso troca `WiFiClient` por `WiFiClientSecure` com o
  certificado da CA.
- **Dados mínimos (LGPD).** O payload não tem nome, CPF nem localização: só um identificador `paciente01`.
  A ligação entre o ID e a pessoa fica no sistema do hospital, não no broker.
- **Credenciais fora do código** em projetos reais (arquivo de configuração ou provisionamento na fábrica).
- **Last Will e status retido** fazem o painel perceber quando o aparelho some, o que em saúde é tão
  importante quanto um alerta de sinal vital.
- **Alerta em duas camadas.** O LED local funciona sem internet, e o Node-RED recalcula os alertas
  sem depender só do que o aparelho mandou.
- **Eficiência.** JSON curto (~90 bytes), leitura a cada 5 s no aparelho real e buffer local evitam rádio
  ligado o tempo todo.

## 6. Limitações

- O broker público não garante entrega nem privacidade.
- No Wokwi, o SPIFFS não existe; o buffer fica na RAM (720 leituras).
- O simulador pode rodar abaixo do tempo real em PCs mais fracos, o que deixa os BPM do botão distorcidos.
- Grafana Cloud (opcional) não foi usado; o Node-RED cobre gráfico, gauge e alertas pedidos.
