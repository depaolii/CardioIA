"""Carrega os dois modelos treinados na Parte 2 e analisa uma radiografia.

Mesma lógica do notebook classificacao_cnn.ipynb (seções 3, 4 e 6).
"""
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
from PIL import Image

PASTA_MODELOS = Path(__file__).resolve().parent.parent / 'modelos'


class CNNSimples(nn.Module):
    """Igual à do notebook: 4 blocos convolucionais + média global + camada linear."""

    def __init__(self):
        super().__init__()

        def bloco(entrada, saida, reduzir=True):
            camadas = [nn.Conv2d(entrada, saida, 3, padding=1), nn.BatchNorm2d(saida), nn.ReLU()]
            return nn.Sequential(*camadas, nn.MaxPool2d(2)) if reduzir else nn.Sequential(*camadas)

        self.extrator = nn.Sequential(bloco(1, 16), bloco(16, 32), bloco(32, 64), bloco(64, 64, reduzir=False))
        self.classificador = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.3), nn.Linear(64, 2))

    def forward(self, x):
        return self.classificador(self.extrator(x))


class Assistente:
    """Guarda os modelos carregados e gera o resultado de cada imagem."""

    def __init__(self):
        resumo = json.loads((PASTA_MODELOS / 'resumo.json').read_text(encoding='utf-8'))
        self.media, self.desvio = resumo['media_treino'], resumo['desvio_treino']
        self.metricas = resumo['metricas_teste']
        # limiar de cada modelo escolhido na validação (encontra >= 95% das pneumonias com menos alarmes falsos)
        self.limiares = resumo['limiares']

        self.cnn = CNNSimples()
        self.cnn.load_state_dict(torch.load(PASTA_MODELOS / 'cnn_simples.pt', map_location='cpu'))
        self.cnn.eval()

        # ResNet18 do ImageNet (baixada pelo torchvision na 1ª vez) com o layer4 e a camada final do ajuste fino
        self.resnet = torchvision.models.resnet18(weights=torchvision.models.ResNet18_Weights.IMAGENET1K_V1)
        ajuste = torch.load(PASTA_MODELOS / 'resnet18_ajuste_fino.pt', map_location='cpu')
        ajuste = {k: v.float() if v.is_floating_point() else v for k, v in ajuste.items()}  # salvo em meia precisão
        self.resnet.layer4.load_state_dict({k.removeprefix('layer4.'): v for k, v in ajuste.items() if k.startswith('layer4.')})
        self.cabeca = nn.Linear(512, 2)
        self.cabeca.load_state_dict({k.removeprefix('cabeca.'): v for k, v in ajuste.items() if k.startswith('cabeca.')})
        self.resnet.eval()
        self.cabeca.eval()

        self.imagenet_media = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        self.imagenet_desvio = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)

    @staticmethod
    def preparar_imagem(foto):
        """Qualquer imagem (PIL) -> cinza 128 × 128 uint8, como no dataset."""
        return np.array(foto.convert('L').resize((128, 128), Image.BILINEAR))

    def _entrada_resnet(self, img128):
        x = torch.from_numpy(img128).float().div(255)[None, None].repeat(1, 3, 1, 1)
        return (x - self.imagenet_media) / self.imagenet_desvio

    @torch.no_grad()
    def analisar(self, img128):
        """Retorna as probabilidades de pneumonia dos dois modelos e o mapa de calor (0 a 1, 128 × 128)."""
        img64 = np.array(Image.fromarray(img128).resize((64, 64), Image.BILINEAR))
        entrada_cnn = ((torch.from_numpy(img64).float().div(255) - self.media) / self.desvio)[None, None]
        p_cnn = F.softmax(self.cnn(entrada_cnn), 1)[0, 1].item()

        r = self.resnet
        x = self._entrada_resnet(img128)
        ativacoes = r.layer4(r.layer3(r.layer2(r.layer1(r.maxpool(r.relu(r.bn1(r.conv1(x))))))))
        caracteristicas = ativacoes.mean(dim=(2, 3))            # média global, igual ao avgpool da ResNet
        p_tl = F.softmax(self.cabeca(caracteristicas), 1)[0, 1].item()

        # CAM: regiões que puxaram para "Pneumonia"
        pesos = self.cabeca.weight[1] - self.cabeca.weight[0]
        cam = torch.einsum('c,chw->hw', pesos, ativacoes[0])
        cam = F.interpolate(cam[None, None], size=(128, 128), mode='bilinear', align_corners=False)[0, 0]
        cam = ((cam - cam.min()) / (cam.max() - cam.min() + 1e-8)).numpy()
        return p_cnn, p_tl, cam
