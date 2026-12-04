# Parte 2: classificação de imagens médicas com CNN

**Alunos:** Marcello De Paoli Sobrinho (RM 567562) e Victor Henrique de Almeida (RM 567469)

| Arquivo | O que é |
|---|---|
| [`classificacao_cnn.ipynb`](classificacao_cnn.ipynb) | Notebook (Colab) com CNN do zero, ResNet18 congelada e com ajuste fino, métricas e protótipo de laudo, já executado |
| [`prints/`](prints/) | Métricas, curvas de treino, matrizes de confusão e telas do protótipo |
| [`modelos/`](modelos/) | Modelos treinados e `resumo.json` com limiares e métricas |
| [`app/`](app/) | Protótipo web em Flask, com API JSON e 16 testes automáticos |

No Colab o notebook leva cerca de 15 minutos na CPU e poucos minutos com GPU. Para o protótipo:

```bash
cd app
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
python app.py              # http://127.0.0.1:5000
python -m pytest -v        # 16 testes
```

Na primeira vez o torchvision baixa os pesos da ResNet18 do ImageNet (45 MB).

## Modelos

| | CNN do zero | ResNet18 congelada | ResNet18 com ajuste fino |
|---|---|---|---|
| Entrada | 1 × 64 × 64 (cinza) | 3 × 128 × 128 (cinza repetido, normalização do ImageNet) | igual |
| O que treina | a rede toda (~60 mil parâmetros): 4 blocos conv 3×3 (16, 32, 64, 64) com BatchNorm e ReLU, média global, Dropout 30%, linear | só a camada final (512 → 2) | o `layer4` e a camada final (8,4 milhões de parâmetros) |
| Treino | até 25 épocas, taxa 0,001, aumento de dados | até 40 épocas, taxa 0,001 | até 10 épocas, taxa 0,0001 |

Nos três: perda com peso por classe, AdamW com decaimento de peso, taxa cortada pela metade quando a validação para
de melhorar, parada antecipada e melhor época escolhida na validação. A taxa do ajuste fino é 10 vezes menor para não
apagar o que a rede aprendeu no ImageNet.

O limiar de cada modelo é o maior que ainda encontra 95% das pneumonias da validação (o padrão seria 50%). Em
triagem, deixar um doente passar custa mais que um alarme falso. O teste não entra nessa escolha.

Treinar a ResNet18 inteira na CPU levaria uns 3 minutos por época. Como as camadas até o `layer3` ficam congeladas, a
saída delas foi calculada uma vez e guardada (154 MB em meia precisão); cada época roda só o `layer4`, em cerca de 1
minuto.

## Resultados no teste (624 radiografias de outros pacientes)

| Métrica | CNN do zero | ResNet18 congelada | ResNet18 com ajuste fino |
|---|---|---|---|
| Acurácia | **92,0%** | 88,8% | **92,0%** |
| Precisão (Pneumonia) | **90,3%** | 85,7% | 89,7% |
| Recall (Pneumonia) | 97,7% | **98,5%** | **98,5%** |
| F1 (Pneumonia) | 93,8% | 91,6% | **93,9%** |
| Especificidade (Normal) | **82,5%** | 72,6% | 81,2% |
| AUC | 97,2% | 97,2% | **97,8%** |
| Pneumonias não detectadas | 9 | **6** | **6** |
| Normais acusados | **41** | 64 | 44 |
| Limiar | 0,67 | 0,65 | 0,74 |

![Comparação das métricas](prints/comparacao_metricas.png)

| CNN do zero | ResNet18 com ajuste fino |
|---|---|
| ![Matriz CNN](prints/matriz_cnn_simples.png) | ![Matriz ResNet18](prints/matriz_resnet18_tl.png) |
| ![Curvas CNN](prints/curvas_cnn_simples.png) | ![Curvas ResNet18](prints/curvas_resnet18_tl.png) |

O ajuste fino foi o que mais pesou. Com só a camada final treinada, a ResNet18 acusava 64 normais; com o `layer4`
ajustado, passou a acusar 44 e continuou achando 98,5% das pneumonias. Ela é a melhor em F1 e AUC, e é a que gera o
mapa de calor. A CNN do zero, com 60 mil parâmetros, chegou perto: mesma acurácia e menos alarmes falsos, mas deixa
passar 9 pneumonias contra 6.

A curva de validação da CNN ainda oscila em algumas épocas, porque a validação é pequena (516 imagens). Por isso a
parada antecipada guarda a época com menor perda na validação. O ajuste fino decora o treino rápido (perda 0,003 na 5ª
época); a melhor época na validação foi a 2ª.

## Protótipo

No notebook (seção 6), a função `laudo()` mostra o resultado dos dois modelos, se eles concordam e um mapa de calor
(CAM) com as regiões que mais pesaram. No Colab dá para enviar uma imagem própria.

No Flask (`app/`), o usuário envia a radiografia ou escolhe um dos 6 exemplos do teste. A tela mostra uma conclusão
em cores (verde sem sinais, vermelho compatível com pneumonia, amarelo quando os modelos discordam e o exame vai para
revisão prioritária), a probabilidade de cada modelo com o limiar marcado na barra e o mapa de calor. O app recusa
arquivo que não seja PNG ou JPG, arquivo acima de 5 MB e nome de exemplo fora da lista. A API JSON (`/api/exemplos` e
`/api/analisar`) atende o app mobile do [Ir Além 2](../ir_alem_2/).

| Tela inicial | Resultado |
|---|---|
| ![Tela inicial](prints/app_inicio.png) | ![Resultado](prints/app_resultado.png) |

![Protótipo no notebook](prints/prototipo_laudos.png)

Os exemplos são as primeiras imagens de cada classe no teste, sem escolher as que deram certo. O primeiro exemplo do
notebook é um erro dos dois modelos (normal classificado como pneumonia) e ficou de propósito.

## Limitações

O modelo foi treinado com crianças de um único centro e não serve para adultos sem novo treino. São duas classes e
resolução baixa (64 e 128 px). O ajuste fino não usa aumento de dados, porque as saídas do `layer3` ficam guardadas
prontas. O mapa de calor da ResNet18 é uma grade 4 × 4 ampliada: mostra a região, não a lesão. Não houve validação
clínica.
