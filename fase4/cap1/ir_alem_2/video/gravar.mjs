// Grava a demonstração do app (versão web do Expo) num Chrome headless com tela de celular.
// Saída: quadros/NNNNN.jpg + quadros/lista.txt (duração de cada quadro) + legendas.json
// Uso: node gravar.mjs   (Flask na porta 5000 e o app compilado na 8081 já rodando)
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PASTA = path.resolve('quadros');
const ARQUIVO_UPLOAD = path.resolve('../../parte2/app/static/exemplos/pneumonia_3.png');
rmSync(PASTA, { recursive: true, force: true });
mkdirSync(PASTA);
// Perfil próprio e porta 0: o Chrome escolhe uma porta livre e grava em DevToolsActivePort.
// Assim o script nunca se conecta a outro Chrome aberto na máquina.
const perfil = path.resolve('perfil-chrome');
rmSync(perfil, { recursive: true, force: true });
const chrome = spawn(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${perfil}`,
  '--no-first-run', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
let alvo;
for (let i = 0; i < 80 && !alvo; i++) {
  try {
    const porta = readFileSync(path.join(perfil, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
    alvo = (await (await fetch(`http://127.0.0.1:${porta}/json/list`)).json()).find((t) => t.type === 'page');
  } catch { await esperar(250); }
}
if (!alvo) throw new Error('Chrome headless não abriu');
const ws = new WebSocket(alvo.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r));
let id = 0;
const pendentes = new Map();
const ouvintes = [];
ws.addEventListener('message', (e) => {
  const msg = JSON.parse(e.data);
  if (msg.id && pendentes.has(msg.id)) { pendentes.get(msg.id)(msg); pendentes.delete(msg.id); }
  else if (msg.method) ouvintes.forEach((f) => f(msg));
});
const cdp = (method, params = {}) => new Promise((resolve, reject) => {
  if (process.env.DEPURAR) console.log('cdp', method);
  const n = ++id;
  pendentes.set(n, (m) => (m.error ? reject(new Error(`${method}: ${m.error.message}`)) : resolve(m.result)));
  ws.send(JSON.stringify({ id: n, method, params }));
});

await cdp('Page.enable');
await cdp('DOM.enable');
await cdp('Runtime.enable');
await cdp('Log.enable');
ouvintes.push((m) => {
  if (m.method === 'Runtime.exceptionThrown') console.log('ERRO JS:', m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') console.log('console.error:', m.params.args.map((a) => a.value ?? a.description).join(' '));
  if (m.method === 'Log.entryAdded' && m.params.entry.level === 'error') console.log('LOG:', m.params.entry.text);
});
await cdp('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
await cdp('Page.setInterceptFileChooserDialog', { enabled: true });
ouvintes.push(async (m) => {          // a galeria no navegador é um <input type=file>: entrega o arquivo de teste
  if (m.method === 'Page.fileChooserOpened') {
    await cdp('DOM.setFileInputFiles', { files: [ARQUIVO_UPLOAD], backendNodeId: m.params.backendNodeId });
  }
});

// ---------- captura contínua dos quadros ----------
// (começa só depois que o app carrega: no about:blank a captura de tela fica travada)
let inicio = Date.now();
const segundos = () => (Date.now() - inicio) / 1000;
const quadros = [];
let gravando = true;
let captura;
const comecarCaptura = () => { inicio = Date.now(); captura = (async () => {
  while (gravando) {
    const t = segundos();
    const { data } = await cdp('Page.captureScreenshot', { format: 'jpeg', quality: 85 });
    const nome = `${String(quadros.length).padStart(5, '0')}.jpg`;
    writeFileSync(path.join(PASTA, nome), Buffer.from(data, 'base64'));
    quadros.push({ nome, t });
    await esperar(60);
  }
})(); };

const legendas = [];
let legendaAtual = null;
function legenda(texto) {
  if (legendaAtual) legendaAtual.fim = segundos();
  legendaAtual = { inicio: segundos(), fim: null, texto };
  legendas.push(legendaAtual);
}

// ---------- ações na tela ----------
// O Pressable do React Native Web responde ao evento "click"; antes do clique aparece um círculo de toque
// na tela, para o vídeo mostrar onde o usuário tocou.
const avaliar = async (js) => (await cdp('Runtime.evaluate', { expression: js, returnByValue: true, userGesture: true })).result.value;
const porRotulo = (rotulo) => `document.querySelector('[aria-label="${rotulo}"]')`;
const porTexto = (texto) => `[...document.querySelectorAll('[role="button"]')].find(b => b.textContent.trim() === '${texto}')`;

async function tocar(seletor) {
  const ok = await avaliar(`(() => { const e = ${seletor}; if (!e) return false;
    e.scrollIntoView({block: 'nearest', inline: 'nearest'}); const r = e.getBoundingClientRect();
    const c = document.createElement('div');
    c.style.cssText = 'position:fixed;z-index:9999;width:44px;height:44px;border-radius:50%;pointer-events:none;' +
      'background:rgba(255,255,255,.45);border:2px solid #fff;transition:transform .5s,opacity .5s;' +
      'left:' + (r.x + r.width / 2 - 22) + 'px;top:' + (r.y + r.height / 2 - 22) + 'px';
    document.body.appendChild(c);
    setTimeout(() => { c.style.transform = 'scale(1.8)'; c.style.opacity = '0'; }, 350);
    setTimeout(() => c.remove(), 900);
    return true; })()`);
  if (!ok) throw new Error('elemento não encontrado: ' + seletor);
  await esperar(400);
  await avaliar(`${seletor}.click()`);
}
async function rolar(pixels, passos = 25) {
  // a ScrollView do React Native vira uma <div> com rolagem; rola aos poucos para o vídeo ficar suave
  for (let i = 0; i < passos; i++) {
    await avaliar(`(() => { const s = [...document.querySelectorAll('div')].find(d => d.scrollHeight > d.clientHeight + 5 &&
      getComputedStyle(d).overflowY !== 'visible'); if (s) s.scrollBy(0, ${pixels / passos}); })()`);
    await esperar(40);
  }
}
async function esperarTexto(texto, limite = 30000) {
  const fim = Date.now() + limite;
  while (Date.now() < fim) {
    const r = await cdp('Runtime.evaluate', { expression: `document.body.innerText.includes(${JSON.stringify(texto)})`, returnByValue: true });
    if (r.result.value) return;
    await esperar(200);
  }
  throw new Error('não apareceu: ' + texto);
}

async function analisarExemplo(nome, legendaEscolha) {
  legenda(legendaEscolha);
  await tocar(porRotulo(`Exemplo ${nome}`));
  await esperar(1800);
  legenda('Toca em "Analisar": o app envia a imagem para a API Flask (POST /api/analisar)');
  await rolar(260);
  await esperar(800);
  await tocar(porTexto('Analisar'));
  await esperarTexto('3. Resultado');
  await esperar(600);
  legenda('As duas CNNs respondem: categoria Normal ou Pneumonia, probabilidade e limiar de cada uma');
  await rolar(520, 35);
  await esperar(4500);
  legenda('Mapa de calor da ResNet18: onde ela viu sinais de pneumonia');
  await rolar(380, 30);
  await esperar(4000);
  await rolar(-2000, 30);
  await esperar(800);
}

try {
  await cdp('Page.navigate', { url: 'http://127.0.0.1:8093/' });
  await esperarTexto('normal_1');
  comecarCaptura();
  await esperar(500);
  legenda('CardioIA Mobile: app em React Native (Expo) ligado ao backend Flask com as CNNs da Fase 4');
  await esperar(5000);
  legenda('Os exemplos vêm do conjunto de teste, pela API (GET /api/exemplos)');
  await esperar(3500);

  await analisarExemplo('pneumonia_2.png', 'Escolhe um raio-X de teste com pneumonia');
  await analisarExemplo('normal_2.png', 'Agora um raio-X de teste normal');

  legenda('Também dá para enviar uma foto da galeria do celular');
  await tocar(porTexto('Escolher da galeria'));
  await esperarTexto('pneumonia_3.png');
  await esperar(2000);
  legenda('Toca em "Analisar" e o resultado chega do mesmo jeito');
  await rolar(260);
  await esperar(600);
  await tocar(porTexto('Analisar'));
  await esperarTexto('3. Resultado');
  await esperar(600);
  await rolar(520, 35);
  await esperar(4000);
  await rolar(600, 30);
  legenda('Protótipo acadêmico: apoio à triagem, não substitui o médico');
  await esperar(4500);
} finally {
  if (legendaAtual) legendaAtual.fim = segundos();
  gravando = false;
  await captura;
  if (!quadros.length) { chrome.kill(); throw new Error('nenhum quadro gravado'); }
  // lista do ffmpeg (concat): cada quadro dura até o próximo
  const linhas = quadros.map((q, i) => `file '${q.nome}'\nduration ${((quadros[i + 1]?.t ?? q.t + 0.1) - q.t).toFixed(3)}`);
  writeFileSync(path.join(PASTA, 'lista.txt'), linhas.join('\n') + `\nfile '${quadros.at(-1).nome}'\n`);
  writeFileSync('legendas.json', JSON.stringify(legendas, null, 1));
  console.log(`quadros: ${quadros.length} | duração: ${segundos().toFixed(1)} s`);
  ws.close();
  spawn('taskkill', ['/PID', String(chrome.pid), '/T', '/F'], { stdio: 'ignore' });   // fecha o Chrome e os filhos
}
