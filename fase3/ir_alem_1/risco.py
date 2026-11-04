"""
CardioIA - Ir Além 1: lógica de verificação de risco.

Recebe a leitura atual e as leituras anteriores do mesmo paciente e devolve a lista
de riscos encontrados. Fica num módulo separado para poder ser testada sozinha.
"""

# Limites clínicos (os mesmos usados no ESP32 e no Node-RED)
BPM_TAQUICARDIA = 120      # acima disso: taquicardia
BPM_BRADICARDIA = 50       # abaixo disso: bradicardia
TEMP_FEBRE = 38.0          # °C
TEMP_HIPOTERMIA = 35.0     # °C
MOVIMENTO_MINIMO = 0.05    # aceleração (g) abaixo disso = paciente parado
LEITURAS_SEM_MOVIMENTO = 6  # 6 leituras seguidas (~30 s a 1 leitura/5 s) sem se mexer


def verificar_risco(leitura, historico=()):
    """
    leitura: dict com bpm, temp e movimento.
    historico: leituras anteriores do paciente (mais recente por último).
    Retorna uma lista de dicts {"tipo", "gravidade", "mensagem"}. Lista vazia = sem risco.
    """
    riscos = []
    bpm = leitura.get("bpm", 0)
    temp = leitura.get("temp", 36.5)

    if bpm > BPM_TAQUICARDIA:
        # Taquicardia sustentada (3 leituras seguidas) é mais grave que um pico isolado
        ultimas = [l.get("bpm", 0) for l in list(historico)[-2:]] + [bpm]
        sustentada = len(ultimas) == 3 and all(b > BPM_TAQUICARDIA for b in ultimas)
        riscos.append({
            "tipo": "taquicardia",
            "gravidade": "alta" if sustentada or bpm > 150 else "media",
            "mensagem": f"Frequência cardíaca de {bpm} bpm" + (" (sustentada)" if sustentada else ""),
        })
    elif 0 < bpm < BPM_BRADICARDIA:
        riscos.append({"tipo": "bradicardia", "gravidade": "media",
                       "mensagem": f"Frequência cardíaca baixa: {bpm} bpm"})

    if temp >= TEMP_FEBRE:
        riscos.append({"tipo": "febre", "gravidade": "alta" if temp >= 39 else "media",
                       "mensagem": f"Temperatura de {temp:.1f} °C"})
    elif temp < TEMP_HIPOTERMIA:
        riscos.append({"tipo": "hipotermia", "gravidade": "alta",
                       "mensagem": f"Temperatura de {temp:.1f} °C"})

    # Ausência de movimento: olha a leitura atual + as anteriores
    janela = list(historico)[-(LEITURAS_SEM_MOVIMENTO - 1):] + [leitura]
    parado = len(janela) == LEITURAS_SEM_MOVIMENTO and all(
        l.get("movimento", 1) < MOVIMENTO_MINIMO for l in janela)
    if parado:
        # Parado + coração fora do normal pode indicar desmaio; parado com coração normal pode ser sono
        alterado = bpm == 0 or bpm < BPM_BRADICARDIA or bpm > BPM_TAQUICARDIA
        riscos.append({
            "tipo": "sem_movimento",
            "gravidade": "alta" if alterado else "baixa",
            "mensagem": f"Sem movimento há {LEITURAS_SEM_MOVIMENTO} leituras"
                        + (" com frequência cardíaca alterada (possível desmaio)" if alterado else " (pode estar dormindo)"),
        })
    return riscos


def gravidade_maxima(riscos):
    """Maior gravidade da lista: 'alta' > 'media' > 'baixa' > None."""
    ordem = {"baixa": 1, "media": 2, "alta": 3}
    return max((r["gravidade"] for r in riscos), key=ordem.get, default=None)


if __name__ == "__main__":
    # Testes rápidos da lógica: python risco.py
    normal = {"bpm": 75, "temp": 36.6, "movimento": 0.4}
    assert verificar_risco(normal) == []
    assert verificar_risco({"bpm": 135, "temp": 36.6, "movimento": 0.5})[0]["tipo"] == "taquicardia"
    assert verificar_risco({"bpm": 80, "temp": 38.4, "movimento": 0.5})[0]["tipo"] == "febre"
    parado = [{"bpm": 45, "temp": 36.0, "movimento": 0.0}] * 5
    r = verificar_risco({"bpm": 45, "temp": 36.0, "movimento": 0.0}, parado)
    assert {x["tipo"] for x in r} == {"bradicardia", "sem_movimento"} and gravidade_maxima(r) == "alta"
    print("Testes da lógica de risco: ok")
