"""
CardioIA - Ir Além 1: API REST de sinais vitais (Flask + SQLite).

Endpoints:
    GET  /api/saude                         -> confere se a API está no ar
    POST /api/leituras                      -> grava uma leitura do wearable
    GET  /api/leituras?paciente=p01&limite=20  -> últimas leituras do paciente (mais antiga primeiro)
    POST /api/alertas                       -> registra um alerta gerado pelo monitor
    GET  /api/alertas?paciente=p01          -> alertas registrados

Rodar:  python servidor_api.py   (fica em http://127.0.0.1:5000)
"""
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import Flask, g, jsonify, request

BANCO = Path(__file__).with_name("cardioia.db")
CAMPOS_OBRIGATORIOS = ("paciente", "bpm", "temp")

app = Flask(__name__)


def banco():
    """Uma conexão SQLite por requisição."""
    if "db" not in g:
        g.db = sqlite3.connect(BANCO)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def fechar_banco(_erro):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def criar_tabelas():
    with sqlite3.connect(BANCO) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS leituras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente TEXT NOT NULL,
                ts TEXT NOT NULL,
                bpm INTEGER NOT NULL,
                temp REAL NOT NULL,
                umid REAL,
                movimento REAL
            );
            CREATE TABLE IF NOT EXISTS alertas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                paciente TEXT NOT NULL,
                ts TEXT NOT NULL,
                gravidade TEXT NOT NULL,
                descricao TEXT NOT NULL,
                email_enviado INTEGER NOT NULL DEFAULT 0
            );
        """)


@app.get("/api/saude")
def saude():
    return jsonify(status="ok", hora=datetime.now().isoformat(timespec="seconds"))


@app.post("/api/leituras")
def criar_leitura():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify(erro="Envie um JSON no corpo da requisição"), 400
    faltando = [c for c in CAMPOS_OBRIGATORIOS if c not in dados]
    if faltando:
        return jsonify(erro=f"Campos obrigatórios faltando: {', '.join(faltando)}"), 400
    try:
        bpm, temp = int(dados["bpm"]), float(dados["temp"])
    except (TypeError, ValueError):
        return jsonify(erro="bpm e temp precisam ser números"), 400
    if not (0 <= bpm <= 300 and 25 <= temp <= 45):
        return jsonify(erro="Valores fora da faixa fisiológica possível"), 422

    ts = dados.get("ts") or datetime.now().isoformat(timespec="seconds")
    cur = banco().execute(
        "INSERT INTO leituras (paciente, ts, bpm, temp, umid, movimento) VALUES (?, ?, ?, ?, ?, ?)",
        (str(dados["paciente"]), ts, bpm, temp, dados.get("umid"), dados.get("movimento")),
    )
    banco().commit()
    return jsonify(id=cur.lastrowid, ts=ts), 201


@app.get("/api/leituras")
def listar_leituras():
    paciente = request.args.get("paciente", "p01")
    limite = min(int(request.args.get("limite", 20)), 500)
    linhas = banco().execute(
        "SELECT * FROM leituras WHERE paciente = ? ORDER BY id DESC LIMIT ?", (paciente, limite)
    ).fetchall()
    return jsonify([dict(l) for l in reversed(linhas)])


@app.post("/api/alertas")
def criar_alerta():
    dados = request.get_json(silent=True) or {}
    if not dados.get("paciente") or not dados.get("descricao"):
        return jsonify(erro="paciente e descricao são obrigatórios"), 400
    cur = banco().execute(
        "INSERT INTO alertas (paciente, ts, gravidade, descricao, email_enviado) VALUES (?, ?, ?, ?, ?)",
        (dados["paciente"], dados.get("ts") or datetime.now().isoformat(timespec="seconds"),
         dados.get("gravidade", "media"),
         dados["descricao"], int(bool(dados.get("email_enviado")))),
    )
    banco().commit()
    return jsonify(id=cur.lastrowid), 201


@app.get("/api/alertas")
def listar_alertas():
    paciente = request.args.get("paciente", "p01")
    linhas = banco().execute("SELECT * FROM alertas WHERE paciente = ? ORDER BY id", (paciente,)).fetchall()
    return jsonify([dict(l) for l in linhas])


if __name__ == "__main__":
    criar_tabelas()
    app.run(host="127.0.0.1", port=5000)
