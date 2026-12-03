"""Protótipo web do Assistente Cardiológico Virtual (CardioIA, Fase 4).

Como rodar (na pasta app/):
    pip install -r requirements.txt
    python app.py            -> abre em http://127.0.0.1:5000

O usuário envia uma radiografia de tórax (ou escolhe um exemplo) e vê o resultado dos dois modelos da Parte 2,
se eles concordam e o mapa de calor de onde a ResNet18 olhou.
"""
import base64
import io
import os
from pathlib import Path

import numpy as np
from flask import Flask, abort, jsonify, render_template, request, url_for
from matplotlib import colormaps
from PIL import Image, UnidentifiedImageError

from modelos import Assistente

PASTA_EXEMPLOS = Path(__file__).resolve().parent / 'static' / 'exemplos'
EXTENSOES = {'.png', '.jpg', '.jpeg'}

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # recusa arquivos acima de 5 MB
assistente = Assistente()


def listar_exemplos():
    return sorted(p.name for p in PASTA_EXEMPLOS.glob('*.png'))


def imagem_para_html(matriz_rgb_ou_cinza, tamanho=320):
    """Converte a imagem em texto base64 para mostrar no <img> sem salvar arquivo."""
    foto = Image.fromarray(matriz_rgb_ou_cinza).resize((tamanho, tamanho), Image.BILINEAR)
    buffer = io.BytesIO()
    foto.save(buffer, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()


def sobrepor_mapa(img128, cam):
    """Radiografia em cinza com o mapa de calor por cima (40% de opacidade)."""
    cinza = np.stack([img128] * 3, axis=-1).astype(np.float32)
    cores = colormaps['jet'](cam)[..., :3] * 255
    return (0.6 * cinza + 0.4 * cores).astype(np.uint8)


def montar_resultado(img128, nome):
    p_cnn, p_tl, cam = assistente.analisar(img128)
    limiares = assistente.limiares
    pneumonia_cnn = p_cnn >= limiares['cnn_simples']
    pneumonia_tl = p_tl >= limiares['resnet18_ajuste_fino']

    if pneumonia_cnn and pneumonia_tl:
        conclusao = ('alerta', 'Sinais compatíveis com pneumonia',
                     'Os dois modelos apontam pneumonia. Encaminhar para avaliação médica com prioridade.')
    elif not pneumonia_cnn and not pneumonia_tl:
        conclusao = ('ok', 'Sem sinais de pneumonia',
                     'Os dois modelos classificaram a radiografia como normal.')
    else:
        conclusao = ('duvida', 'Resultado incerto: revisão prioritária',
                     'Os modelos discordam. O exame deve ser revisado por um médico antes de qualquer conclusão.')

    def modelo(nome_modelo, p, chave):
        return {'nome': nome_modelo, 'classe': 'Pneumonia' if p >= limiares[chave] else 'Normal',
                'prob_pneumonia': round(100 * p), 'limiar': round(100 * limiares[chave]),
                'recall': round(100 * assistente.metricas[chave]['recall']),
                'acuracia': round(100 * assistente.metricas[chave]['acuracia'])}

    return {
        'nome': nome,
        'original': imagem_para_html(img128),
        'mapa': imagem_para_html(sobrepor_mapa(img128, cam)),
        'conclusao': conclusao,
        'modelos': [modelo('CNN simples (do zero)', p_cnn, 'cnn_simples'),
                    modelo('ResNet18 (ajuste fino)', p_tl, 'resnet18_ajuste_fino')],
    }


def ler_imagem(exemplos):
    """Lê a radiografia do pedido: o arquivo enviado ou um exemplo da lista (campo `exemplo`)."""
    nome = request.values.get('exemplo', '')
    if request.method == 'POST' and not nome:
        arquivo = request.files.get('imagem')
        if not arquivo or not arquivo.filename:
            raise ValueError('Escolha uma imagem antes de clicar em Analisar.')
        if Path(arquivo.filename).suffix.lower() not in EXTENSOES:
            raise ValueError('Envie uma imagem PNG ou JPG.')
        return Image.open(arquivo.stream), arquivo.filename
    if nome not in exemplos:                  # só aceita nomes da lista (nada de caminho digitado)
        abort(404)
    return Image.open(PASTA_EXEMPLOS / nome), nome


def mensagem_de_erro(erro):
    return str(erro) if isinstance(erro, ValueError) else 'Não consegui abrir esse arquivo como imagem.'


@app.route('/')
def inicio():
    return render_template('index.html', exemplos=listar_exemplos(), resultado=None, erro=None)


@app.route('/analisar', methods=['GET', 'POST'])
def analisar():
    exemplos = listar_exemplos()
    try:
        foto, nome = ler_imagem(exemplos)
        resultado = montar_resultado(assistente.preparar_imagem(foto), nome)
        return render_template('index.html', exemplos=exemplos, resultado=resultado, erro=None)
    except (ValueError, UnidentifiedImageError) as erro:
        return render_template('index.html', exemplos=exemplos, resultado=None, erro=mensagem_de_erro(erro)), 400


# ---------- API JSON (usada pelo app mobile do Ir Além 2) ----------

@app.route('/api/exemplos')
def api_exemplos():
    return jsonify([{'nome': nome, 'url': url_for('static', filename=f'exemplos/{nome}', _external=True)}
                    for nome in listar_exemplos()])


@app.route('/api/analisar', methods=['POST'])
def api_analisar():
    try:
        foto, nome = ler_imagem(listar_exemplos())
        resultado = montar_resultado(assistente.preparar_imagem(foto), nome)
    except (ValueError, UnidentifiedImageError) as erro:
        return jsonify(erro=mensagem_de_erro(erro)), 400
    tipo, titulo, texto = resultado['conclusao']
    resultado['conclusao'] = {'tipo': tipo, 'titulo': titulo, 'texto': texto}
    return jsonify(resultado)


@app.errorhandler(404)
@app.errorhandler(413)
def erro_http(erro):
    if request.path.startswith('/api/'):
        texto = 'Imagem acima de 5 MB.' if erro.code == 413 else 'Exemplo não encontrado.'
        return jsonify(erro=texto), erro.code
    return erro


@app.after_request
def liberar_app_mobile(resposta):
    """O app mobile roda em outra origem (Expo); a API não usa cookie nem login, então pode liberar."""
    if request.path.startswith('/api/'):
        resposta.headers['Access-Control-Allow-Origin'] = '*'
    return resposta


if __name__ == '__main__':
    # Para o celular acessar pela rede Wi-Fi: CARDIOIA_HOST=0.0.0.0 python app.py
    app.run(host=os.environ.get('CARDIOIA_HOST', '127.0.0.1'), port=5000, debug=False)
