"""
CardioIA - Ir Além 1: automação de e-mail de alerta (RPA).

Dois modos:
  - Simulação (padrão): monta o e-mail completo e salva como .eml na pasta caixa_saida/
    (abre no Outlook/Thunderbird). Nada sai do computador.
  - Envio real: se as variáveis de ambiente abaixo existirem, envia por SMTP com TLS.
        SMTP_HOST=smtp.gmail.com  SMTP_PORTA=587  SMTP_USUARIO=...  SMTP_SENHA=<senha de app>
        EMAIL_DESTINO=equipe@hospital.com
    As credenciais ficam só no ambiente, nunca no código.
"""
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

PASTA_SAIDA = Path(__file__).with_name("caixa_saida")
REMETENTE_PADRAO = "cardioia-monitor@exemplo.com"
DESTINO_PADRAO = "plantao-cardiologia@exemplo.com"


def montar_email(paciente, riscos, leitura, gravidade):
    msg = EmailMessage()
    msg["From"] = os.getenv("SMTP_USUARIO", REMETENTE_PADRAO)
    msg["To"] = os.getenv("EMAIL_DESTINO", DESTINO_PADRAO)
    msg["Subject"] = f"[CardioIA] Alerta {gravidade.upper()} - paciente {paciente}"
    linhas = "\n".join(f"  - {r['tipo']} ({r['gravidade']}): {r['mensagem']}" for r in riscos)
    msg.set_content(
        f"Alerta automático do CardioIA\n\n"
        f"Paciente: {paciente}\n"
        f"Horário da leitura: {leitura.get('ts', datetime.now().isoformat(timespec='seconds'))}\n"
        f"Sinais: {leitura.get('bpm')} bpm | {leitura.get('temp')} °C | movimento {leitura.get('movimento')} g\n\n"
        f"Riscos detectados:\n{linhas}\n\n"
        f"Ação sugerida: entrar em contato com o paciente e avaliar a necessidade de atendimento.\n"
        f"Mensagem gerada automaticamente; não substitui avaliação médica.\n"
    )
    return msg


def enviar_alerta(paciente, riscos, leitura, gravidade):
    """Envia (ou simula) o e-mail. Retorna uma descrição do que foi feito."""
    msg = montar_email(paciente, riscos, leitura, gravidade)
    host = os.getenv("SMTP_HOST")
    if host:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORTA", "587")), timeout=15) as smtp:
            smtp.starttls()
            smtp.login(os.environ["SMTP_USUARIO"], os.environ["SMTP_SENHA"])
            smtp.send_message(msg)
        return f"e-mail enviado para {msg['To']}"

    PASTA_SAIDA.mkdir(exist_ok=True)
    nome = f"{datetime.now():%Y%m%d_%H%M%S_%f}_{paciente}_{gravidade}.eml"
    (PASTA_SAIDA / nome).write_bytes(bytes(msg))
    return f"e-mail simulado salvo em caixa_saida/{nome}"
