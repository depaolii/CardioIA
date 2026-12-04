# Ir Além 1: ética e governança em visão computacional

**Alunos:** Marcello De Paoli Sobrinho (RM 567562) e Victor Henrique de Almeida (RM 657469)

O notebook [`fairness.ipynb`](fairness.ipynb), já executado, analisa os vieses do dataset e dos dois modelos da Parte 2,
sem treinar de novo. Os gráficos ficam em [`prints/`](prints/) e os números deste relatório em
`resultados_fairness.json`. No Colab os modelos são baixados do GitHub sozinhos.

## Limitações do dataset

| Limitação | Risco |
|---|---|
| Desbalanceado: 74% de pneumonia no treino e 62,5% no teste | Tende a dizer "pneumonia" demais; a precisão muda com a prevalência de cada hospital |
| Crianças de 1 a 5 anos de um único centro na China | Não vale para adultos, outras etnias ou outros aparelhos |
| Sem sexo, idade, etnia, aparelho ou hospital | Não dá para medir fairness demográfica |
| Duas classes, sem outras doenças | Outra alteração cai à força em "normal" ou "pneumonia" |
| 128 × 128 px | Sinais pequenos somem |

![Limitações do dataset](prints/limitacoes_dataset.png)

## Método

Sem dados das pessoas, montamos os grupos com duas medidas da própria imagem, que mudam com o aparelho, a exposição e o
porte da criança: brilho (média dos pixels) e contraste (desvio dos pixels). Cada uma foi dividida em 3 faixas pelos
tercis do treino. É um substituto, e mais fraco que uma análise por sexo ou idade.

Comparamos as faixas com quatro métricas, calculadas à mão: diferença de taxa de positivos (paridade demográfica), razão
entre a menor e a maior taxa (impacto desigual), diferença de TPR (igualdade de oportunidade) e a maior diferença entre
TPR e FPR (*equalized odds*). Os intervalos de 95% vêm de 2.000 sorteios do teste (*bootstrap*). Em saúde a paridade
demográfica não é meta, porque um grupo com mais doentes deve ter mais positivos; o que conta é achar a doença com a
mesma chance em todos os grupos e errar com a mesma chance também.

## Resultados (teste, 624 radiografias)

Uma regressão logística só com brilho e contraste já separa as classes com AUC de 0,84. Nas imagens claras, 90% do
treino é pneumonia; nas de contraste baixo, 97%. Parte disso é a doença, porque a consolidação deixa o pulmão mais
branco, e parte pode ser o aparelho. Sem metadados não dá para separar as duas causas, e esse é o risco de o modelo
aprender um atalho.

| Modelo | Grupo | Dif. TPR | Dif. FPR (IC 95%) | Impacto (razão) |
|---|---|---|---|---|
| CNN do zero | brilho | 0,032 | **0,367** (0,22 a 0,52) | 0,68 |
| CNN do zero | contraste | **0,087** | 0,136 (0,05 a 0,44) | 0,39 |
| ResNet18 ajuste fino | brilho | 0,024 | 0,222 (0,14 a 0,37) | 0,73 |
| ResNet18 ajuste fino | contraste | 0,029 | 0,221 (0,07 a 0,54) | 0,41 |

![Fairness por grupo](prints/fairness_por_grupo.png)

Na ResNet18, a chance de achar uma pneumonia quase não muda entre os grupos (até 3 pontos). A CNN acha menos nas
imagens de contraste alto: 91,3%, contra 100% nas de contraste baixo.

A desigualdade está nos alarmes falsos. Na ResNet18, uma criança saudável com radiografia escura é acusada em 6,7% dos
casos, e com radiografia clara em 28,9%; na CNN, de 3,3% a 40,0%. Para quem tem a imagem mais clara isso vira mais
exame repetido, mais radiação e mais antibiótico sem necessidade.

O impacto desigual fica abaixo de 0,8 e reprovaria na "regra dos 80%", mas aqui ele vem da prevalência diferente
entre os grupos. Os grupos são pequenos (de 11 a 161 normais) e os intervalos, largos; a diferença de FPR por brilho é
a mais firme.

## Mitigação: limiar por grupo

Cada faixa ganhou o próprio limiar, escolhido na validação com a mesma regra da Parte 2 (maior limiar que acha 95% das
pneumonias). É um pós-processamento no estilo de Hardt et al. (2016).

| Modelo | Grupo | Dif. FPR antes → depois | Acurácia | Pneumonias perdidas | Normais acusados |
|---|---|---|---|---|---|
| CNN do zero | brilho | 0,367 → **0,189** | 92,0% → 92,0% | 9 → 8 | 41 → 42 |
| ResNet18 | brilho | 0,222 → **0,124** | 92,0% → **93,1%** | 6 → 9 | 44 → **34** |
| CNN do zero | contraste | 0,136 → 0,111 | 92,0% → 90,2% | 9 → 14 | 41 → 47 |
| ResNet18 | contraste | 0,221 → 0,183 | 92,0% → 90,7% | 6 → 6 | 44 → 52 |

Por brilho funcionou: a diferença de alarmes falsos caiu quase pela metade, e a ResNet18 ainda baixou o total de 44
para 34, ao custo de 3 pneumonias perdidas a mais. Por contraste as diferenças caíram, mas os modelos erraram mais no
geral. A faixa de contraste baixo tem só 5 normais na validação, e o limiar dela virou quase um chute. Aqui o limiar
por grupo é aceitável porque o atributo sai da própria imagem; com sexo ou etnia, pediria discussão legal e clínica.

## Práticas propostas

| Prática | Para quê |
|---|---|
| Coletar idade, sexo, aparelho e hospital junto com a imagem | Medir fairness de verdade |
| Validar em outro hospital e em adultos antes de qualquer uso | O dataset é de um centro só, com crianças |
| Equalizar o histograma e aumentar mais o brilho e o contraste no treino | Diminuir o atalho pelo aparelho |
| Publicar as métricas por grupo junto com as gerais (*model card*) | Quem usa sabe onde o modelo erra mais |
| Limiar por grupo só com validação grande em cada grupo | Evitar o que aconteceu no contraste |
| Médico sempre revisa; monitorar alarmes falsos por grupo no uso | O modelo faz triagem, não diagnóstico |

> Referências: Kermany et al., *Cell*, 2018 (dataset original); Yang et al., MedMNIST v2, *Scientific Data*, 2023;
> Hardt, Price e Srebro, *Equality of Opportunity in Supervised Learning*, NeurIPS 2016.
