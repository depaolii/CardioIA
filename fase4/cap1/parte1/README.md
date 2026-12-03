# Parte 1: pré-processamento e organização das imagens

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

| Arquivo | O que é |
|---|---|
| [`preprocessamento.ipynb`](preprocessamento.ipynb) | Notebook (Google Colab) com todo o pipeline, já executado com as saídas |
| `README.md` | Este relatório |

**Como rodar:** abrir o notebook no Google Colab e usar `Ambiente de execução → Executar tudo`. O dataset (75 MB) é
baixado sozinho. Não precisa de GPU.

## Dataset escolhido

**PneumoniaMNIST** (MedMNIST v2, licença CC BY 4.0): 5.856 radiografias de tórax de crianças, rotuladas como
**Normal** ou **Pneumonia**. A origem é o dataset público de Kermany et al. (2018), com rótulos conferidos por médicos.
Usamos a versão de 128 × 128 pixels em tons de cinza.

O enunciado sugere raio-X de tórax, como o NIH Chest X-rays. Escolhemos o PneumoniaMNIST porque:

- tem 75 MB, contra 42 GB do NIH, e roda no Colab gratuito;
- tem duas classes com rótulo conferido, enquanto o NIH tem 14 rótulos extraídos de laudos por texto, com ruído;
- já vem com divisão oficial de teste feita com outros pacientes;
- o raio-X de tórax também mostra a silhueta do coração, então é um exame que faz parte da rotina do cardiologista.

## Etapas do pipeline e justificativas

| # | Etapa | O que foi feito | Justificativa |
|---|---|---|---|
| 1 | Download e leitura | Arquivo `.npz` baixado do Zenodo e lido com NumPy | Fonte oficial, sem cadastro |
| 2 | Exploração | Contagem por classe, exemplos e brilho médio por classe | Entender os dados antes de treinar |
| 3 | Divisão | Treino 4.708, validação 516 e teste 624 imagens | Teste com outros pacientes; resultado honesto |
| 4 | Checagem de vazamento | Comparação por hash (MD5) entre os conjuntos | Achamos 8 imagens do treino repetidas na validação e tiramos da validação. Teste: 0 repetidas |
| 5 | Conversão de formato | `uint8` (0 a 255) para `float32`; cinza para 3 canais na ResNet18; exportação em PNG por pasta | A rede trabalha com números reais; o modelo pré-treinado espera imagem colorida |
| 6 | Redimensionamento | 64 × 64 para a CNN do zero e 128 × 128 para a ResNet18, com interpolação bilinear | Equilíbrio entre detalhe e tempo de treino (64 px treina 4× mais rápido) |
| 7 | Normalização | Divisão por 255 e z-score com média 0,572 e desvio 0,173 **só do treino**; ImageNet na ResNet18 | Treino estável e sem usar informação do teste |
| 8 | Aumento de dados (só treino) | Rotação ±10°, zoom ±10% e brilho ±10% | Simula variações reais de posição e exposição |
| 9 | Desbalanceamento | Pesos de classe: Normal 1,94 e Pneumonia 0,67 | 74% do treino é pneumonia; sem peso, a rede tenderia a chutar sempre "Pneumonia" |
| 10 | Saída | `preprocessado.npz`, `config_preprocessamento.json` e pastas PNG | A Parte 2 e o protótipo usam exatamente os mesmos números |

**Decisão que vale destacar: não espelhar as imagens.** Espelhar é o aumento de dados mais comum em fotos. Em raio-X
de tórax, porém, o coração fica do lado esquerdo. Espelhar criaria uma anatomia invertida (dextrocardia), que quase não
existe na vida real, e a rede aprenderia com exemplos falsos.

## Números do dataset

| Conjunto | Normal | Pneumonia | Total | % Pneumonia |
|---|---|---|---|---|
| Treino | 1.214 | 3.494 | 4.708 | 74,2% |
| Validação | 135 | 381 | 516 | 73,8% |
| Teste | 234 | 390 | 624 | 62,5% |

O teste tem proporção diferente do treino. Por isso, na Parte 2, a acurácia no teste é menor que na validação, e as
métricas por classe (precisão, recall, F1) importam mais que a acurácia.

## Limitações

- Radiografias só de crianças, de um único centro na China: o modelo não deve ser usado em adultos sem novo treino.
- Resolução baixa (128 px) perde detalhes finos.
- Só duas classes: o dataset não separa pneumonia viral de bacteriana nem traz outras doenças.
- Não há dados de sexo, idade ou etnia, então não é possível medir viés entre grupos.
