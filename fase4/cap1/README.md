# Fase 4, Cap. 1: Visão Computacional na Clínica

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

Protótipo de **Assistente Cardiológico Virtual** que lê radiografias de tórax e indica se há sinais de pneumonia.
É uma ferramenta de triagem: aponta os exames que o médico deve olhar primeiro.

```
Radiografia de tórax (PneumoniaMNIST, 5.856 imagens)
   │  pré-processamento: redimensiona, normaliza, aumento de dados, treino/validação/teste
   ▼
CNN do zero (64 px)   e   ResNet18 com transfer learning e ajuste fino (128 px)
   │
   ▼
Protótipo: laudo simples + mapa de calor (notebook e Flask)
```

| Parte | Pasta | Entregáveis |
|---|---|---|
| Parte 1: pré-processamento | [parte1/](parte1/) | Notebook do pipeline e relatório das etapas |
| Parte 2: classificação com CNN | [parte2/](parte2/) | Notebook com CNN do zero e transfer learning, prints das métricas, protótipo web em Flask |
| Ir Além 1: ética e fairness | [ir_alem_1/](ir_alem_1/) | Vieses do dataset, métricas de fairness por grupo e mitigação (notebook + relatório) |
| Ir Além 2: app mobile | [ir_alem_2/](ir_alem_2/) | App React Native (Expo) ligado ao backend Flask, com vídeo da interação |
| Relatório em PDF | [Relatorio_CardioIA_Fase4_Marcello_RM567562.pdf](Relatorio_CardioIA_Fase4_Marcello_RM567562.pdf) | Os READMEs desta fase em PDF |

## Resultado principal (teste, 624 radiografias de outros pacientes)

| Modelo | Acurácia | Recall (Pneumonia) | Especificidade | F1 | AUC |
|---|---|---|---|---|---|
| CNN simples do zero | **92,0%** | 97,7% | **82,5%** | 93,8% | 97,2% |
| ResNet18 congelada (só a camada final) | 88,8% | **98,5%** | 72,6% | 91,6% | 97,2% |
| ResNet18 com ajuste fino (transfer learning) | **92,0%** | **98,5%** | 81,2% | **93,9%** | **97,8%** |

## Decisões principais

| Decisão | Motivo |
|---|---|
| PneumoniaMNIST em vez do NIH Chest X-rays | 75 MB contra 42 GB; rótulos conferidos; roda no Colab grátis |
| Manter a divisão oficial de teste | O teste é de outros pacientes; sortear de novo misturaria o mesmo paciente no treino e no teste |
| Não espelhar as imagens no aumento de dados | O coração fica do lado esquerdo; espelhar criaria uma anatomia que não existe |
| Pesos de classe na perda | 74% do treino é pneumonia; sem peso, a rede chutaria sempre "Pneumonia" |
| Ajuste fino só do `layer4`, com a saída do `layer3` guardada | Ajustar a rede inteira na CPU leva ~3 min por época; assim leva ~1 min |
| Limiar escolhido na validação (encontrar ≥ 95% das pneumonias) | Em triagem, deixar doente passar é pior que um alarme falso; o teste não entra na escolha |
| Taxa que diminui sozinha, decaimento de peso e parada antecipada | Treino mais estável e menos "decoreba" |
| Dois modelos no protótipo | Quando discordam, o exame vai para revisão prioritária |

## Como rodar

| O quê | Como |
|---|---|
| Notebooks | Abrir no Google Colab → `Executar tudo` (o dataset é baixado sozinho) |
| Protótipo web | `cd parte2/app` → `pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu` → `python app.py` → http://127.0.0.1:5000 |
| Testes do app | `cd parte2/app` → `python -m pytest -v` (16 testes) |
| App mobile | ver [ir_alem_2/README.md](ir_alem_2/README.md) (`npm install` → `npx expo start`) |

> Protótipo acadêmico com dados públicos. Não é um dispositivo médico e não substitui a avaliação de um profissional.
