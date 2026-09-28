from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from urllib.parse import quote
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import sqlite3
import getpass
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).parent
# Use DATABASE_URL from environment (Supabase), fall back to local SQLite
DATABASE_URL = os.environ.get('DATABASE_URL')
if DATABASE_URL and DATABASE_URL.startswith('postgresql'):
    # Using Supabase PostgreSQL
    DB = DATABASE_URL
    DB_TYPE = 'postgres'
else:
    # Fall back to local SQLite for development
    DB = str(BASE / "database.db")
    DB_TYPE = 'sqlite'

BR_TZ = ZoneInfo("America/Sao_Paulo")

def now_local():
    return datetime.now(BR_TZ).replace(tzinfo=None)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'troca-de-turno-prototipo-local')
app.config['TRUSTED_HOSTS'] = ['localhost', '127.0.0.1', 'trocadeturnoautonomoz.localhost', '.onrender.com', '.fly.dev']
APP_USER = os.environ.get('APP_USER', 'gio')
APP_PASSWORD = os.environ.get('APP_PASSWORD', 'autonomoz')

VLI_DRIVERS = {
    "Santa Bárbara/MG": ["Valter Aparecido Mendes", "Nazareth Pinheiro Cruz", "Wederson Da Rocha", "Miriele Fernanda Canuto De Oliveira", "Eros Henrique de Melo Castro", "Breno De Paula Mendes"],
    "Belo Horizonte/MG": ["Sidney Ramalho Nicolau", "Jamiro Pedro Teodoro", "Adair Lopes De Lima", "Paulo Guedes", "João Batista De Urquisa", "José Carlos Pereira Rocha", "Joaquim Inacio De Carvalho Neto"],
    "Araguari/MG": ["Custódio De Melo Gomes", "Murilo Thomazetto Gimenes", "Rodrigo Poltronieri", "Carlos Correa Afonso"],
    "Patrocínio/MG": ["Eder Silva Rosa", "Vinícius Porto De Souza", "Eduardo Arruda", "Cleiton Gonçalves Silva"],
    "Serra do Salitre/MG": ["Juliano Henrique de Queiroz Fernandes", "Eduardo Vitor De Souza"],
    "Ribeirão Preto/SP": ["Ewerton Porphirio Da Silva", "Luis Carlos Barbosa", "Marina Toffano Macheraldi", "Gustavo Vendramel Merlim", "Daniel De Souza Vieira"],
    "Aguaí/SP": ["Jonatas Silva Santos Leandro", "Cláudio Ferreira De Souza", "Alexandre Luiz Da Costa", "Adriano Caíque Veloso Fonseca", "Daives André Munhoz"],
    "Arcos/MG": ["Douglas Gonçalves De Jesus", "Edmar Gomes"],
}

MRS_DRIVERS = {
    "Itaguaí/RJ": ["Jorge Luiz Silva Cardoso De Oliveira", "Renato Rodrigues Ventorino", "Giovani Hostt Pereira", "Marcio Luis Inocêncio Nobre", "Charles Bartmann Vargas", "Paulo Roberto Ferreira"],
    "Barra Mansa/RJ": ["Cristiano Lessa Furtado", "Thiago de Azevedo Dantas", "Fabio Lessa Dos Santos", "Robson Lessa", "Pedro De Souza", "Gleison Luis Santos", "José Eduardo Resende Pereira", "Romulo Cezar Ferreira"],
    "Belo Horizonte/MG": ["Richard Elisio Soares de Oliveira", "Anderson Tardieu Silva", "Juvenal Ferreira Santana", "Joaquim Inacio De Carvalho Neto"],
    "Barra do Piraí/RJ": ["Islene Evangelista Eleuterio", "Magno da Silva Fernandes", "Carlos Vinicius Sá Dos Santos"],
}

# RUMO — base mestre de motoristas e cidades críticas solicitadas.
# A disponibilidade Online/Offline nunca é armazenada como dado permanente.
RUMO_CITIES = {
    "MESA 1": {
        "PAULISTA": ["São José do Rio Preto/SP", "Santa Fé do Sul/SP"],
        "CENTRAL": ["Gurupi/TO", "Porangatu/GO", "Uruaçu/GO", "Anápolis/GO", "Rio Verde/GO", "São Simão/GO"],
        "NORTE": ["Inocência/MS", "Chapadão do Sul/MS", "Alto Araguaia/MT", "Itiquira/MT", "Rondonópolis/MT"],
    },
    "MESA 2": {
        "MALHA SUL": ["Reserva/PR", "Cruz Alta/RS", "Paranaguá/PR", "Ponta Grossa/PR", "Corupá/SC"],
    },
}

RUMO_DRIVER_SEED = [
    # Mesa 1 — Paulista
    ("São José do Rio Preto/SP", "PAULISTA", "Alankenis Feitosa Matos", "(017) 99608-8882", "Volkswagen Virtus", "SUD5B08"),
    ("São José do Rio Preto/SP", "PAULISTA", "Antonio de Freitas Mendonça Junior", "(017) 98215-4961", "Volkswagen Gol 1.0", "EGI2G88"),
    ("São José do Rio Preto/SP", "PAULISTA", "Renata Maxismowitz", "(017) 99128-5327", "BYD Song Pro", "UPL8I00"),
]

# Operadores autorizados da madrugada.
# O nome escolhido no login é gravado na sessão e usado no dashboard.
OPERATORS = ["Carlos Eduardo", "Bárbara", "Fábio", "Alisson", "Gio", "Silveira", "Nohanna", "Dionísio"]
DISTRIBUTABLE_OPERATORS = ["Carlos Eduardo", "Bárbara", "Fábio", "Gio", "Silveira", "Nohanna", "Dionísio"]
# Usuários autorizados a entrar no sistema. Supervisão possui acesso gerencial,
# mas não é contabilizada como operador na cobrança/Histórico do 3º turno.
AUTHORIZED_USERS = OPERATORS + ["Supervisão"]
SUPERVISION_USERS = {"Supervisão"}
ADMIN_USERS = {x.strip() for x in os.environ.get("ADMIN_USERS", "Supervisão").split(",") if x.strip()}
# Alisson possui acesso operacional amplo, incluindo recursos administrativos e todas as mesas.
FULL_ACCESS_USERS = {"Alisson"}
# Acesso irrestrito aos canais do Chat CCO: todos os canais ficam disponíveis.
CHAT_ALL_ACCESS_USERS = {"Gio", "Alisson", "Supervisão"}
ACOMPANHAMENTO_USERS = {"Supervisão", "Alisson"}
# Focais autorizados a administrar a dinâmica diária das mesas.
FOCAL_USERS = {x.strip() for x in os.environ.get("FOCAL_USERS", "Alisson").split(",") if x.strip()}

def is_admin_user():
    return get_operator_name() in ADMIN_USERS or get_operator_name() in FULL_ACCESS_USERS

def require_admin():
    if not is_admin_user():
        return redirect(url_for("dashboard"))
    return None

def get_db_connection():
    """Get database connection - PostgreSQL or SQLite depending on config"""
    if DB_TYPE == 'postgres':
        try:
            conn = psycopg2.connect(DB)
            conn.autocommit = False
            return conn
        except Exception as e:
            print(f"Erro ao conectar PostgreSQL: {e}")
            raise
    else:
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row
        return conn

def get_db():
    """For compatibility - returns context manager wrapper"""
    return get_db_connection()

def init_db():
    """Initialize database schema"""
    conn = get_db_connection()
    try:
        if DB_TYPE == 'postgres':
            cur = conn.cursor()
            # PostgreSQL SQL
            cur.execute("""
            CREATE TABLE IF NOT EXISTS turnos (
                id SERIAL PRIMARY KEY,
                data TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                operador TEXT,
                troca_enviada INTEGER DEFAULT 0,
                mesa TEXT,
                passagem_finalizada_em TEXT,
                triagem_finalizada_em TEXT,
                turno_finalizado_em TEXT,
                entregue_em TEXT,
                recebido_por TEXT,
                recebido_em TEXT,
                turno_status TEXT DEFAULT 'EM_ANDAMENTO',
                periodo TEXT
            )
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS triagens (
                id SERIAL PRIMARY KEY,
                turno_id INTEGER,
                cidade TEXT,
                motorista TEXT,
                malha TEXT DEFAULT 'MRS',
                jornada TEXT,
                status TEXT,
                mostrar INTEGER DEFAULT 1,
                criado_em TEXT
            )
            """)
            conn.commit()
        else:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS turnos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                criado_em TEXT NOT NULL,
                operador TEXT,
                troca_enviada INTEGER DEFAULT 0,
                mesa TEXT,
                passagem_finalizada_em TEXT,
                triagem_finalizada_em TEXT,
                turno_finalizado_em TEXT,
                entregue_em TEXT,
                recebido_por TEXT,
                recebido_em TEXT,
                turno_status TEXT DEFAULT 'EM_ANDAMENTO',
                periodo TEXT
            );
            CREATE TABLE IF NOT EXISTS triagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                turno_id INTEGER,
                cidade TEXT,
                motorista TEXT,
                malha TEXT DEFAULT 'MRS',
                jornada TEXT,
                status TEXT,
                mostrar INTEGER DEFAULT 1,
                criado_em TEXT
            )
            """)
            conn.commit()
    finally:
        conn.close()

# Initialize database on startup
try:
    init_db()
except Exception as e:
    print(f"Erro ao inicializar banco: {e}")

def get_operator_name():
    # No ambiente online, o navegador não expõe o usuário do Windows.
    # Por isso usamos o operador autenticado no login como identificação
    # da pessoa que está usando o sistema.
    return session.get("operator_name") or session.get("login_user") or "Operador"

@app.context_processor
def inject_admin_flag():
    user = get_operator_name()
    return {"is_admin": is_admin_user(), "is_acompanhamento_user": user in ACOMPANHAMENTO_USERS, "is_focal_user": user in FOCAL_USERS}

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "")
        if usuario in AUTHORIZED_USERS and senha == APP_PASSWORD:
            session.clear()
            session["logged_in"] = True
            session["login_user"] = usuario
            session["operator_name"] = usuario
            return redirect(url_for("dashboard"))
        error = "Usuário ou senha incorretos."
    return render_template("login.html", error=error, operators=AUTHORIZED_USERS)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.before_request
def require_login():
    # Rotas públicas mínimas: login e arquivos estáticos.
    if request.endpoint in {"login", "static"}:
        return
    if not session.get("logged_in"):
        return redirect(url_for("login"))

@app.route("/")
def dashboard():
    return render_template("dashboard.html", operator_name=get_operator_name())

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
