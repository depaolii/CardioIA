"""
CardioIA - Ir Além 1: cliente REST + monitor de risco + e-mail automático.

Fluxo de cada ciclo (1 leitura a cada 5 s no tempo simulado):
  1. O "wearable" envia a leitura para a API      -> POST /api/leituras
  2. O monitor consulta o histórico do paciente     -> GET  /api/leituras
  3. Verifica os riscos (risco.py)
  4. Se houver risco médio/alto, dispara o e-mail (email_alerta.py) e registra -> POST /api/alertas
  5. No fim, consulta os alertas registrados        -> GET  /api/alertas

Para não lotar a caixa de e-mail, o mesmo tipo de risco só gera novo e-mail depois de 10 minutos
(tempo simulado), a não ser que a gravidade aumente.

Rodar (com a API no ar):  python cliente.py
"""
import random
import time
from datetime import datetime, timedelta

import requests

from email_alerta import enviar_alerta
from risco import gravidade_maxima, verificar_risco

API = "http://127.0.0.1:5000/api"
PACIENTE = "p01"
INTERVALO = timedelta(seconds=5)       # intervalo entre leituras (tempo simulado)
ESPERA_ENTRE_EMAILS = timedelta(minutes=10)
ORDEM = {"baixa": 1, "media": 2, "alta": 3}


def gerar_cenario():
    """Leituras simuladas: repouso, taquicardia, febre e, por fim, paciente parado com bradicardia."""
    fases = [
        ("repouso", 12, lambda: dict(bpm=random.randint(65, 85), temp=round(random.uniform(36.2, 36.9), 1),
                                     movimento=round(random.uniform(0.2, 0.8), 2))),
        ("taquicardia", 6, lambda: dict(bpm=random.randint(128, 158), temp=round(random.uniform(36.6, 37.2), 1),
                                        movimento=round(random.uniform(0.6, 1.2), 2))),
        ("recuperação", 6, lambda: dict(bpm=random.randint(80, 95), temp=round(random.uniform(36.8, 37.4), 1),
                                        movimento=round(random.uniform(0.2, 0.6), 2))),
        ("febre", 6, lambda: dict(bpm=random.randint(90, 105), temp=round(random.uniform(38.2, 39.3), 1),
                                  movimento=round(random.uniform(0.1, 0.4), 2))),
        ("desmaio", 8, lambda: dict(bpm=random.randint(38, 47), temp=round(random.uniform(36.0, 36.5), 1),
                                    movimento=0.0)),
    ]
    for nome, qtd, gerar in fases:
        for _ in range(qtd):
            yield nome, dict(gerar(), umid=random.randint(45, 60))


def main():
    random.seed(7)  # cenário reproduzível
    sessao = requests.Session()
    resposta = sessao.get(f"{API}/saude", timeout=5)
    resposta.raise_for_status()
    print(f"API no ar: {resposta.json()}\n")

    relogio = datetime.now().replace(microsecond=0)
    ultimo_email = {}  # tipo de risco -> (horário, gravidade)

    for fase, leitura in gerar_cenario():
        relogio += INTERVALO
        leitura.update(paciente=PACIENTE, ts=relogio.isoformat())

        # 1) envia a leitura
        r = sessao.post(f"{API}/leituras", json=leitura, timeout=5)
        r.raise_for_status()

        # 2) consulta o histórico (as anteriores + a atual, que é a última da lista)
        historico = sessao.get(f"{API}/leituras", params={"paciente": PACIENTE, "limite": 10}, timeout=5).json()
        atual, anteriores = historico[-1], historico[:-1]

        # 3) verifica os riscos
        riscos = verificar_risco(atual, anteriores)
        gravidade = gravidade_maxima(riscos)
        status = ", ".join(f"{x['tipo']}({x['gravidade']})" for x in riscos) or "normal"
        print(f"[{fase:11}] {relogio:%H:%M:%S}  {atual['bpm']:3d} bpm  {atual['temp']:.1f} °C  "
              f"mov {atual['movimento']:.2f}  ->  {status}")

        # 4) e-mail para risco médio/alto, respeitando o intervalo mínimo por tipo
        if gravidade in ("media", "alta"):
            novos = []
            for risco in riscos:
                anterior = ultimo_email.get(risco["tipo"])
                if (anterior is None or relogio - anterior[0] >= ESPERA_ENTRE_EMAILS
                        or ORDEM[risco["gravidade"]] > ORDEM[anterior[1]]):
                    novos.append(risco)
            if novos:
                resultado = enviar_alerta(PACIENTE, riscos, atual, gravidade)
                for risco in novos:
                    ultimo_email[risco["tipo"]] = (relogio, risco["gravidade"])
                sessao.post(f"{API}/alertas", json={
                    "paciente": PACIENTE, "ts": atual["ts"], "gravidade": gravidade, "email_enviado": True,
                    "descricao": "; ".join(x["mensagem"] for x in riscos)}, timeout=5).raise_for_status()
                print(f"    >>> ALERTA {gravidade.upper()}: {resultado}")
        time.sleep(0.05)

    # 5) resumo pela API
    alertas = sessao.get(f"{API}/alertas", params={"paciente": PACIENTE}, timeout=5).json()
    print(f"\nAlertas registrados na API: {len(alertas)}")
    for a in alertas:
        print(f"  #{a['id']} {a['ts']} [{a['gravidade']}] {a['descricao']}")


if __name__ == "__main__":
    main()
