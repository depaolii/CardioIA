# Fase 3: Monitoramento Contínuo (IoT na Saúde)

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

Simulação de um wearable cardíaco com ESP32: captura → processamento local → transmissão → visualização → alerta.

```
 ESP32 (Wokwi)                Broker MQTT           Node-RED (Fog)          Dashboard
 DHT22 + botão de pulso  ──>  HiveMQ público   ──>  limites clínicos   ──>  gráfico, gauge, LED
 alerta local + buffer        (Cloud)               histórico                de alerta
 offline (Edge)
                                         API REST (Python) ──> risco ──> e-mail automático (Ir Além 1)
```

| Parte | Pasta | Entregáveis |
|---|---|---|
| Parte 1: Edge Computing | [parte1/](parte1/) | Código C++ comentado, circuito do Wokwi, relatório de fluxo e resiliência |
| Parte 2: Fog/Cloud | [parte2/](parte2/) | Código ESP32 + MQTT, export do Node-RED, prints, relatório do MQTT e do dashboard |
| Ir Além 1: REST e e-mail | [ir_alem_1/](ir_alem_1/) | API Flask, cliente REST, lógica de risco, e-mail automatizado, relatório |

**Links**

- Wokwi Parte 1: https://wokwi.com/projects/479785426500921345
- Wokwi Parte 2: https://wokwi.com/projects/479785489909378049

## Decisões principais

| Decisão | Motivo |
|---|---|
| Sensor 2 = botão de pulso (BPM por interrupção) | É o exemplo do enunciado e não perde batidas enquanto o código grava ou envia |
| SPIFFS no chip real, buffer circular na RAM no Wokwi | O Wokwi não tem partição SPIFFS; a lógica de resiliência é a mesma |
| Buffer de 8.640 leituras (12 h a 1 leitura/5 s) | Cobre uma noite inteira sem Wi-Fi |
| Buffer cheio: descarta leituras normais e guarda as com alerta | Eventos clínicos valem mais que leituras normais repetidas |
| Broker público `broker.hivemq.com` | Funciona no Wokwi sem cadastro. Para produção: HiveMQ Cloud com TLS (ver Parte 2) |
| Limites iguais em todas as camadas: BPM > 120 ou < 50, temperatura ≥ 38 ou < 35 °C | O alerta não muda de acordo com quem calcula |

## Como rodar tudo

| O quê | Comando |
|---|---|
| Parte 1 e 2 | Abrir o link do Wokwi e clicar em ▶ |
| Dashboard | `node-red` → importar `parte2/node-red/flows.json` → http://127.0.0.1:1880/ui |
| Ir Além 1 | `pip install flask requests` → `python servidor_api.py` e, em outro terminal, `python cliente.py` |
