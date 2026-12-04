# Ir Além 2: integração com aplicativo mobile

**Alunos:** Marcello De Paoli Sobrinho (RM 567562) e Victor Henrique de Almeida (RM 567469)

App em React Native (Expo) que envia uma radiografia de tórax ao backend Flask da Parte 2 e mostra a categoria de cada
CNN: Normal ou Pneumonia.

| Arquivo | O que é |
|---|---|
| [`mobile/App.js`](mobile/App.js) | O app: escolher da galeria ou um exemplo, enviar e mostrar o resultado |
| [`mobile/`](mobile/) | Projeto Expo (`package.json`, `app.json`, ícones) |
| [`../parte2/app/app.py`](../parte2/app/app.py) | Backend Flask com os modelos treinados e a API JSON |
| [`demo_cardioia_mobile.mp4`](demo_cardioia_mobile.mp4) | Vídeo de 45 s com a interação no app |
| [`prints/`](prints/) | Telas do app |
| [`video/`](video/) | Scripts que gravaram o vídeo (Chrome headless em tela de celular e ffmpeg) |

## Como funciona

```
App React Native (celular ou navegador)
   │  GET  /api/exemplos   → radiografias de exemplo do teste
   │  POST /api/analisar   → foto enviada (multipart) ou nome do exemplo
   ▼
Flask (parte2/app) → CNN do zero + ResNet18 com ajuste fino → JSON
   { conclusao, modelos: [{nome, classe, prob_pneumonia, limiar, acuracia}], mapa (PNG em base64) }
```

A API chama a mesma função do site da Parte 2 (`montar_resultado`), então app e site dão sempre o mesmo resultado. Ela
recusa arquivo que não seja PNG ou JPG, arquivo acima de 5 MB e nome de exemplo fora da lista, com a mensagem em JSON.
O CORS fica liberado só nas rotas `/api/`, porque o app roda em outra origem; a API não tem login, cookie nem grava
dados.

| Início | Resultado: pneumonia | Mapa de calor | Resultado: normal |
|---|---|---|---|
| ![Início](prints/mobile_inicio.png) | ![Pneumonia](prints/mobile_pneumonia.png) | ![Mapa](prints/mobile_mapa.png) | ![Normal](prints/mobile_normal.png) |

Cada modelo aparece com a categoria numa etiqueta (vermelha para Pneumonia, verde para Normal), a barra de
probabilidade com o limiar marcado e a acurácia no teste. A conclusão no topo junta os dois: verde se os dois dizem
normal, vermelho se os dois dizem pneumonia, amarelo se discordam.

## Como rodar

```bash
# backend, aberto para a rede Wi-Fi
cd ../parte2/app
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
CARDIOIA_HOST=0.0.0.0 python app.py      # PowerShell: $env:CARDIOIA_HOST="0.0.0.0"; python app.py

# app (Node 20 ou mais novo)
cd mobile
npm install
npx expo start          # celular: abrir no Expo Go pelo QR code
npx expo start --web    # ou no navegador
```

No celular, troque o campo "Servidor" pelo IP do computador na rede (ex.: `http://192.168.0.10:5000`) ou crie
`mobile/.env.local` com `EXPO_PUBLIC_API_URL=http://SEU_IP:5000`.

## Testes e vídeo

Os testes da API estão em `../parte2/app/test_app.py`, junto com os do site (16 no total). Eles cobrem a lista de
exemplos, a análise de exemplo e de arquivo enviado, a recusa de arquivo inválido e de exemplo fora da lista, e o CORS
só na API.

O fluxo completo foi testado na versão web do app: dois exemplos e um envio pela galeria, os três com resposta 200 do
Flask. O vídeo mostra esse teste. Foi gravado por script, sem câmera: `video/gravar.mjs` abre o app num Chrome headless
em tela de celular (390 × 844) e toca nos botões, e `video/montar_video.py` junta os quadros em MP4 com legendas.

## Limitações

O app não foi testado num celular de verdade pelo Expo Go, só na versão web (react-native-web). O backend roda no
computador, e o celular precisa estar na mesma rede. Não há login, então não serve para dados reais de pacientes. No
exemplo normal, o mapa de calor fica vermelho nas bordas, fora do pulmão: o mapa da ResNet18 é aproximado.
