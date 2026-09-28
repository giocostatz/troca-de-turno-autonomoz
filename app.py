from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from urllib.parse import quote
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).parent
# Use DATABASE_URL from environment (Supabase), fall back to local SQLite
DATABASE_URL = os.environ.get('DATABASE_URL')

BR_TZ = ZoneInfo("America/Sao_Paulo")

def now_local():
    return datetime.now(BR_TZ).replace(tzinfo=None)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'troca-de-turno-prototipo-local')
app.config['TRUSTED_HOSTS'] = ['localhost', '127.0.0.1', 'trocadeturnoautonomoz.localhost', '.onrender.com', '.fly.dev']
APP_USER = os.environ.get('APP_USER', 'gio')
APP_PASSWORD = os.environ.get('APP_PASSWORD', 'autonomoz')

VLI_DRIVERS = {
    "Santa Bárbara/MG": ["Valter Aparecido Mendes", "Nazareth Pinheiro Cruz"],
}

MRS_DRIVERS = {
    "Itaguaí/RJ": ["Jorge Luiz Silva Cardoso De Oliveira"],
}

RUMO_CITIES = {
    "MESA 1": {
        "PAULISTA": ["São José do Rio Preto/SP", "Santa Fé do Sul/SP"],
    },
}

OPERATORS = ["Carlos Eduardo", "Bárbara", "Fábio", "Alisson", "Gio", "Silveira", "Nohanna", "Dionísio"]
AUTHORIZED_USERS = OPERATORS + ["Supervisão"]
ADMIN_USERS = {x.strip() for x in os.environ.get("ADMIN_USERS", "Supervisão").split(",") if x.strip()}
FULL_ACCESS_USERS = {"Alisson"}

def is_admin_user():
    return get_operator_name() in ADMIN_USERS or get_operator_name() in FULL_ACCESS_USERS

def require_admin():
    if not is_admin_user():
        return redirect(url_for("dashboard"))
    return None

def get_db_connection():
    """Get PostgreSQL connection"""
    if not DATABASE_URL:
        raise ValueError("DATABASE_URL environment variable not set!")
    
    try:
        conn = psycopg2.connect(DATABASE_URL)
        conn.autocommit = False
        return conn
    except Exception as e:
        print(f"Erro ao conectar PostgreSQL: {e}")
        raise

def get_db():
    """Compatibility wrapper - returns connection"""
    return get_db_connection()

def get_operator_name():
    return session.get("operator_name") or session.get("login_user") or "Operador"

@app.context_processor
def inject_admin_flag():
    user = get_operator_name()
    return {"is_admin": is_admin_user()}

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
    if request.endpoint in {"login", "static"}:
        return
    if not session.get("logged_in"):
        return redirect(url_for("login"))

@app.route("/")
def dashboard():
    return render_template("dashboard.html", operator_name=get_operator_name())

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
