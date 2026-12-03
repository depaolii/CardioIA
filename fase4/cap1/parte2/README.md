# Parte 2: classificação de imagens médicas com CNN

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

| Arquivo | O que é |
|---|---|
| [`classificacao_cnn.ipynb`](classificacao_cnn.ipynb) | Notebook (Google Colab): CNN do zero, transfer learning com ResNet18 (congelada e com ajuste fino), métricas e protótipo de laudo, já executado com as saídas |
| [`prints/`](prints/) | Prints das métricas, curvas de treino, matrizes de confusão e do protótipo |
| [`modelos/`](modelos/) | Modelos treinados (`cnn_simples.pt`, `resnet18_ajuste_fino.pt`) e `resumo.json` com limiares e métricas |
| [`app/`](app/) | Protótipo web em Flask (envia a radiografia e mostra o resultado) e testes automáticos (`test_app.py`) |

## Como rodar

- **Notebook:** abrir no Google Colab e `Executar tudo`. Na CPU leva cerca de 15 minutos; com GPU, poucos minutos.
- **Protótipo web e testes:**

```bash
cd app
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
python app.py              # abre em http://127.0.0.1:5000
python -m pytest -v        # 16 testes
```

Na primeira vez o torchvision baixa os pesos da ResNet18 do ImageNet (45 MB).

## As abordagens

| | CNN simples do zero | ResNet18 congelada | ResNet18 com ajuste fino |
|---|---|---|---|
| Entrada | 1 × 64 × 64 (cinza) | 3 × 128 × 128 (cinza repetido, normalização do ImageNet) | igual |
| O que treina | a rede toda (~60 mil parâmetros): 4 blocos conv 3×3 (16, 32, 64, 64) + BatchNorm + ReLU, média global, Dropout 30%, linear | só uma camada linear nova (512 → 2) | o último bloco (`layer4`) + a camada final (8,4 milhões de parâmetros) |
| Treino | até 25 épocas, taxa 0,001, aumento de dados | até 40 épocas, taxa 0,001 | até 10 épocas, taxa 0,0001 (10× menor, para não apagar o que a rede já sabe) |

Em todos: perda com **peso por classe**, **AdamW** com decaimento de peso, **taxa que cai pela metade** quando a
validação para de melhorar, **parada antecipada** e escolha da melhor época na validação.

**Limiar escolhido na validação.** Em vez de cortar em 50%, cada modelo usa o maior limiar que ainda encontra pelo menos
**95% das pneumonias da validação**. Assim a prioridade é não deixar doente passar, com o menor número possível de
alarmes falsos. O teste não participa dessa escolha.

**Ajuste fino na CPU.** As camadas até o `layer3` ficam congeladas, então a saída delas é calculada uma vez só e
guardada (154 MB em meia precisão). Cada época roda só o `layer4`, o que cabe na CPU (cerca de 1 minuto por época).

## Resultados no conjunto de teste (624 radiografias, outros pacientes)

| Métrica | CNN do zero | ResNet18 congelada | ResNet18 com ajuste fino |
|---|---|---|---|
| Acurácia | **92,0%** | 88,8% | **92,0%** |
| Precisão (Pneumonia) | **90,3%** | 85,7% | 89,7% |
| Recall / sensibilidade (Pneumonia) | 97,7% | **98,5%** | **98,5%** |
| F1 (Pneumonia) | 93,8% | 91,6% | **93,9%** |
| Especificidade (Normal) | **82,5%** | 72,6% | 81,2% |
| AUC | 97,2% | 97,2% | **97,8%** |
| Pneumonias não detectadas (FN) | 9 | **6** | **6** |
| Normais acusados (FP) | **41** | 64 | 44 |
| Limiar | 0,67 | 0,65 | 0,74 |

![Comparação das métricas](prints/comparacao_metricas.png)

| CNN do zero | ResNet18 com ajuste fino |
|---|---|
| ![Matriz CNN](prints/matriz_cnn_simples.png) | ![Matriz ResNet18](prints/matriz_resnet18_tl.png) |
| ![Curvas CNN](prints/curvas_cnn_simples.png) | ![Curvas ResNet18](prints/curvas_resnet18_tl.png) |

### Antes × depois das melhorias

A 1ª versão usava Adam com taxa fixa, limiar de 50% e a ResNet18 só com a camada final treinada.

| | CNN do zero | ResNet18 |
|---|---|---|
| Acurácia | 91,8% → 92,0% | 85,6% → **92,0%** |
| F1 | 93,5% → 93,8% | 89,5% → **93,9%** |
| Especificidade | 88,0% → 82,5% | 63,7% → **81,2%** |
| Pneumonias não detectadas | 23 → **9** | 5 → 6 |
| Normais acusados | 28 → 41 | 85 → **44** |

**Leitura dos resultados**

- O **ajuste fino** foi o que mais ajudou: a ResNet18 passou a liberar quase o dobro de pulmões normais e continuou
  encontrando 98,5% das pneumonias. É o melhor modelo no F1 e na AUC, e é o usado no mapa de calor do protótipo.
- O **limiar escolhido na validação** fez a CNN trocar alarmes falsos por pneumonias encontradas: deixava passar 23 e
  agora deixa 9, ao custo de 13 normais a mais para revisar. Em triagem essa troca vale a pena.
- A curva de validação da CNN **ainda oscila** em algumas épocas, mesmo com a taxa diminuindo. A validação é pequena
  (516 imagens); por isso a parada antecipada guarda a melhor época, e não a última.
- O ajuste fino decora o treino rápido (perda de treino 0,003 na 5ª época). A parada antecipada ficou com a 2ª época,
  a melhor na validação.

## Protótipo de apresentação

Dois formatos, com a mesma lógica:

1. **No notebook** (seção 6): função `laudo()` com o resultado dos dois modelos, se eles concordam e um mapa de calor
   (CAM, *Class Activation Map*) mostrando as regiões que mais pesaram na decisão. No Colab dá para enviar uma imagem
   própria.
2. **Web, em Flask** (`app/`): o usuário envia a radiografia ou escolhe um dos 6 exemplos do teste. A tela mostra:
    - uma conclusão em linguagem simples (verde: sem sinais; vermelho: compatível com pneumonia; amarelo: modelos
      discordam, revisão prioritária);
    - a probabilidade de cada modelo, com o limiar marcado na barra, e quanto ele acertou no teste;
    - o mapa de calor sobre a radiografia.

O app recusa arquivo que não seja PNG/JPG, arquivo acima de 5 MB e nome de exemplo fora da lista. Também tem uma API
JSON (`/api/exemplos` e `/api/analisar`), usada pelo app mobile do [Ir Além 2](../ir_alem_2/). Os 16 testes
automáticos cobrem extensão errada, arquivo que não é imagem, envio vazio, nome fora da lista, a análise dos exemplos
e a API.

| Tela inicial | Resultado |
|---|---|
| ![Tela inicial](prints/app_inicio.png) | ![Resultado](prints/app_resultado.png) |

![Protótipo no notebook](prints/prototipo_laudos.png)

Os exemplos são as primeiras imagens de cada classe no teste, sem escolher as que deram certo. O primeiro exemplo do
notebook é um erro dos dois modelos (normal classificado como pneumonia), mantido de propósito.

## Limitações

- Radiografias de crianças de um único centro; o modelo não serve para adultos sem novo treino.
- Duas classes apenas e resolução baixa (64 e 128 px).
- O ajuste fino não usa aumento de dados (as saídas do `layer3` são guardadas prontas).
- O mapa de calor da ResNet18 é aproximado (grade de 4 × 4 ampliada) e mostra tendência, não a lesão exata.
- Sem validação clínica: é um protótipo de estudo, não um dispositivo médico.
