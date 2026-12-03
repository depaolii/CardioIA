"""Testes do protótipo web (rodar na pasta app/: python -m pytest -v).

Usam os modelos reais da pasta ../modelos (rápidos e determinísticos na CPU). Na primeira vez o torchvision
precisa dos pesos da ResNet18 do ImageNet; depois ficam no cache e o teste roda sem internet.
"""
import io

import numpy as np
import pytest
from PIL import Image

from app import PASTA_EXEMPLOS, app, assistente


@pytest.fixture()
def cliente():
    app.config['TESTING'] = True
    return app.test_client()


def png_em_memoria(nome_exemplo):
    return io.BytesIO((PASTA_EXEMPLOS / nome_exemplo).read_bytes())


def test_pagina_inicial_lista_os_exemplos(cliente):
    resposta = cliente.get('/')
    assert resposta.status_code == 200
    assert 'pneumonia_1.png' in resposta.get_data(as_text=True)


def test_exemplo_de_pneumonia_mostra_conclusao(cliente):
    resposta = cliente.get('/analisar?exemplo=pneumonia_2.png')
    assert resposta.status_code == 200
    assert 'Sinais compatíveis com pneumonia' in resposta.get_data(as_text=True)


def test_exemplo_normal_mostra_conclusao(cliente):
    resposta = cliente.get('/analisar?exemplo=normal_2.png')
    assert resposta.status_code == 200
    assert 'Sem sinais de pneumonia' in resposta.get_data(as_text=True)


def test_envio_de_png_valido(cliente):
    dados = {'imagem': (png_em_memoria('pneumonia_1.png'), 'meu_raio_x.png')}
    resposta = cliente.post('/analisar', data=dados, content_type='multipart/form-data')
    assert resposta.status_code == 200
    assert 'meu_raio_x.png' in resposta.get_data(as_text=True)


def test_exemplo_fora_da_lista_e_recusado(cliente):
    assert cliente.get('/analisar?exemplo=../app.py').status_code == 404


def test_envio_sem_arquivo_e_recusado(cliente):
    resposta = cliente.post('/analisar', data={}, content_type='multipart/form-data')
    assert resposta.status_code == 400
    assert 'Escolha uma imagem' in resposta.get_data(as_text=True)


def test_extensao_nao_permitida_e_recusada(cliente):
    dados = {'imagem': (io.BytesIO(b'print(1)'), 'script.py')}
    resposta = cliente.post('/analisar', data=dados, content_type='multipart/form-data')
    assert resposta.status_code == 400


def test_arquivo_que_nao_e_imagem_e_recusado(cliente):
    dados = {'imagem': (io.BytesIO(b'isto nao e uma imagem'), 'falso.png')}
    resposta = cliente.post('/analisar', data=dados, content_type='multipart/form-data')
    assert resposta.status_code == 400
    assert 'Não consegui abrir' in resposta.get_data(as_text=True)


def test_analise_devolve_probabilidades_e_mapa_validos():
    img = np.array(Image.open(PASTA_EXEMPLOS / 'normal_2.png'))
    p_cnn, p_tl, mapa = assistente.analisar(img)
    assert 0 <= p_cnn <= 1 and 0 <= p_tl <= 1
    assert mapa.shape == (128, 128)
    assert mapa.min() >= 0 and mapa.max() <= 1
