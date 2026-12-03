# Ir Além 2: integração com aplicativo mobile

**Aluno:** Marcello De Paoli Sobrinho, RM 567562

App em **React Native (Expo)** que envia uma radiografia de tórax para o backend **Flask** da Parte 2 e mostra a
categoria dada por cada CNN: **Normal** ou **Pneumonia**.

| Arquivo | O que é |
|---|---|
| [`mobile/App.js`](mobile/App.js) | O app: escolher da galeria ou um exemplo, enviar e mostrar o resultado |
| [`mobile/`](mobile/) | Projeto Expo (`package.json`, `app.json`, ícones) |
| [`../parte2/app/app.py`](../parte2/app/app.py) | Backend Flask com os modelos treinados, agora também com a API JSON (`/api/...`) |
| [`demo_cardioia_mobile.mp4`](demo_cardioia_mobile.mp4) | Vídeo de 1 min 07 s com a interação no app |
| [`prints/`](prints/) | Telas do app |
| [`video/`](video/) | Scripts que gravaram o vídeo sozinhos (Chrome headless em tela de celular + ffmpeg) |

## Como funciona

```
App React Native (celular ou navegador)
   │  GET  /api/exemplos   → lista das radiografias de exemplo (conjunto de teste)
   │  POST /api/analisar   → envia a foto (multipart) ou o nome do exemplo
   ▼
Backend Flask (parte2/app)  →  CNN do zero + ResNet18 com ajuste fino  →  JSON
   { conclusao, modelos: [{nome, classe, prob_pneumonia, limiar, acuracia}], mapa (PNG em base64) }
```

A API usa a mesma função do site da Parte 2 (`montar_resultado`), então o app e o site dão sempre o mesmo resultado.
Ela recusa arquivo que não é PNG ou JPG, arquivo acima de 5 MB e nome de exemplo fora da lista, sempre com uma
mensagem em JSON. A API libera outra origem (CORS) porque o app roda fora do Flask. Isso é seguro aqui porque a API
não tem login nem cookie e não grava nada.

**Telas**

| Início | Resultado: pneumonia | Mapa de calor | Resultado: normal |
|---|---|---|---|
| ![Início](prints/mobile_inicio.png) | ![Pneumonia](prints/mobile_pneumonia.png) | ![Mapa](prints/mobile_mapa.png) | ![Normal](prints/mobile_normal.png) |

Cada modelo aparece com:
- uma etiqueta da **categoria** (vermelha para Pneumonia, verde para Normal);
- a barra de probabilidade, com o limiar marcado;
- a acurácia no teste.

A conclusão no topo junta os dois modelos: verde se os dois dizem normal, vermelho se os dois dizem pneumonia,
amarelo se discordam (revisão prioritária).

## Como rodar

1. **Backend**, com a rede liberada para o celular:

```bash
cd ../parte2/app
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
CARDIOIA_HOST=0.0.0.0 python app.py      # no PowerShell: $env:CARDIOIA_HOST="0.0.0.0"; python app.py
```

2. **App** (Node 20 ou mais novo):

```bash
cd mobile
npm install
npx expo start          # celular: abrir o app Expo Go e ler o QR code
npx expo start --web    # ou no navegador
```

3. No celular, troque o campo **Servidor** pelo IP do computador na rede Wi-Fi, por exemplo
   `http://192.168.0.10:5000`. Outra opção é criar o arquivo `mobile/.env.local` (fica fora do Git) com `EXPO_PUBLIC_API_URL=http://SEU_IP:5000`.

## Testes

Os testes da API estão junto com os do site, em `../parte2/app/test_app.py` (`python -m pytest -v`, 16 testes). Eles
cobrem:
- a lista de exemplos;
- a análise de um exemplo e de um arquivo enviado;
- a recusa de arquivo que não é imagem e de exemplo fora da lista, com resposta em JSON;
- o CORS liberado só na API.

O fluxo do app foi testado de ponta a ponta na versão web: dois exemplos e um envio pela galeria, os três com
resposta 200 do Flask. É o que aparece no vídeo.

## Vídeo

O [`demo_cardioia_mobile.mp4`](demo_cardioia_mobile.mp4) foi gravado de forma automática, sem câmera:
`video/gravar.mjs` abre o app num Chrome headless em tamanho de celular (390 × 844), toca nos botões e salva os
quadros, e `video/montar_video.py` junta tudo em MP4 com legendas. O vídeo mostra:
1. a lista de exemplos vindo da API;
2. a análise de uma pneumonia e de um normal;
3. o envio de uma foto pela galeria.

## Limitações

- Testado na versão web do React Native (react-native-web). No celular, pelo Expo Go, não foi testado aqui.
- O backend roda no computador; o celular precisa estar na mesma rede Wi-Fi.
- Sem login: serve para protótipo, não para dados reais de pacientes.
- No exemplo normal o mapa de calor fica vermelho nas bordas, fora do pulmão. O mapa da ResNet18 é aproximado
  (grade 4 × 4) e mostra tendência, não a lesão.
