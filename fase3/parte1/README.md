# Parte 1: Armazenamento e processamento local (Edge Computing)

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

**Projeto no Wokwi:** https://wokwi.com/projects/479785426500921345

| Arquivo | O que é |
|---|---|
| [sketch.ino](sketch.ino) | Código C++ comentado do ESP32 |
| [diagram.json](diagram.json) | Circuito do Wokwi |
| [libraries.txt](libraries.txt) | Biblioteca usada (DHT sensor library for ESPx) |

## 1. O que o protótipo faz

O ESP32 faz o papel de um wearable cardíaco. Ele lê dois sensores, decide na hora se há risco
e guarda as leituras até ter conexão para mandá-las à nuvem.

| Componente | Pino | Papel |
|---|---|---|
| DHT22 (sensor 1) | GPIO 15 | Temperatura (°C) e umidade (%) |
| Botão "Batimento" (sensor 2) | GPIO 4 | Cada aperto é um batimento. O código calcula os BPM |
| Chave deslizante "Wi-Fi" | GPIO 13 | Variável booleana `wifiConectado` (direita = online) |
| LED vermelho | GPIO 2 | Aceso quando há alerta |
| LED verde | GPIO 14 | Aceso quando está online |

## 2. Fluxo de funcionamento

A cada 2 segundos (no aparelho real seriam 5 s), o `loop()` faz:

1. **Lê a chave** e atualiza `wifiConectado`. O LED verde mostra o estado.
2. **Lê o DHT22.** Se a leitura falhar (`NaN`), o ciclo é ignorado em vez de gravar lixo.
3. **Calcula os BPM.** O botão está ligado a uma interrupção (`attachInterrupt`), então nenhum aperto
   se perde, nem quando o código está ocupado gravando ou enviando. A interrupção guarda o instante
   das últimas 5 batidas, e o BPM é `60000 / média dos intervalos`. Apertos com menos de 250 ms entre si
   são ignorados (filtro de *bounce*, limite de 240 BPM). Sem aperto por 10 s, o BPM vira 0 ("sem sinal").
4. **Processa localmente (Edge).** Compara com os limites clínicos e acende o LED vermelho na hora,
   sem depender da internet:

   | Alerta | Regra |
   |---|---|
   | Taquicardia | BPM > 120 |
   | Bradicardia | 0 < BPM < 50 |
   | Febre | temperatura ≥ 38,0 °C |
   | Hipotermia | temperatura < 35,0 °C |

5. **Grava no buffer local** a linha `seq,tempo_ms,temperatura,umidade,bpm,alerta`.
   Toda leitura passa pelo buffer, online ou offline.
6. **Se estiver online, sincroniza:** envia as leituras guardadas, da mais antiga para a mais nova, com
   `Serial.println("[NUVEM] ...")`, e apaga o que foi enviado.

Monitor Serial (as três primeiras linhas são de uma execução no Wokwi; as demais mostram o formato
que o código imprime ao reconectar):

```
[EDGE] Sem SPIFFS (simulador). Buffer circular na RAM: 720 amostras + 72 de reserva p/ alertas
[EDGE] Offline -> guardado no buffer (1/720): 1,2008,36.6,55,0,OK
[EDGE] Offline -> guardado no buffer (2/720): 2,4015,36.6,55,0,OK
>>> Wi-Fi CONECTADO
[SYNC] Conexão disponível: enviando 3 leituras guardadas...
[NUVEM] 1,2008,36.6,55,0,OK
[NUVEM] 2,4015,36.6,55,0,OK
[NUVEM] 3,6022,36.6,55,72,OK
[SYNC] 3 enviadas, 0 continuam no buffer.
```

## 3. Lógica de resiliência offline

**Onde os dados ficam.** No ESP32 real, o buffer é o arquivo `/leituras.csv` no SPIFFS, que sobrevive
a reinício e falta de bateria (no boot, o código conta as linhas que ficaram pendentes). O Wokwi não tem
partição SPIFFS, então `SPIFFS.begin()` falha. O código detecta isso e passa a usar um **buffer
circular na RAM**, com a mesma lógica. Como o enunciado sugere, cada leitura também aparece no
Monitor Serial, que funciona como registro alternativo.

**Sem perder dados no meio do envio.** Se a conexão cair durante a sincronização, o que ainda não foi
enviado continua guardado. No SPIFFS, as linhas restantes vão para `/resto.csv`, que depois é renomeado.
Na RAM, o início do círculo só avança depois de cada envio bem-sucedido. A numeração `seq` deixa a
nuvem conferir se faltou alguma leitura.

**Estratégia de armazenamento limitado (modelo de negócio).** O caso de uso é um paciente cardiológico
em casa, que pode ficar uma noite inteira sem Wi-Fi (roteador desligado, queda de internet):

| Item | Valor |
|---|---|
| Frequência de leitura (aparelho real) | 1 a cada 5 s = 720 por hora |
| Autonomia offline desejada | 12 horas |
| Capacidade no SPIFFS | **8.640 amostras** (~35 bytes cada = ~300 KB de 1,3 MB) |
| Capacidade na RAM (plano B do simulador) | 720 amostras (1 hora, 12 bytes cada = ~9 KB) |
| Reserva extra | +10% só para leituras com alerta |

Quando o buffer enche, **as leituras normais passam a ser descartadas, mas as leituras com alerta continuam
sendo guardadas** na reserva de 10%. A escolha é de saúde: para o médico, 12 horas de histórico normal mais
todos os eventos de risco valem mais que as últimas horas de leituras normais. Cada descarte é contado e
impresso no Serial.

Para economizar memória, na RAM cada leitura é um `struct` de 12 bytes (temperatura ×10 em `int16`,
alertas como bits em 1 byte), em vez de texto.

## 4. Como testar no Wokwi

1. Abra o link e clique em ▶. A chave começa à esquerda (**offline**): as leituras se acumulam no buffer.
2. Aperte o botão **Batimento** (ou a tecla `b` com o foco no circuito) no ritmo de um coração.
   Para testar o alerta de taquicardia, aperte rápido (mais de 2 vezes por segundo).
3. Clique no DHT22 e suba a temperatura para 38,5 °C: aparece `[ALERTA] FEBRE` e o LED vermelho acende.
4. Passe a chave para a direita (**online**): aparece `[SYNC]`, e tudo o que estava guardado é enviado em ordem.

> Observação: o simulador pode rodar mais devagar que o tempo real em computadores mais fracos (o contador
> de velocidade fica no canto do Wokwi). Nesse caso os BPM calculados ficam distorcidos, porque o ESP32 mede
> o tempo simulado.

## 5. Limitações

- O SPIFFS só funciona no chip real. No simulador os dados ficam na RAM e se perdem ao parar a simulação.
- O botão é uma simulação simples do sensor de pulso. Um sensor real (MAX30102, por exemplo) mede por luz e
  precisa de filtro de sinal.
- O DHT22 mede o ar ao redor. Em um wearable real a temperatura seria medida na pele, com sensor de contato.
