# Ir Além 1: Comunicação automatizada com REST e e-mail

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

| Arquivo | O que é |
|---|---|
| [servidor_api.py](servidor_api.py) | API REST (Flask + SQLite) que recebe e devolve leituras e alertas |
| [cliente.py](cliente.py) | Cliente REST: simula o wearable, consulta o histórico, verifica risco e dispara e-mail |
| [risco.py](risco.py) | Lógica de verificação de risco (com testes: `python risco.py`) |
| [email_alerta.py](email_alerta.py) | Automação do e-mail (simulado em `.eml` ou envio real por SMTP) |
| [exemplo_execucao.txt](exemplo_execucao.txt) | Saída de uma execução completa |
| [caixa_saida/](caixa_saida/) | E-mails gerados nessa execução (abrem no Outlook/Thunderbird) |

## Como rodar

```bash
pip install flask requests
python servidor_api.py          # terminal 1: API em http://127.0.0.1:5000
python cliente.py               # terminal 2: roda o cenário completo
```

## 1. Fluxo implementado

```
cliente.py                                   servidor_api.py (Flask + SQLite)
  │ 1. POST /api/leituras  {bpm,temp,...} ──>  valida e grava  ──> 201 {id}
  │ 2. GET  /api/leituras?limite=10       ──>  últimas 10 do paciente
  │ 3. risco.verificar_risco(atual, anteriores)
  │ 4. risco médio/alto? ── email_alerta.enviar_alerta()  ──> caixa_saida/*.eml (ou SMTP)
  │                    └── POST /api/alertas              ──>  grava o alerta
  └ 5. GET /api/alertas                   ──>  resumo final
```

O cliente roda um cenário de 38 leituras (uma a cada 5 s no tempo simulado) em 5 fases: repouso,
taquicardia, recuperação, febre e "desmaio" (bradicardia sem movimento). Cada leitura vai e volta pela
API, como aconteceria com um app de monitoramento separado do wearable.

## 2. API REST

| Método | Rota | Função | Respostas |
|---|---|---|---|
| GET | `/api/saude` | Confere se a API está no ar | 200 |
| POST | `/api/leituras` | Grava uma leitura | 201, 400 (campo faltando / não numérico), 422 (fora da faixa fisiológica) |
| GET | `/api/leituras?paciente=p01&limite=20` | Últimas leituras, da mais antiga para a mais nova | 200 |
| POST | `/api/alertas` | Registra um alerta gerado pelo monitor | 201, 400 |
| GET | `/api/alertas?paciente=p01` | Lista os alertas | 200 |

Os dados ficam em SQLite (`cardioia.db`, criado ao iniciar). A API valida a entrada antes de gravar: rejeita
JSON sem `paciente`, `bpm` ou `temp`, valores que não são números e valores impossíveis (ex.: 400 bpm ou
60 °C), para que um sensor com defeito não gere alertas falsos.

## 3. Lógica de verificação de risco

| Risco | Regra | Gravidade |
|---|---|---|
| Taquicardia | BPM > 120 | média; **alta** se > 150 ou 3 leituras seguidas acima de 120 |
| Bradicardia | 0 < BPM < 50 | média |
| Febre | temperatura ≥ 38 °C | média; **alta** se ≥ 39 °C |
| Hipotermia | temperatura < 35 °C | alta |
| Ausência de movimento | movimento < 0,05 g em 6 leituras seguidas (~30 s) | **alta** se o coração também estiver alterado (possível desmaio); **baixa** se estiver normal (pode estar dormindo) |

A regra usa o **histórico** que vem da API, não só a leitura atual. Isso evita alarme por um pico isolado
(a taquicardia sustentada vale mais que a pontual) e permite detectar a ausência de movimento, que só existe
ao longo do tempo. Os limites são os mesmos do ESP32 e do Node-RED da Parte 2.

## 4. Automação do e-mail

Só riscos **médios ou altos** geram e-mail. Para não lotar a caixa da equipe, o mesmo tipo de risco só gera
outro e-mail depois de 10 minutos, **a não ser que a gravidade suba** (ex.: taquicardia média → alta).

O e-mail tem paciente, horário da leitura, sinais vitais, riscos detectados e uma ação sugerida, e avisa
que não substitui avaliação médica.

- **Modo simulação (padrão):** o e-mail completo é salvo como `.eml` em `caixa_saida/`. Nada sai do computador.
- **Modo real:** com as variáveis `SMTP_HOST`, `SMTP_PORTA`, `SMTP_USUARIO`, `SMTP_SENHA` e `EMAIL_DESTINO`
  definidas, envia por SMTP com STARTTLS (no Gmail, com senha de app). As credenciais ficam só no ambiente.

## 5. Resultado da execução

Trecho de [exemplo_execucao.txt](exemplo_execucao.txt):

```
[taquicardia] 14:35:31  137 bpm  36.7 °C  mov 0.71  ->  taquicardia(media)
    >>> ALERTA MEDIA: e-mail simulado salvo em caixa_saida/..._p01_media.eml
[taquicardia] 14:35:36  130 bpm  36.9 °C  mov 0.92  ->  taquicardia(media)
[taquicardia] 14:35:41  151 bpm  36.9 °C  mov 0.97  ->  taquicardia(alta)
    >>> ALERTA ALTA: e-mail simulado salvo em caixa_saida/..._p01_alta.eml
...
[desmaio    ] 14:37:26   45 bpm  36.3 °C  mov 0.00  ->  bradicardia(media), sem_movimento(alta)
    >>> ALERTA ALTA: e-mail simulado salvo em caixa_saida/..._p01_alta.eml

Alertas registrados na API: 6
```

Foram 38 leituras, 20 com algum risco e **6 e-mails**: o controle de repetição evitou 14 e-mails
repetidos. Os 4 riscos do enunciado (taquicardia, febre, bradicardia e ausência de movimento) foram detectados.

## 6. Limitações e próximos passos

- A API não tem autenticação. Em produção: token por dispositivo e HTTPS.
- O monitor faz *polling* (consulta a cada leitura). Com muitos pacientes, seria melhor a API avisar
  (webhook) ou ligar direto no MQTT da Parte 2.
- O movimento é simulado; no wearable real viria de um acelerômetro (ex.: MPU6050).
