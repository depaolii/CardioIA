# Fase 4, Cap. 1: Visão Computacional na Clínica

**Alunos:** Marcello De Paoli Sobrinho (RM 567562) e Victor Henrique de Almeida (RM 657469)

Protótipo de assistente que lê radiografias de tórax e indica sinais de pneumonia, para ajudar o médico a decidir que
exame olhar primeiro.

```
PneumoniaMNIST (5.856 radiografias)
   │  pré-processamento (Parte 1)
   ▼
CNN do zero (64 px) e ResNet18 com ajuste fino (128 px)  (Parte 2)
   │
   ▼
Protótipo: laudo simples + mapa de calor, no notebook, no Flask e no app mobile
```

| Parte | Pasta | Entregáveis |
|---|---|---|
| Parte 1: pré-processamento | [parte1/](parte1/) | Notebook do pipeline e relatório |
| Parte 2: classificação com CNN | [parte2/](parte2/) | Notebook com CNN do zero e transfer learning, prints das métricas, protótipo Flask |
| Ir Além 1: ética e fairness | [ir_alem_1/](ir_alem_1/) | Notebook e relatório sobre vieses do dataset e dos modelos |
| Ir Além 2: app mobile | [ir_alem_2/](ir_alem_2/) | App React Native ligado ao Flask e vídeo da interação |
| Relatório em PDF | [Relatorio_CardioIA_Fase4_Marcello_RM567562.pdf](Relatorio_CardioIA_Fase4_Marcello_RM567562.pdf) | Os READMEs desta fase |

No teste (624 radiografias de outros pacientes), os dois modelos acertaram 92,0%. A ResNet18 com ajuste fino teve
F1 de 93,9% e AUC de 97,8%; a CNN do zero, F1 de 93,8% e AUC de 97,2%.

## Como rodar

| O quê | Como |
|---|---|
| Notebooks | Abrir no Google Colab e usar `Executar tudo` (o dataset é baixado sozinho) |
| Protótipo web | `cd parte2/app` → `pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu` → `python app.py` → http://127.0.0.1:5000 |
| Testes do app | `cd parte2/app` → `python -m pytest -v` (16 testes) |
| App mobile | ver [ir_alem_2/README.md](ir_alem_2/README.md) |

> Protótipo acadêmico com dados públicos. Não é dispositivo médico e não substitui o médico.
