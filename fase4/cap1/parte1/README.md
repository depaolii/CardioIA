# Parte 1: pré-processamento das imagens

**Alunos:** Marcello De Paoli Sobrinho (RM 567562) e Victor Henrique de Almeida (RM 567469)

O notebook [`preprocessamento.ipynb`](preprocessamento.ipynb) tem o pipeline inteiro, já executado. Para rodar, abra no
Google Colab e use `Executar tudo`: o dataset (75 MB) é baixado sozinho e não precisa de GPU.

## Dataset

Usamos o PneumoniaMNIST (MedMNIST v2, licença CC BY 4.0): 5.856 radiografias de tórax de crianças, rotuladas como Normal
ou Pneumonia, em 128 × 128 pixels e tons de cinza. A origem é o dataset de Kermany et al. (2018), com rótulos dados
por médicos.

O enunciado sugere o NIH Chest X-rays. Trocamos porque o NIH tem 42 GB e não roda no Colab gratuito, e os 14 rótulos
dele foram extraídos dos laudos por texto, com ruído. O PneumoniaMNIST já vem com teste separado por paciente. E o
raio-X de tórax também mostra a silhueta do coração, então faz parte da rotina do cardiologista.

## Etapas do pipeline

| # | Etapa | O que foi feito | Por quê |
|---|---|---|---|
| 1 | Leitura | `.npz` baixado do Zenodo e lido com NumPy | Fonte oficial, sem cadastro |
| 2 | Exploração | Contagem por classe, exemplos e brilho médio por classe | Conhecer os dados antes de treinar |
| 3 | Divisão | Treino 4.708, validação 516, teste 624 (divisão oficial) | O teste é de outros pacientes |
| 4 | Vazamento | Comparação por hash MD5 entre os conjuntos | 8 imagens do treino estavam repetidas na validação e saíram dela; no teste, nenhuma |
| 5 | Formato | `uint8` para `float32`; cinza repetido em 3 canais para a ResNet18; PNGs por pasta | O modelo pré-treinado espera imagem colorida |
| 6 | Tamanho | 64 × 64 para a CNN do zero e 128 × 128 para a ResNet18 (bilinear) | Com 64 px a CNN treina 4× mais rápido |
| 7 | Normalização | z-score com média 0,572 e desvio 0,173 calculados só no treino; ImageNet na ResNet18 | Treino estável, sem usar informação do teste |
| 8 | Aumento de dados (treino) | Rotação ±10°, zoom ±10%, brilho ±10% | Simula variação de posição e exposição |
| 9 | Desbalanceamento | Peso de classe: Normal 1,94, Pneumonia 0,67 | 74% do treino é pneumonia; sem peso a rede tende a dizer sempre "Pneumonia" |
| 10 | Saída | `preprocessado.npz`, `config_preprocessamento.json` e PNGs | A Parte 2 e o protótipo usam os mesmos números |

As imagens não foram espelhadas, que é o aumento mais comum em fotos. No raio-X o coração fica à esquerda, e a imagem
espelhada mostraria uma anatomia que quase não existe (dextrocardia).

| Conjunto | Normal | Pneumonia | Total | % Pneumonia |
|---|---|---|---|---|
| Treino | 1.214 | 3.494 | 4.708 | 74,2% |
| Validação | 135 | 381 | 516 | 73,8% |
| Teste | 234 | 390 | 624 | 62,5% |

Como a proporção do teste é diferente da do treino, precisão, recall e F1 por classe dizem mais que a acurácia.

## Limitações

As radiografias são só de crianças de um centro na China, então o modelo não vale para adultos sem novo treino. A
resolução de 128 px perde detalhes finos. São só duas classes, sem separar pneumonia viral de bacteriana. E o dataset
não traz sexo, idade nem etnia; o [Ir Além 1](../ir_alem_1/) mostra o que dá para medir mesmo assim.
