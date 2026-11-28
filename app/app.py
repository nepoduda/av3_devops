"""
Dashboard — Violência contra a mulher (Flask) V2

Lê a tabela fato_violencia do Postgres da Aiven (carregada a partir do CSV
dados/fato_violencia.csv) e mostra cartões + gráficos.

Variáveis de ambiente:
  AIVEN_DB_URL -> string de conexão do Postgres (Aiven)
  PORT         -> porta HTTP (padrão 8080)
"""

import os
import time
import datetime
from flask import Flask, render_template, jsonify

import bcb_client as db

app = Flask(__name__)
START_TIME = time.time()

# Roda ao carregar o módulo (e não só no "python app.py"), porque em produção
# o app sobe via gunicorn, que não executa o bloco __main__ lá embaixo.
db.init_db()


def fmt(n):
    """Formata número com ponto de milhar: 3079 -> '3.079'."""
    return f"{int(n):,}".replace(",", ".")


def log_visit(path):
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO visits (path) VALUES (%s);", (path,))
        conn.commit()


def consulta(sql, params=()):
    """Executa um SELECT e devolve todas as linhas."""
    with db.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def get_dashboard_data():
    # --- Cartões: total por tipo de ocorrência ---
    totais = {
        r["tipo_ocorrencia"]: r["total"]
        for r in consulta(
            "SELECT tipo_ocorrencia, SUM(qtd) AS total "
            "FROM fato_violencia GROUP BY tipo_ocorrencia;"
        )
    }
    estupro = sum(v for k, v in totais.items() if k.startswith("Estupro"))
    cards = [
        {"label": "Feminicídios", "value": fmt(totais.get("Feminicídio", 0)),
         "meta": "2024–2025 · SINESP-VDE, todas as UFs"},
        {"label": "Tentativas de feminicídio",
         "value": fmt(totais.get("Tentativa de feminicídio", 0)),
         "meta": "2024–2025 · SINESP-VDE, todas as UFs"},
        {"label": "Óbitos femininos por agressão",
         "value": fmt(totais.get("Óbito feminino por agressão (proxy)", 0)),
         "meta": "SIM · 2024 completo, 2025 até agosto"},
        {"label": "Estupros na Bahia (2025)", "value": fmt(estupro),
         "meta": "SSP-BA · total anual"},
    ]

    # --- Gráfico 1: feminicídios x tentativas por mês ---
    # (mes = 0 é um total anual, não entra na linha do tempo)
    linhas = consulta(
        "SELECT ano, mes, tipo_ocorrencia, SUM(qtd) AS total "
        "FROM fato_violencia "
        "WHERE mes BETWEEN 1 AND 12 "
        "AND tipo_ocorrencia IN ('Feminicídio', 'Tentativa de feminicídio') "
        "GROUP BY ano, mes, tipo_ocorrencia ORDER BY ano, mes;"
    )
    meses = sorted({(r["ano"], r["mes"]) for r in linhas})
    por_tipo = {}
    for r in linhas:
        por_tipo.setdefault(r["tipo_ocorrencia"], {})[(r["ano"], r["mes"])] = r["total"]
    grafico_mes = {
        "id": "mensal",
        "title": "Feminicídios e tentativas por mês (Brasil)",
        "type": "line",
        "labels": [f"{m:02d}/{a}" for a, m in meses],
        "datasets": [
            {"label": tipo, "values": [int(valores.get(k, 0)) for k in meses]}
            for tipo, valores in por_tipo.items()
        ],
    }

    # --- Gráfico 2: 10 UFs com mais feminicídios ---
    ufs = consulta(
        "SELECT uf, SUM(qtd) AS total FROM fato_violencia "
        "WHERE tipo_ocorrencia = 'Feminicídio' "
        "GROUP BY uf ORDER BY total DESC LIMIT 10;"
    )
    grafico_uf = {
        "id": "ufs",
        "title": "Feminicídios por UF — top 10 (2024–2025)",
        "type": "bar",
        "labels": [r["uf"] for r in ufs],
        "datasets": [{"label": "Feminicídios", "values": [int(r["total"]) for r in ufs]}],
    }

    # --- Gráfico 3: óbitos por raça/cor (só a fonte SIM tem essa informação) ---
    racas = consulta(
        "SELECT raca_cor, SUM(qtd) AS total FROM fato_violencia "
        "WHERE fonte = 'SIM' GROUP BY raca_cor ORDER BY total DESC;"
    )
    grafico_raca = {
        "id": "raca",
        "title": "Óbitos femininos por agressão, por raça/cor (SIM)",
        "type": "bar",
        "labels": [r["raca_cor"] for r in racas],
        "datasets": [{"label": "Óbitos", "values": [int(r["total"]) for r in racas]}],
    }

    visitas = consulta("SELECT COUNT(*) AS total FROM visits;")[0]["total"]

    return {
        "cards": cards,
        "charts": [grafico_mes, grafico_uf, grafico_raca],
        "total_visits": visitas,
        "uptime_seconds": int(time.time() - START_TIME),
        "server_time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


@app.route("/")
def dashboard():
    log_visit("/")
    return render_template("dashboard.html", data=get_dashboard_data())


@app.route("/api/indicators")
def api_indicators():
    log_visit("/api/indicators")
    return jsonify(get_dashboard_data())


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    """Recarrega o CSV no banco. O pipeline chama isto depois do deploy."""
    try:
        n = db.recarregar_csv()
    except Exception as exc:  # noqa: BLE001
        app.logger.exception("Falha ao recarregar o CSV")
        return jsonify({"status": "error", "detail": str(exc)}), 500
    return jsonify({"status": "ok", "linhas": n})


@app.route("/healthz")
def healthz():
    """Usado pelo pipeline e pelo Render para saber se o app está de pé."""
    try:
        consulta("SELECT 1;")
        return jsonify({"status": "ok"}), 200
    except Exception as exc:  # noqa: BLE001
        return jsonify({"status": "error", "detail": str(exc)}), 503


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
