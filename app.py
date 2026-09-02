from flask import Flask, render_template, request, redirect, url_for, session
from datetime import datetime
from pathlib import Path
import sqlite3
import getpass
import os

BASE = Path(__file__).parent
DB = BASE / "database.db"

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'troca-de-turno-prototipo-local')
app.config['TRUSTED_HOSTS'] = ['localhost', '127.0.0.1', 'trocadeturnoautonomoz.localhost', '.onrender.com']
APP_USER = os.environ.get('APP_USER', 'gio')
APP_PASSWORD = os.environ.get('APP_PASSWORD', 'autonomoz')

VLI_DRIVERS = {
    "Santa Bárbara/MG": ["Valter Aparecido Mendes", "Nazareth Pinheiro Cruz", "Wederson Da Rocha", "Miriele Fernanda Canuto De Oliveira", "Eros Henrique de Melo Castro", "Breno De Paula Mendes", "Ludercil Santos"],
    "Belo Horizonte/MG": ["Sidney Ramalho Nicolau", "Jamiro Pedro Teodoro", "Adair Lopes De Lima", "Paulo Guedes", "João Batista De Urquisa", "José Carlos Pereira Rocha", "Joaquim Inacio De Carvalho Neto", "Michel Souza", "Daniel Ribeiro de Oliveira", "Richard Elisio Soares de Oliveira", "Anderson Tardieu Silva"],
    "Araguari/MG": ["Custódio De Melo Gomes", "Murilo Thomazetto Gimenes", "Rodrigo Poltronieri", "Carlos Correa Afonso"],
    "Patrocínio/MG": ["Eder Silva Rosa", "Vinícius Porto De Souza", "Eduardo Arruda", "Cleiton Gonçalves Silva"],
    "Serra do Salitre/MG": ["Juliano Henrique de Queiroz Fernandes", "Eduardo Vitor De Souza"],
    "Ribeirão Preto/SP": ["Ewerton Porphirio Da Silva", "Luis Carlos Barbosa", "Marina Toffano Macheraldi", "Gustavo Vendramel Merlim", "Daniel De Souza Vieira"],
    "Aguaí/SP": ["Jonatas Silva Santos Leandro", "Cláudio Ferreira De Souza", "Alexandre Luiz Da Costa", "Adriano Caíque Veloso Fonseca", "Daives André Munhoz"],
    "Arcos/MG": ["Douglas Gonçalves De Jesus", "Edmar Gomes"],
}

MRS_DRIVERS = {
    "Itaguaí/RJ": ["Jorge Luiz Silva Cardoso De Oliveira", "Renato Rodrigues Ventorino", "Giovani Hostt Pereira", "Marcio Luis Inocêncio Nobre", "Charles Bartmann Vargas", "Paulo Roberto Ferreira Da Silva"],
    "Barra Mansa/RJ": ["Cristiano Lessa Furtado", "Thiago de Azevedo Dantas", "Fabio Lessa Dos Santos", "Robson Lessa", "Pedro De Souza", "Gleison Luis Santos", "José Eduardo Resende Pereira", "Rodrigo Antunes da Silva", "Cristian Da Silva"],
    "Belo Horizonte/MG": ["Richard Elisio Soares de Oliveira", "Anderson Tardieu Silva", "Juvenal Ferreira Santana", "Joaquim Inacio De Carvalho Neto"],
    "Barra do Piraí/RJ": ["Islene Evangelista Eleuterio", "Magno da Silva Fernandes", "Carlos Vinicius Sá Dos Santos"],
}

# Operadores autorizados da madrugada.
# O nome escolhido no login é gravado na sessão e usado no dashboard.
OPERATORS = ["Carlos Eduardo", "Bárbara", "Fábio", "Alisson", "Gio", "Silveira", "Nohanna", "Dionísio"]
OPERATOR_NAMES = {
    "Carlos Eduardo": "assinatura_carlos_eduardo.png",
    "Bárbara": "assinatura_barbara.png",
    "Fábio": "assinatura_fabio.png",
    "Alisson": "assinatura_alisson.png",
    "Gio": "assinatura_gio.png",
    "Silveira": "assinatura_silveira.png",
    "Nohanna": "assinatura_nohanna.png",
    "Dionísio": "assinatura_dionisio.png",
}

QUESTIONNAIRE = {
    "OCORRÊNCIAS": [
        "Acidentes",
        "E-mail de conduta de motoristas realizados",
        "Problemas relatados pelos clientes tomadores",
        "Chamados de Bug abertos",
        "Locais onde houve dificuldades de alinhamento",
    ],
    "MAPEAMENTO DE REGIÕES CRÍTICAS": [
        "Cidade",
        "Motoristas e situação",
        "Manter acompanhamento",
        "Cidades com alta demanda",
        "Locais onde o acesso está impossibilitado ou com situações anômalas",
        "Motoristas com viagens que podem comprometer o ciclo",
        "Engrenos que estão em andamento",
    ],
    "PENDÊNCIAS": [
        "Planos Suportes que estão em andamento e precisam ser fechados",
        "Conversas no Octa que não finalizou o atendimento por algum motivo",
        "Acompanhar um agendamento - Necessidade de algum deslocamento",
    ],
}

QUESTION_OPTIONS = ["NÃO SE APLICA", "SIM", "NÃO", "EM ANDAMENTO"]


def get_operator_name():
    # No ambiente online, o navegador não expõe o usuário do Windows.
    # Por isso usamos o operador autenticado no login como identificação
    # da pessoa que está usando o sistema.
    return session.get("operator_name") or session.get("login_user") or "Operador"

def init_db():
    with sqlite3.connect(DB) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS turnos (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, criado_em TEXT NOT NULL, operador TEXT, troca_enviada INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS triagens (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, cidade TEXT, motorista TEXT, malha TEXT DEFAULT 'MRS', jornada TEXT, status TEXT, mostrar INTEGER DEFAULT 1, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS deslocados (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, motorista TEXT, origem TEXT, destino TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS os_sla (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, os TEXT, cliente TEXT, tipo TEXT, cidade TEXT, disparo TEXT, aceite TEXT, agendamento TEXT, chegada TEXT, resultado TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS observacoes (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, texto TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS questionarios (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, secao TEXT NOT NULL, pergunta TEXT NOT NULL, resposta TEXT NOT NULL, criado_em TEXT NOT NULL);
        """)


init_db()


def migrate_db():
    with sqlite3.connect(DB) as con:
        cols = [r[1] for r in con.execute("PRAGMA table_info(triagens)").fetchall()]
        if "malha" not in cols:
            con.execute("ALTER TABLE triagens ADD COLUMN malha TEXT DEFAULT 'MRS'")
        turn_cols = [r[1] for r in con.execute("PRAGMA table_info(turnos)").fetchall()]
        if "operador" not in turn_cols:
            con.execute("ALTER TABLE turnos ADD COLUMN operador TEXT")
        if "troca_enviada" not in turn_cols:
            con.execute("ALTER TABLE turnos ADD COLUMN troca_enviada INTEGER DEFAULT 0")
        q_cols = [r[1] for r in con.execute("PRAGMA table_info(questionarios)").fetchall()]
        if "criado_em" not in q_cols:
            con.execute("ALTER TABLE questionarios ADD COLUMN criado_em TEXT")
            con.execute("UPDATE questionarios SET criado_em = COALESCE(criado_em, datetime('now'))")


migrate_db()


def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


@app.context_processor
def inject_globals():
    return {"current_year": datetime.now().year, "operator_name": get_operator_name(), "signature_file": OPERATOR_NAMES.get(get_operator_name())}

@app.before_request
def require_login():
    # Rotas públicas mínimas: login e arquivos estáticos.
    if request.endpoint in {"login", "static"}:
        return
    if not session.get("logged_in"):
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "")
        if usuario in OPERATORS and senha == APP_PASSWORD:
            session.clear()
            session["logged_in"] = True
            session["login_user"] = usuario
            session["operator_name"] = usuario
            return redirect(url_for("dashboard"))
        error = "Usuário ou senha incorretos."
    return render_template("login.html", error=error, operators=OPERATORS)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def dashboard():
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        last = con.execute("SELECT * FROM turnos ORDER BY id DESC LIMIT 1").fetchone()
        total_os = con.execute("SELECT COUNT(*) n FROM os_sla").fetchone()["n"]
        total_triagem = con.execute("SELECT COUNT(*) n FROM triagens").fetchone()["n"]
        total_deslocados = con.execute("SELECT COUNT(*) n FROM deslocados").fetchone()["n"]
    return render_template("dashboard.html", last=last, total_os=total_os, total_triagem=total_triagem, total_deslocados=total_deslocados, operator_name=get_operator_name())


@app.route("/sla")
def sla():
    return render_template("sla.html")


@app.route("/focal/historico")
def focal_historico():
    if get_operator_name() != "Alisson":
        return redirect(url_for("dashboard"))

    conn = get_db()
    rows = conn.execute(
        """
        SELECT
            t.data,
            COUNT(DISTINCT t.id) AS turnos_registrados,
            COUNT(DISTINCT CASE WHEN t.troca_enviada = 1 THEN t.id END) AS trocas_enviadas,
            COUNT(DISTINCT CASE WHEN t.troca_enviada = 0 THEN t.id END) AS trocas_pendentes,
            COUNT(DISTINCT CASE WHEN tr.malha = 'MRS' THEN t.id END) AS mrs_registradas,
            COUNT(DISTINCT CASE WHEN tr.malha = 'VLI' THEN t.id END) AS vli_registradas
        FROM turnos t
        LEFT JOIN triagens tr ON tr.turno_id = t.id
        GROUP BY t.data
        ORDER BY t.data DESC
        LIMIT 60
        """
    ).fetchall()

    history = []
    for row in rows:
        # Conta operadores distintos que efetivamente registraram troca naquele dia.
        operators = conn.execute(
            """
            SELECT operador, troca_enviada, id
            FROM turnos
            WHERE data = ?
            ORDER BY id DESC
            """,
            (row["data"],),
        ).fetchall()

        latest = {}
        for item in operators:
            name = item["operador"] or "Operador"
            if name not in latest:
                latest[name] = item

        total_operadores = len(OPERATORS)
        enviadas = sum(1 for name in OPERATORS if name in latest and latest[name]["troca_enviada"])
        pendentes = total_operadores - enviadas

        history.append({
            "data": row["data"],
            "enviadas": enviadas,
            "pendentes": pendentes,
            "total": total_operadores,
            "mrs": row["mrs_registradas"],
            "vli": row["vli_registradas"],
        })

    conn.close()
    return render_template("focal_historico.html", history=history)


@app.route("/focal/historico/<data>")
def focal_historico_detalhe(data):
    if get_operator_name() != "Alisson":
        return redirect(url_for("dashboard"))

    conn = get_db()
    rows = conn.execute(
        """
        SELECT id, operador, criado_em, troca_enviada
        FROM turnos
        WHERE data = ?
        ORDER BY id DESC
        """,
        (data,),
    ).fetchall()

    latest = {}
    for row in rows:
        name = row["operador"] or "Operador"
        if name not in latest:
            latest[name] = row

    detail = []
    for name in OPERATORS:
        row = latest.get(name)
        detail.append({
            "nome": name,
            "enviada": bool(row and row["troca_enviada"]),
            "criado_em": row["criado_em"] if row else None,
        })

    conn.close()
    return render_template(
        "focal_historico_detalhe.html",
        data=data,
        detail=detail,
    )


@app.route("/focal")
def focal():
    # Área exclusiva do focal/líder.
    if get_operator_name() != "Alisson":
        return redirect(url_for("dashboard"))

    selected_date = request.args.get("data") or datetime.now().strftime("%Y-%m-%d")
    conn = get_db()

    rows = conn.execute(
        """
        SELECT t.id, t.data, t.operador, t.criado_em, t.troca_enviada,
               COALESCE(SUM(CASE WHEN tr.malha='MRS' THEN 1 ELSE 0 END), 0) AS mrs_rows,
               COALESCE(SUM(CASE WHEN tr.malha='VLI' THEN 1 ELSE 0 END), 0) AS vli_rows
        FROM turnos t
        LEFT JOIN triagens tr ON tr.turno_id = t.id
        WHERE t.data = ?
        GROUP BY t.id
        ORDER BY t.id DESC
        """,
        (selected_date,),
    ).fetchall()

    by_operator = {}
    for row in rows:
        operator = row["operador"] or "Operador"
        # Mantém o registro mais recente do operador naquele dia.
        if operator not in by_operator:
            by_operator[operator] = row

    monitorados = []
    for operator in OPERATORS:
        row = by_operator.get(operator)
        troca = bool(row and row["troca_enviada"])
        mrs = bool(row and row["mrs_rows"] > 0)
        vli = bool(row and row["vli_rows"] > 0)
        triagem_status = "CONCLUÍDA" if (mrs and vli) else ("PARCIAL" if (mrs or vli) else "PENDENTE")
        monitorados.append({
            "nome": operator,
            "turno_id": row["id"] if row else None,
            "troca": troca,
            "mrs": mrs,
            "vli": vli,
            "triagem": triagem_status,
            "criado_em": row["criado_em"] if row else None,
        })

    conn.close()

    enviadas = sum(1 for r in monitorados if r["troca"])
    pendentes = len(monitorados) - enviadas
    triagens_concluidas = sum(1 for r in monitorados if r["triagem"] == "CONCLUÍDA")
    triagens_parciais = sum(1 for r in monitorados if r["triagem"] == "PARCIAL")

    return render_template(
        "focal.html",
        monitorados=monitorados,
        selected_date=selected_date,
        enviadas=enviadas,
        pendentes=pendentes,
        triagens_concluidas=triagens_concluidas,
        triagens_parciais=triagens_parciais,
    )



@app.route("/troca-de-turno", methods=["GET", "POST"])
def troca_de_turno():
    if request.method == "POST":
        data = request.form.get("data") or datetime.now().strftime("%Y-%m-%d")
        now = datetime.now().isoformat(timespec="seconds")
        with sqlite3.connect(DB) as con:
            cur = con.execute(
                "INSERT INTO turnos(data, criado_em, operador, troca_enviada) VALUES (?,?,?,1)",
                (data, now, get_operator_name()),
            )
            turno_id = cur.lastrowid
            session["turno_id"] = turno_id

            pergunta_idx = 0
            for secao, perguntas in QUESTIONNAIRE.items():
                for pergunta in perguntas:
                    resposta = request.form.get(
                        f"question_{pergunta_idx}", "NÃO SE APLICA"
                    )
                    con.execute(
                        """INSERT INTO questionarios
                           (turno_id, secao, pergunta, resposta, criado_em)
                           VALUES (?,?,?,?,?)""",
                        (turno_id, secao, pergunta, resposta, now),
                    )
                    pergunta_idx += 1
        return redirect(url_for("troca_revisao", turno_id=turno_id))

    return render_template(
        "questionario.html",
        questionnaire=QUESTIONNAIRE,
        options=QUESTION_OPTIONS,
    )

# Compatibilidade: links antigos que apontem para /questionario continuam abrindo a troca.
@app.route("/questionario", methods=["GET", "POST"])
def questionario_legacy():
    return troca_de_turno()

@app.route("/triagem")
def triagem():
    # Entrada da triagem: primeiro o operador escolhe a malha.
    clients = [
        {"key": "MRS", "name": "MRS", "cities": len(MRS_DRIVERS), "drivers": sum(len(v) for v in MRS_DRIVERS.values())},
        {"key": "VLI", "name": "VLI", "cities": len(VLI_DRIVERS), "drivers": sum(len(v) for v in VLI_DRIVERS.values())},
        {"key": "RUMO", "name": "RUMO", "cities": 0, "drivers": 0, "soon": True},
        {"key": "LORAM", "name": "LORAM", "cities": 0, "drivers": 0, "soon": True},
        {"key": "RAÍZEN", "name": "RAÍZEN", "cities": 0, "drivers": 0, "soon": True},
    ]
    return render_template("triagem_clientes.html", clients=clients)

@app.route("/triagem/<malha>")
def triagem_malha(malha):
    malha = malha.upper()
    if malha == "MRS":
        drivers = MRS_DRIVERS
    elif malha == "VLI":
        drivers = VLI_DRIVERS
    else:
        return redirect(url_for("triagem"))

    return render_template(
        "triagem_malha.html",
        malha=malha,
        drivers=drivers,
        data_default=datetime.now().strftime("%Y-%m-%d"),
    )


@app.post("/triagem/salvar")
def salvar_triagem():
    data = request.form.get("data") or datetime.now().strftime("%Y-%m-%d")
    now = datetime.now().isoformat(timespec="seconds")
    malha = request.form.get("malha", "MRS").upper()
    if malha not in {"MRS", "VLI"}:
        return redirect(url_for("triagem"))

    base = MRS_DRIVERS if malha == "MRS" else VLI_DRIVERS
    with sqlite3.connect(DB) as con:
        turno_id = session.get("turno_id")
        exists = con.execute("SELECT id FROM turnos WHERE id=?", (turno_id,)).fetchone() if turno_id else None
        if not exists:
            cur = con.execute(
                "INSERT INTO turnos(data, criado_em, operador, troca_enviada) VALUES (?,?,?,0)",
                (data, now, get_operator_name()),
            )
            turno_id = cur.lastrowid
            session["turno_id"] = turno_id
        else:
            con.execute(
                "UPDATE turnos SET data=?, operador=? WHERE id=?",
                (data, get_operator_name(), turno_id),
            )

        con.execute("DELETE FROM triagens WHERE turno_id=? AND malha=?", (turno_id, malha))
        for city, drivers in base.items():
            for idx, driver in enumerate(drivers):
                form_key = f"{malha}__{city}__{idx}"
                jornada = request.form.get(f"jornada_{form_key}", "SEM JORNADA")
                status = request.form.get(f"status_{form_key}", "INDISPONÍVEL")
                mostrar = 1 if request.form.get(f"mostrar_{form_key}") else 0
                con.execute(
                    """INSERT INTO triagens
                       (turno_id,cidade,motorista,malha,jornada,status,mostrar,criado_em)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (turno_id, city, driver, malha, jornada, status, mostrar, now),
                )
    return redirect(url_for("fechamento", turno_id=turno_id))


@app.route("/troca-de-turno/revisao")
def troca_revisao():
    turno_id = request.args.get("turno_id", type=int) or session.get("turno_id")
    if not turno_id:
        return redirect(url_for("troca_de_turno"))

    conn = get_db()
    turno = conn.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
    if not turno:
        conn.close()
        return redirect(url_for("troca_de_turno"))

    qrows = conn.execute(
        "SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id",
        (turno_id,),
    ).fetchall()
    conn.close()

    respostas = [dict(r) for r in qrows]
    ativos = [r for r in respostas if r["resposta"] != "NÃO SE APLICA"]
    return render_template(
        "troca_revisao.html",
        turno=turno,
        respostas=ativos,
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )


@app.route("/deslocados")
def deslocados():
    return render_template("deslocados.html")


@app.route("/historico")
def historico():
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        turnos = con.execute("""SELECT t.*, (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id AND tr.mostrar=1) AS total_triagem, (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os, (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados FROM turnos t ORDER BY t.data DESC, t.id DESC LIMIT 200""").fetchall()
    agrupado = {}
    for t in turnos:
        agrupado.setdefault(t["data"], []).append(t)
    pastas = [{"data": data, "turnos": itens, "quantidade": len(itens)} for data, itens in agrupado.items()]
    return render_template("historico.html", pastas=pastas)


@app.route("/historico/<data>")
def historico_data(data):
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        turnos = con.execute("""SELECT t.*, (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id AND tr.mostrar=1) AS total_triagem, (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os, (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados FROM turnos t WHERE t.data=? ORDER BY t.id DESC""", (data,)).fetchall()
    return render_template("historico_data.html", data=data, turnos=turnos)


@app.route("/fechamento")
def fechamento():
    requested_id = request.args.get("turno_id", type=int)
    conn = get_db()
    turno = conn.execute("SELECT * FROM turnos WHERE id = ?", (requested_id,)).fetchone() if requested_id else conn.execute("SELECT * FROM turnos ORDER BY id DESC LIMIT 1").fetchone()
    if not turno:
        conn.close()
        return redirect(url_for("triagem"))
    rows = conn.execute("""SELECT malha, cidade, motorista, status, jornada FROM triagens WHERE turno_id = ? AND mostrar = 1 ORDER BY CASE malha WHEN 'MRS' THEN 1 WHEN 'VLI' THEN 2 ELSE 3 END, cidade, motorista""", (turno["id"],)).fetchall()
    deslocados_rows = conn.execute("SELECT motorista, origem, destino FROM deslocados WHERE turno_id = ? ORDER BY id", (turno["id"],)).fetchall()
    deslocados = [f"{d['motorista']} — {d['origem']} → {d['destino']}" for d in deslocados_rows]
    obs_row = conn.execute("SELECT texto FROM observacoes WHERE turno_id = ? ORDER BY id DESC LIMIT 1", (turno["id"],)).fetchone()
    observacoes = obs_row["texto"] if obs_row else ""
    qrows = conn.execute(
        "SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id = ? ORDER BY id",
        (turno["id"],),
    ).fetchall()
    questionario_respostas = [dict(r) for r in qrows if r["resposta"] != "NÃO SE APLICA"]
    conn.close()
    return render_template(
        "fechamento.html",
        turno=turno,
        rows=rows,
        deslocados=deslocados,
        observacoes=observacoes,
        questionario_respostas=questionario_respostas,
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
