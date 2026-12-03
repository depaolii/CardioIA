# Ir Além 1: ética e governança em visão computacional

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

| Arquivo | O que é |
|---|---|
| [`fairness.ipynb`](fairness.ipynb) | Notebook (Colab) com as limitações do dataset, métricas de fairness por grupo, intervalo de confiança e mitigação, já executado |
| [`prints/`](prints/) | Gráficos do dataset e das taxas de acerto e erro por grupo |
| `resultados_fairness.json` | Números usados neste relatório, gerados pelo notebook |

Usa os dois modelos treinados na Parte 2 (`../parte2/modelos`), sem treinar de novo. No Colab, os modelos são baixados
do GitHub sozinhos.

## 1. Limitações do dataset (PneumoniaMNIST)

| Limitação | Risco |
|---|---|
| **Desbalanceado:** 74% de pneumonia no treino, 62,5% no teste | Tende a dizer "pneumonia" demais; a precisão muda com a prevalência do hospital |
| **Uma população só:** crianças de 1 a 5 anos de um único centro na China | Não vale para adultos, outras etnias, outros aparelhos |
| **Sem metadados:** não há sexo, idade, etnia, aparelho ou hospital | Não dá para medir fairness demográfica |
| **Duas classes:** bacteriana e viral juntas, sem outras doenças | Outra alteração cai à força em "normal" ou "pneumonia" |
| **128 × 128 px** e 8 cópias exatas entre treino e validação (removidas) | Sinais pequenos somem; validação otimista se não limpar |

![Limitações do dataset](prints/limitacoes_dataset.png)

## 2. Como foi medido

Sem dados das pessoas, os grupos foram feitos com características da imagem, que dependem do aparelho, da
exposição e do porte da criança. A imagem é dividida em 3 faixas de **brilho** (média dos pixels) e 3 de
**contraste** (desvio dos pixels), com cortes nos tercis do treino. É um substituto da análise demográfica, não a
análise demográfica.

As métricas de fairness, implementadas à mão:
- **Paridade demográfica:** diferença na taxa de positivos entre os grupos.
- **Impacto desigual:** razão entre a menor e a maior taxa de positivos.
- **Igualdade de oportunidade:** diferença de TPR, ou seja, de pneumonias encontradas.
- ***Equalized odds:*** a maior entre a diferença de TPR e a de FPR (normais acusados).

Os intervalos de 95% vêm de *bootstrap* com 2.000 repetições no teste.

Em saúde a paridade demográfica **não é a meta**, porque um grupo com mais doentes deve ter mais positivos. O que
conta é a igualdade de oportunidade e o *equalized odds*.

## 3. Resultados (teste, 624 radiografias)

**Risco de atalho.** Uma regressão logística só com brilho e contraste chega a **AUC 0,84**. Nas imagens claras, 90%
do treino é pneumonia; nas de contraste baixo, 97%. Parte disso é a própria doença, porque a consolidação deixa o
pulmão mais branco. Outra parte pode ser o aparelho. Sem metadados não dá para separar as duas causas.

| Modelo | Grupo | Dif. TPR | Dif. FPR (IC 95%) | Impacto (razão) |
|---|---|---|---|---|
| CNN do zero | brilho | 0,032 | **0,367** (0,22 a 0,52) | 0,68 |
| CNN do zero | contraste | **0,087** | 0,136 (0,05 a 0,44) | 0,39 |
| ResNet18 ajuste fino | brilho | 0,024 | 0,222 (0,14 a 0,37) | 0,73 |
| ResNet18 ajuste fino | contraste | 0,029 | 0,221 (0,07 a 0,54) | 0,41 |

![Fairness por grupo](prints/fairness_por_grupo.png)

- **Pneumonias encontradas (TPR):** quase iguais entre os grupos na ResNet18, com diferença de até 3 pontos. A CNN
  encontra menos pneumonias nas imagens de contraste alto: 91,3%, contra 100% nas de contraste baixo.
- **Alarmes falsos (FPR):** é aqui que está a desigualdade. Na ResNet18, uma criança saudável com radiografia escura
  é acusada em 6,7% dos casos, e com radiografia clara em 28,9%. Na CNN, de 3,3% a 40,0%. Na prática, quem tem a
  imagem mais clara recebe mais exames repetidos, mais radiação e mais antibióticos sem necessidade.
- **O impacto desigual fica abaixo de 0,8**, o que reprovaria na "regra dos 80%". Mas isso vem da prevalência
  diferente entre os grupos e, em saúde, não é por si só injusto.
- Os grupos são pequenos (de 11 a 161 normais), então os intervalos são largos. A diferença de FPR por brilho é a mais
  firme.

## 4. Mitigação testada: limiar por grupo

É um pós-processamento no estilo de Hardt et al. (2016). Cada faixa ganha o seu limiar, com a mesma regra da Parte 2:
o maior limiar que encontra ≥ 95% das pneumonias, escolhido **na validação**.

| Modelo | Grupo | Dif. FPR antes → depois | Acurácia | Pneumonias perdidas | Normais acusados |
|---|---|---|---|---|---|
| CNN do zero | brilho | 0,367 → **0,189** | 92,0% → 92,0% | 9 → 8 | 41 → 42 |
| ResNet18 | brilho | 0,222 → **0,124** | 92,0% → **93,1%** | 6 → 9 | 44 → **34** |
| CNN do zero | contraste | 0,136 → 0,111 | 92,0% → 90,2% | 9 → 14 | 41 → 47 |
| ResNet18 | contraste | 0,221 → 0,183 | 92,0% → 90,7% | 6 → 6 | 44 → 52 |

Por **brilho** funcionou: a diferença de alarmes falsos caiu quase pela metade. Na ResNet18 o total de alarmes falsos
também caiu, com 3 pneumonias a mais perdidas. Por **contraste** a diferença caiu, mas o modelo errou mais no
geral. A faixa de contraste baixo tem só 5 normais na validação, e o limiar dela virou quase um chute. A lição é que
ajuste por grupo exige dados suficientes em cada grupo. Aqui o limiar por grupo é aceitável porque o atributo sai da
própria imagem. Com sexo ou etnia, isso exigiria discussão legal e clínica.

## 5. Práticas propostas

| Prática | Para quê |
|---|---|
| Coletar idade, sexo, aparelho e hospital com a imagem | Medir fairness de verdade |
| Validar em outro hospital e em adultos antes de qualquer uso | O dataset é de um centro só, só de crianças |
| Normalizar a exposição (equalização de histograma) e aumentar mais brilho e contraste no treino | Reduzir o atalho pelo aparelho |
| Publicar métricas por grupo junto com as gerais (*model card*) | Quem usa sabe onde o modelo erra |
| Limiar por grupo só com validação grande em cada grupo | Evitar o que aconteceu no contraste |
| Médico sempre revisa; monitorar os alarmes falsos por grupo no uso real | A IA faz triagem, não dá diagnóstico |

> Referências: Kermany et al., *Cell* 2018 (dataset original); Yang et al., MedMNIST v2, *Scientific Data* 2023;
> Hardt, Price e Srebro, *Equality of Opportunity in Supervised Learning*, NeurIPS 2016.
