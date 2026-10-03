from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from urllib.parse import quote
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import sqlite3
import getpass
import os

BASE = Path(__file__).parent
DB = BASE / "database.db"
BR_TZ = ZoneInfo("America/Sao_Paulo")

def now_local():
    return datetime.now(BR_TZ).replace(tzinfo=None)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'troca-de-turno-prototipo-local')
app.config['TRUSTED_HOSTS'] = ['localhost', '127.0.0.1', 'trocadeturnoautonomoz.localhost', '.onrender.com', '.fly.dev']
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
    ("São José do Rio Preto/SP", "PAULISTA", "David Jansen Do Prado Contri", "(017) 99783-9758", "Ford Ka Sedan SE", "FUI8J11"),
    ("São José do Rio Preto/SP", "PAULISTA", "Marcelo Borges de Lima", "(017) 99644-4664", "Nissan Kicks 1.6 Sense CVT", "UPS4A41"),
    ("São José do Rio Preto/SP", "PAULISTA", "Andre Luiz Cabello", "(017) 99767-5345", "Toyota Yaris", "CVI3C18"),
    ("São José do Rio Preto/SP", "PAULISTA", "Antônio Carlos De Oliveira", "(017) 99206-8993", "Toyota Corolla GLi 2.0", "UEM2E91"),
    ("São José do Rio Preto/SP", "PAULISTA", "Victor Marcelo Monteiro de Souza", "(017) 99707-5146", "Hyundai HB20 1.0 Sense", "GFM4F27"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Ilberto Luiz Pina", "(017) 99743-0885", "", "TIY5D38"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Antonio Carlos Pereira Real", "(017) 99220-8919", "", "URI6H20"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Ronaldo Vianna Bordin", "(017) 98202-3199", "", "TMB6B59"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Eduardo Meleiro De Souza", "(017) 99633-3992", "", "FNM8I73"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Vanderlei...", "(017) 99782-0388", "", "TJO6G99"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Jose Serc...", "(017) 99743-2597", "", "RTE5H43"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Marcus W...", "(017) 98104-5233", "", "SUM4C61"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Géser De Almeida Ponzani", "(017) 99723-0536", "", "BZL3H29"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Lucas Gomes Da Costa", "(017) 99170-0401", "", "FEE3I57"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Alex Sandro Rodrigues Santos", "(017) 99662-0838", "", "CDR2G55"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Silvio Eduardo Begu...", "(017) 97909-9717", "", "CWB0B24"),
    ("Santa Fé do Sul/SP", "PAULISTA", "Rogerio Molina Gom...", "(017) 99703-0250", "", "CWM0B24"),
    # Mesa 1 — Norte
    ("Inocência/MS", "NORTE", "Ivoni Moreira da Silva", "(067) 99963-9576", "Fiat Strada Volcano", "UGY3B52"),
    ("Inocência/MS", "NORTE", "Caio Aparecido Garcia Nunes Montanaro", "(067) 99833-5378", "Volkswagen Gol 1.0", "ESG8C74"),
    ("Inocência/MS", "NORTE", "Agda Moreira da Costa", "(067) 98201-5913", "Fiat Fastback 1.0", "UGX4I36"),
    ("Inocência/MS", "NORTE", "Maicon Neves Ezidio", "(067) 98170-2559", "Fiat Cronos Drive 1.3", "RTD5I50"),
    ("Chapadão do Sul/MS", "NORTE", "Valdir Antunes dos Santos", "(067) 99826-8933", "Volkswagen Virtus", "QAT1I47"),
    ("Chapadão do Sul/MS", "NORTE", "John Lennon Dos Santos", "(067) 98156-7399", "Volkswagen Voyage 1.6", "RMN4D75"),
    ("Chapadão do Sul/MS", "NORTE", "Rozevaldo Mariano Da Silva", "(067) 99609-8584", "Volkswagen Polo Comfortline", "SML2A97"),
    ("Chapadão do Sul/MS", "NORTE", "Jose Roberto Oliveira da Silva", "(067) 99916-3350", "Volkswagen Voyage 1.6", "PBV3F40"),
    ("Chapadão do Sul/MS", "NORTE", "Edson Luiz Bonet", "(064) 99994-9698", "Toyota Yaris", "SLX0G67"),
    ("Chapadão do Sul/MS", "NORTE", "Catiano Silvino", "(067) 99860-1359", "Chevrolet Onix Joy", "QOC6B32"),
    ("Alto Taquari/MT", "NORTE", "", "", "", ""),
    ("Alto Araguaia/MT", "NORTE", "Thiago Ferreira Santos", "(098) 98888-2240", "Chevrolet Onix Plus 1.0T LT2", "UFA9F95"),
    ("Alto Araguaia/MT", "NORTE", "Alex Sandro David do Espirito Santo", "(066) 99909-0359", "Fiat Fastback 1.0", "SPD4F83"),
    ("Alto Araguaia/MT", "NORTE", "Rosemeire De Almeida Silva", "(066) 99606-7410", "Volkswagen T-Cross Highline", "RHP4I88"),
    ("Alto Araguaia/MT", "NORTE", "Henrique Alves Barbosa", "(066) 99932-2197", "Volkswagen Voyage MPI", "FPH7I21"),
    ("Alto Araguaia/MT", "NORTE", "William Da Silva Fernandes", "(066) 99628-5407", "Chevrolet Onix Joy", "QUY1G43"),
    ("Alto Araguaia/MT", "NORTE", "José Iury Pereira Barros Souza", "(066) 99955-8339", "Volkswagen Voyage MPI", "RUT1C84"),
    ("Alto Araguaia/MT", "NORTE", "Cristhian Alves de Anicesio", "(065) 99975-6620", "Volkswagen Voyage MPI", "RFX8E95"),
    ("Alto Araguaia/MT", "NORTE", "Sebastião Barbosa de Souza", "(066) 99987-7914", "Honda HR-V LX", "TGH5A32"),
    ("Alto Araguaia/MT", "NORTE", "José Antonio David", "(066) 99642-8473", "Volkswagen Voyage 1.0", "GEK4J14"),
    ("Alto Araguaia/MT", "NORTE", "Fernando Palmeiras Câmara", "(066) 99911-8553", "Volkswagen Gol 1.0", "CFZ0I65"),
    ("Alto Araguaia/MT", "NORTE", "Jose Carlos Pereira", "(065) 99241-4463", "Volkswagen Voyage 1.0", "GFK7G21"),
    ("Alto Araguaia/MT", "NORTE", "Cleyton Borges dos Santos", "(066) 99952-4644", "Renault Duster 1.6", "SPH4D99"),
    ("Alto Araguaia/MT", "NORTE", "Liliane Alves Velasco", "(066) 99911-9926", "Fiat Siena Attractive 1.0", "REG5H75"),
    ("Alto Araguaia/MT", "NORTE", "Alonso Ferraz Da Costa", "(066) 99986-4616", "Volkswagen Polo", "SDH0A59"),
    ("Itiquira/MT", "NORTE", "Luiz Antonio Cabral da Costa", "(065) 99934-1920", "Fiat Siena Attractive 1.4", "QCD2J29"),
    ("Itiquira/MT", "NORTE", "Sebastião Jesus Inacio", "(065) 99628-0159", "Fiat Cronos 1.3", "SCH5D81"),
    ("Rondonópolis/MT", "NORTE", "Ederson de Sousa", "(066) 99965-9399", "", "SPF4D42"),
    ("Rondonópolis/MT", "NORTE", "Fábio Da Silva", "(066) 99670-1715", "", "RDF1F74"),
    ("Rondonópolis/MT", "NORTE", "Jairo Mendes dos Santos", "(066) 99637-373", "", "SPX0J28"),
    ("Rondonópolis/MT", "NORTE", "Maycon Nerys Alves Da Silva", "(066) 99229-5969", "", "RAY4H54"),
    ("Rondonópolis/MT", "NORTE", "Gleidson P...", "(066) 99649-9722", "", "SP08J77"),
    ("Rondonópolis/MT", "NORTE", "Rogerio do...", "(066) 99984-6447", "", "RRQ1I75"),
    ("Rondonópolis/MT", "NORTE", "Reinaldo Da Silva Magalhães", "(066) 99952-3160", "", "SPS1A77"),
    # Mesa 1 — Central
    ("Gurupi/TO", "CENTRAL", "Marcos Antônio do Nascimen...", "(063) 98403-2916", "", "TVB8J69"),
    ("Gurupi/TO", "CENTRAL", "Marcos Andre do Nascimento", "(063) 98104-3740", "", "RSD4G75"),
    ("Porangatu/GO", "CENTRAL", "Alex Nogueira Fraga", "(062) 98154-2536", "", "SJG0H84"),
    ("Porangatu/GO", "CENTRAL", "Lisvânia Melgaço dos Santos...", "(062) 98584-5235", "", "TFK8I15"),
    ("Uruaçu/GO", "CENTRAL", "DEIVID DE OLIVEIRA PRIMO", "(062) 98142-9653", "", "TGK4F77"),
    ("Uruaçu/GO", "CENTRAL", "Gledson Peixoto de Moura", "(062) 98129-6652", "", "TFY9E04"),
    ("Uruaçu/GO", "CENTRAL", "Rafael Oliveira", "(062) 99950-13792", "", "FOC3D92"),
    ("Anápolis/GO", "CENTRAL", "Josias Batista de Pina", "(62) 99356-7820", "", "RBV2E77"),
    ("Anápolis/GO", "CENTRAL", "Diego Coelho", "(62) 98559-1979", "", "PRW8H15"),
    ("Anápolis/GO", "CENTRAL", "Marcus Vinicius Correia", "(62) 99213-7779", "", "SCN4I47"),
    ("Anápolis/GO", "CENTRAL", "Rogister Candido Tavares Filho", "(62) 98116-5333", "", "TER6J27"),
    ("Anápolis/GO", "CENTRAL", "Transportes M&M Ltda", "(62) 99239-0101", "", "KCV1O04"),
    ("Anápolis/GO", "CENTRAL", "WUARLLEY BATISTA DE OLIVE...", "(62) 99379-7807", "", "STP6D01"),
    ("Rio Verde/GO", "CENTRAL", "Ana Paula Gomes", "(064) 99214-8435", "", "FBU8B21"),
    ("Rio Verde/GO", "CENTRAL", "Renato Rosa", "(064) 99338-0427", "", "QXM5A15"),
    ("Rio Verde/GO", "CENTRAL", "Juvenildo Antônio De Jesus", "(064) 99280-1084", "", "RTW5I18"),
    ("Rio Verde/GO", "CENTRAL", "Luiz Antonio Silva", "(064) 99257-8955", "", "FBU8B21"),
    ("Rio Verde/GO", "CENTRAL", "Daniel Santos Martins", "(064) 99242-2483", "", "TFP2D04"),
    ("Rio Verde/GO", "CENTRAL", "Rogério Vaz Vieira", "(064) 99234-7612", "", "RFZ3C49"),
    ("Rio Verde/GO", "CENTRAL", "Jose Helio", "(064) 99918-9072", "", "TFC0A56"),
    ("Rio Verde/GO", "CENTRAL", "Gabriel Alves Nascimento", "(064) 99856-40457", "", "SIC4G73"),
    ("Rio Verde/GO", "CENTRAL", "Lindomar Oliveira S...", "(064) 99344-3368", "", "EQZ1E29"),
    ("Rio Verde/GO", "CENTRAL", "Francinaldo Dos San...", "(064) 99996-5589", "", "RCH9H83"),
    ("Rio Verde/GO", "CENTRAL", "Jonathan Arantes Da Silva", "(064) 99613-5073", "", "SCB3A02"),
    ("São Simão/GO", "CENTRAL", "Ailton Lopes de Araujo", "(064) 98111-0875", "", ""),
    ("São Simão/GO", "CENTRAL", "Ailton Batista De Carvalho", "(064) 98446-6132", "", ""),
    ("São Simão/GO", "CENTRAL", "Fernando Luis Pereira", "(064) 99668-2200", "", ""),
    ("São Simão/GO", "CENTRAL", "Jonathas Rodrigues Almeida...", "(064) 98435-0082", "", ""),
    ("São Simão/GO", "CENTRAL", "José Osmar da Silva", "(061) 99986-2438", "", ""),
    ("São Simão/GO", "CENTRAL", "Meirelucia Alves Rodrigues", "(064) 99664-9073", "", ""),
    ("São Simão/GO", "CENTRAL", "Perla Silva Souza", "(064) 99999-4615", "", ""),
    ("São Simão/GO", "CENTRAL", "Ricardo Mendes Moura", "(064) 99922-2515", "", ""),
    ("São Simão/GO", "CENTRAL", "Ronaldo Pereira de Rezende", "(064) 98432-8581", "", ""),
    ("São Simão/GO", "CENTRAL", "Darley Jose de O...", "(064) 99966-1198", "", ""),
    ("São Simão/GO", "CENTRAL", "Euripedes Toma...", "(064) 99966-0255", "", ""),
    # Mesa 1 — cadastros recebidos fora da lista crítica atual
    ("Goianésia/GO", "CENTRAL", "Mario Sergio dos Santos", "(062) 98467-1665", "", "PRK2J16"),
    ("Goianésia/GO", "CENTRAL", "Jorcelino De Sá", "(062) 98438-4877", "", "TFT9G31"),
    ("Ceres/GO", "CENTRAL", "Marcos Vinicius Neto", "(062) 98470-3553", "", "TLF1E37"),
    # Mesa 2 — Paulista
    # Mesa 2 — Malha Sul (primeiro bloco recebido sem cabeçalho, tratado como Reserva)
    ("Reserva/PR", "MALHA SUL", "Jose Laudenir Cavanheiro", "", "", ""),
    ("Reserva/PR", "MALHA SUL", "Nelson Beira Sperafico", "", "", ""),
    ("Reserva/PR", "MALHA SUL", "Luiz Carlos Lacerda", "", "", ""),
    ("Reserva/PR", "MALHA SUL", "Miguel Rodrigues", "", "", ""),
    ("Reserva/PR", "MALHA SUL", "José Donivir Dias", "", "", ""),
    ("Reserva/PR", "MALHA SUL", "Juliana de Souza", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Jean Carlo Gianluppi", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Paulo Sergio Araujo", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Osvaldo Gianluppi", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Thiago Vieira", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Julio Cesar Medeiro", "", "", ""),
    ("Cruz Alta/RS", "MALHA SUL", "Liliane Rosa Gianluppi", "", "", ""),
    ("Paranaguá/PR", "MALHA SUL", "Alessandro Terra Santos", "", "", ""),
    ("Paranaguá/PR", "MALHA SUL", "Francisco Matias Mareco Junior", "", "", ""),
    ("Paranaguá/PR", "MALHA SUL", "Cintia Guimaraes Nunes", "", "", ""),
    ("Paranaguá/PR", "MALHA SUL", "Jose Ricardo Klingelfus", "", "", ""),
    ("Paranaguá/PR", "MALHA SUL", "Marcos Roberto Gomes", "", "", ""),
    # Mesa 2 — Malha Sul — Corupá
    ("Corupá/SC", "MALHA SUL", "Marcia Regina Gessner", "", "", ""),
    ("Corupá/SC", "MALHA SUL", "Cristian Levy Romao Franca", "", "", ""),
    ("Corupá/SC", "MALHA SUL", "Monica Stratmann Cieply", "", "", ""),
    ("Corupá/SC", "MALHA SUL", "Jose Osnildo Henning", "", "", ""),
    ("Corupá/SC", "MALHA SUL", "Antonio Carlos Cieply", "", "", ""),
    # Cadastro recebido, mas Cacequi não é cidade crítica da lista atual.
    ("Cacequi/RS", "MALHA SUL", "Cleomar Brum Pereira", "", "", ""),
    ("Cacequi/RS", "MALHA SUL", "Jandir Murari de Lima", "", "", ""),
    ("Cacequi/RS", "MALHA SUL", "Ataliba Severo Medeiros", "", "", ""),
    ("Cacequi/RS", "MALHA SUL", "Rurick Aguiar", "", "", ""),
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

def turno_business_date(now, shift):
    """Data exibida/registrada para o turno: data corrente do calendário."""
    return now.date().isoformat()

def previous_shift_for(shift_code):
    order = ["1º TURNO", "2º TURNO", "3º TURNO"]
    if shift_code not in order:
        return None
    return order[(order.index(shift_code) - 1) % 3]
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

TURN_CARDS = [
    {
        "section": "ATENÇÃO IMEDIATA",
        "items": [
            {"titulo": "Demanda em aberto", "descricao": "Há uma demanda ativa que precisa ser assumida pelo próximo turno.", "tipo": "normal"},
            {"titulo": "Região com baixa disponibilidade", "descricao": "A disponibilidade de motoristas na região está reduzida.", "tipo": "normal"},
        ],
    },
    {
        "section": "ACOMPANHAMENTOS",
        "items": [
            {"titulo": "Motorista com jornada comprometida", "descricao": "A jornada restante pode limitar novos atendimentos ou comprometer a sequência operacional.", "tipo": "normal"},
            {"titulo": "Engrenos", "descricao": "Existe um engreno em andamento que precisa permanecer no radar do próximo turno.", "tipo": "yesno"},
            {"titulo": "Aguardando retorno", "descricao": "Há uma tratativa iniciada que ainda depende de retorno.", "tipo": "normal"},
        ],
    },
    {
        "section": "DESLOCAMENTOS",
        "items": [
            {"titulo": "Motorista deslocado", "descricao": "Registre o deslocamento realizado e deixe o contexto completo para o próximo turno.", "tipo": "deslocamento"},
        ],
    },
]


# Mantido para compatibilidade com versões antigas do banco/rotas.
QUESTIONNAIRE = {
    "OCORRÊNCIAS": [],
    "MAPEAMENTO DE REGIÕES CRÍTICAS": [],
    "PENDÊNCIAS": [],
}
QUESTION_OPTIONS = ["SIM", "NÃO"]


@app.context_processor
def inject_admin_flag():
    user = get_operator_name()
    return {"is_admin": is_admin_user(), "is_acompanhamento_user": user in ACOMPANHAMENTO_USERS, "is_focal_user": user in FOCAL_USERS}


def get_operator_name():
    # No ambiente online, o navegador não expõe o usuário do Windows.
    # Por isso usamos o operador autenticado no login como identificação
    # da pessoa que está usando o sistema.
    return session.get("operator_name") or session.get("login_user") or "Operador"


# Otimização: as checagens de estrutura do banco (CREATE TABLE IF NOT EXISTS,
# PRAGMA table_info, ALTER TABLE) só precisam rodar uma vez por processo.
# Antes rodavam a cada acesso ao banco, multiplicando as idas e voltas ao Supabase.
_SCHEMA_CHECKS_DONE = set()

def _run_once(fn):
    def wrapper(*args, **kwargs):
        if fn.__name__ in _SCHEMA_CHECKS_DONE:
            return None
        result = fn(*args, **kwargs)
        _SCHEMA_CHECKS_DONE.add(fn.__name__)
        return result
    wrapper.__name__ = fn.__name__
    return wrapper

def init_db():
    with sqlite3.connect(DB) as con:
        con.executescript("""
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
            turno_status TEXT DEFAULT 'EM_ANDAMENTO'
        );
        CREATE TABLE IF NOT EXISTS triagens (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, cidade TEXT, motorista TEXT, malha TEXT DEFAULT 'MRS', jornada TEXT, status TEXT, mostrar INTEGER DEFAULT 1, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS deslocados (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, motorista TEXT, origem TEXT, destino TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS os_sla (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, os TEXT, cliente TEXT, tipo TEXT, cidade TEXT, disparo TEXT, aceite TEXT, agendamento TEXT, chegada TEXT, resultado TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS observacoes (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, texto TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS permanencias (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, local TEXT NOT NULL, motorista TEXT, ate_horas TEXT, observacao TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS corridas_agendadas (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, os TEXT NOT NULL, cliente TEXT, regiao TEXT, horario TEXT, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS avisos_operacionais (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            texto TEXT NOT NULL,
            criado_por TEXT NOT NULL,
            criado_em TEXT NOT NULL,
            expira_em TEXT NOT NULL,
            ativo INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS ocorrencias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            turno_id INTEGER,
            operador TEXT,
            categoria TEXT NOT NULL,
            classificacao TEXT,
            os TEXT,
            data_ocorrencia TEXT,
            horario_ocorrencia TEXT,
            municipio_local TEXT,
            descricao TEXT,
            origem_destino TEXT,
            jornada_uso TEXT,
            quantidade_corridas TEXT,
            regiao TEXT,
            tipo_incidente TEXT,
            evidencias TEXT,
            criado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS questionarios (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, secao TEXT NOT NULL, pergunta TEXT NOT NULL, resposta TEXT NOT NULL, criado_em TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS motoristas (id INTEGER PRIMARY KEY AUTOINCREMENT, cliente TEXT NOT NULL, mesa TEXT, bloco TEXT, cidade TEXT NOT NULL, nome TEXT NOT NULL, telefone TEXT, carro TEXT, placa TEXT, ativo INTEGER DEFAULT 1, UNIQUE(cliente, cidade, nome));
        CREATE TABLE IF NOT EXISTS rumo_draft_cities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            turno_id INTEGER NOT NULL,
            mesa TEXT NOT NULL,
            bloco TEXT NOT NULL,
            cidade TEXT NOT NULL,
            concluida INTEGER DEFAULT 0,
            atualizado_em TEXT NOT NULL,
            UNIQUE(turno_id, mesa, cidade)
        );
        CREATE TABLE IF NOT EXISTS rumo_draft_triagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            turno_id INTEGER NOT NULL,
            mesa TEXT NOT NULL,
            bloco TEXT NOT NULL,
            cidade TEXT NOT NULL,
            motorista TEXT NOT NULL,
            jornada TEXT,
            status TEXT,
            mostrar INTEGER DEFAULT 1,
            atualizado_em TEXT NOT NULL,
            UNIQUE(turno_id, mesa, cidade, motorista)
        );
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT,
            channel_type TEXT NOT NULL, channel_key TEXT NOT NULL, message TEXT NOT NULL,
            turn_id INTEGER, is_system INTEGER DEFAULT 0, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chat_reads (
            message_id INTEGER NOT NULL, username TEXT NOT NULL, read_at TEXT NOT NULL,
            PRIMARY KEY(message_id, username)
        );
        CREATE TABLE IF NOT EXISTS user_mesas (
            username TEXT PRIMARY KEY, mesa TEXT, ativo INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS user_mesa_access (
            username TEXT NOT NULL, mesa TEXT NOT NULL, ativo INTEGER DEFAULT 1,
            PRIMARY KEY(username, mesa)
        );
        CREATE TABLE IF NOT EXISTS mesa_dinamica_ciclos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL, periodo TEXT NOT NULL, inicio_em TEXT NOT NULL,
            fim_em TEXT NOT NULL, atualizado_em TEXT NOT NULL, atualizado_por TEXT,
            salvo INTEGER DEFAULT 0, status TEXT DEFAULT 'ATIVA',
            UNIQUE(data, periodo)
        );
        CREATE TABLE IF NOT EXISTS mesa_dinamica_historico (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ciclo_id INTEGER NOT NULL UNIQUE,
            data TEXT NOT NULL, periodo TEXT NOT NULL, salvo_em TEXT NOT NULL,
            salvo_por TEXT NOT NULL, arquivado_em TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS mesa_dinamica_historico_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT, historico_id INTEGER NOT NULL,
            mesa TEXT NOT NULL, username TEXT NOT NULL,
            UNIQUE(historico_id, mesa, username)
        );
        """)


def seed_rumo_drivers():
    with sqlite3.connect(DB) as con:
        for cidade, bloco, nome, telefone, carro, placa in RUMO_DRIVER_SEED:
            if not nome:
                continue
            con.execute(
                """INSERT INTO motoristas(cliente, mesa, bloco, cidade, nome, telefone, carro, placa)
                   VALUES ('RUMO', ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(cliente, cidade, nome) DO UPDATE SET
                     mesa=excluded.mesa, bloco=excluded.bloco, telefone=COALESCE(NULLIF(excluded.telefone,''),motoristas.telefone),
                     carro=COALESCE(NULLIF(excluded.carro,''),motoristas.carro), placa=COALESCE(NULLIF(excluded.placa,''),motoristas.placa)""",
                ("MESA 1" if cidade in {c for g in RUMO_CITIES["MESA 1"].values() for c in g} or cidade in {"Goianésia/GO","Ceres/GO"} else "MESA 2", bloco, cidade, nome, telefone, carro, placa),
            )


init_db()
seed_rumo_drivers()
def seed_user_mesas():
    bindings = {
        "Bárbara":["MESA 1"],
        "Nohanna":["MESA 2"],
        "Fábio":["MESA 3"],
        "Silveira":["MESA 4"],
        "Carlos Eduardo":["MESA 5"],
        # Gio é folguista e pode atuar em qualquer mesa.
        "Gio":["MESA 1","MESA 2","MESA 3","MESA 4","MESA 5"],
        # Alisson possui acesso a todas as mesas e a todos os canais do CCO.
        "Alisson":["MESA 1","MESA 2","MESA 3","MESA 4","MESA 5"]
    }
    with sqlite3.connect(DB) as con:
        for username, mesas in bindings.items():
            # Mantém compatibilidade com a tabela antiga (uma mesa principal).
            con.execute("INSERT OR IGNORE INTO user_mesas(username, mesa, ativo) VALUES (?,?,1)", (username, mesas[0]))
            for mesa in mesas:
                con.execute("INSERT OR IGNORE INTO user_mesa_access(username, mesa, ativo) VALUES (?,?,1)", (username, mesa))
seed_user_mesas()



def migrate_db():
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT,
            channel_type TEXT NOT NULL, channel_key TEXT NOT NULL, message TEXT NOT NULL,
            turn_id INTEGER, is_system INTEGER DEFAULT 0, created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS chat_reads (
            message_id INTEGER NOT NULL, username TEXT NOT NULL, read_at TEXT NOT NULL,
            PRIMARY KEY(message_id, username)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS user_mesas (
            username TEXT PRIMARY KEY, mesa TEXT, ativo INTEGER DEFAULT 1
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS user_mesa_access (
            username TEXT NOT NULL, mesa TEXT NOT NULL, ativo INTEGER DEFAULT 1,
            PRIMARY KEY(username, mesa)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS mesa_dinamica_ciclos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, periodo TEXT NOT NULL,
            inicio_em TEXT NOT NULL, fim_em TEXT NOT NULL, atualizado_em TEXT NOT NULL,
            atualizado_por TEXT, salvo INTEGER DEFAULT 0, status TEXT DEFAULT 'ATIVA',
            UNIQUE(data, periodo)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS mesa_dinamica_historico (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ciclo_id INTEGER NOT NULL UNIQUE,
            data TEXT NOT NULL, periodo TEXT NOT NULL, salvo_em TEXT NOT NULL,
            salvo_por TEXT NOT NULL, arquivado_em TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS mesa_dinamica_historico_itens (
            id INTEGER PRIMARY KEY AUTOINCREMENT, historico_id INTEGER NOT NULL,
            mesa TEXT NOT NULL, username TEXT NOT NULL,
            UNIQUE(historico_id, mesa, username)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS mesa_dinamica (
            data TEXT NOT NULL, username TEXT NOT NULL, mesa TEXT NOT NULL,
            atualizado_por TEXT NOT NULL, atualizado_em TEXT NOT NULL,
            PRIMARY KEY(data, username, mesa)
        )""")
        # Migração: versões anteriores usavam (data, username) como chave única.
        # A dinâmica atual permite o mesmo analista em várias mesas no mesmo dia.
        dyn_cols = [r[1] for r in con.execute("PRAGMA table_info(mesa_dinamica)").fetchall()]
        dyn_pk = [r for r in con.execute("PRAGMA table_info(mesa_dinamica)").fetchall() if r[5]]
        if dyn_pk and len(dyn_pk) == 2 and any(r[1] == "username" and r[5] == 2 for r in dyn_pk):
            con.execute("ALTER TABLE mesa_dinamica RENAME TO mesa_dinamica_old")
            con.execute("""CREATE TABLE mesa_dinamica (
                data TEXT NOT NULL, username TEXT NOT NULL, mesa TEXT NOT NULL,
                atualizado_por TEXT NOT NULL, atualizado_em TEXT NOT NULL,
                PRIMARY KEY(data, username, mesa)
            )""")
            con.execute("""INSERT OR IGNORE INTO mesa_dinamica(data,username,mesa,atualizado_por,atualizado_em)
                           SELECT data,username,mesa,atualizado_por,atualizado_em FROM mesa_dinamica_old""")
            con.execute("DROP TABLE mesa_dinamica_old")
        con.execute("CREATE TABLE IF NOT EXISTS motoristas (id INTEGER PRIMARY KEY AUTOINCREMENT, cliente TEXT NOT NULL, mesa TEXT, bloco TEXT, cidade TEXT NOT NULL, nome TEXT NOT NULL, telefone TEXT, carro TEXT, placa TEXT, ativo INTEGER DEFAULT 1, UNIQUE(cliente, cidade, nome))")
        con.execute("CREATE TABLE IF NOT EXISTS permanencias (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, local TEXT NOT NULL, motorista TEXT, ate_horas TEXT, observacao TEXT, criado_em TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS corridas_agendadas (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, os TEXT NOT NULL, cliente TEXT, regiao TEXT, horario TEXT, criado_em TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS avisos_operacionais (id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL, criado_por TEXT NOT NULL, criado_em TEXT NOT NULL, expira_em TEXT NOT NULL, ativo INTEGER DEFAULT 1)")
        cols = [r[1] for r in con.execute("PRAGMA table_info(triagens)").fetchall()]
        if "malha" not in cols:
            con.execute("ALTER TABLE triagens ADD COLUMN malha TEXT DEFAULT 'MRS'")
        turn_cols = [r[1] for r in con.execute("PRAGMA table_info(turnos)").fetchall()]
        if "operador" not in turn_cols:
            con.execute("ALTER TABLE turnos ADD COLUMN operador TEXT")
        if "troca_enviada" not in turn_cols:
            con.execute("ALTER TABLE turnos ADD COLUMN troca_enviada INTEGER DEFAULT 0")
        for col, definition in [
            ("passagem_finalizada_em", "TEXT"),
            ("triagem_finalizada_em", "TEXT"),
            ("turno_finalizado_em", "TEXT"),
            ("entregue_em", "TEXT"),
            ("recebido_por", "TEXT"),
            ("recebido_em", "TEXT"),
            ("turno_status", "TEXT DEFAULT 'EM_ANDAMENTO'"),
        ]:
            if col not in turn_cols:
                con.execute(f"ALTER TABLE turnos ADD COLUMN {col} {definition}")
        # Migração das estruturas da triagem consolidada da Rumo para bancos
        # já existentes (ex.: banco persistente do Render).
        con.execute("""CREATE TABLE IF NOT EXISTS rumo_draft_cities (
            id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL,
            bloco TEXT NOT NULL, cidade TEXT NOT NULL, concluida INTEGER DEFAULT 0,
            atualizado_em TEXT NOT NULL, UNIQUE(turno_id, mesa, cidade)
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS rumo_draft_triagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL,
            bloco TEXT NOT NULL, cidade TEXT NOT NULL, motorista TEXT NOT NULL, jornada TEXT,
            status TEXT, mostrar INTEGER DEFAULT 1, atualizado_em TEXT NOT NULL,
            UNIQUE(turno_id, mesa, cidade, motorista)
        )""")
        q_cols = [r[1] for r in con.execute("PRAGMA table_info(questionarios)").fetchall()]
        if "criado_em" not in q_cols:
            con.execute("ALTER TABLE questionarios ADD COLUMN criado_em TEXT")
            con.execute("UPDATE questionarios SET criado_em = COALESCE(criado_em, datetime('now'))")


migrate_db()


@_run_once
def ensure_chat_schema():
    """Garante que bancos antigos do portal tenham todas as colunas/tabelas do Chat."""
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT,
            channel_type TEXT NOT NULL, channel_key TEXT NOT NULL, message TEXT NOT NULL,
            turn_id INTEGER, is_system INTEGER DEFAULT 0, created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS chat_reads (
            message_id INTEGER NOT NULL, username TEXT NOT NULL, read_at TEXT NOT NULL,
            PRIMARY KEY(message_id, username)
        )""")
        cols={r[1] for r in con.execute("PRAGMA table_info(chat_messages)").fetchall()}
        additions={
            "recipient":"TEXT",
            "channel_type":"TEXT DEFAULT 'MESA'",
            "channel_key":"TEXT DEFAULT 'MESA 1'",
            "message":"TEXT DEFAULT ''",
            "turn_id":"INTEGER",
            "is_system":"INTEGER DEFAULT 0",
            "created_at":"TEXT DEFAULT ''",
        }
        for col,definition in additions.items():
            if col not in cols:
                con.execute(f"ALTER TABLE chat_messages ADD COLUMN {col} {definition}")
        read_cols={r[1] for r in con.execute("PRAGMA table_info(chat_reads)").fetchall()}
        for col,definition in {"message_id":"INTEGER", "username":"TEXT", "read_at":"TEXT DEFAULT ''"}.items():
            if col not in read_cols:
                con.execute(f"ALTER TABLE chat_reads ADD COLUMN {col} {definition}")


def get_db():
    ensure_chat_schema()
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


@app.context_processor
def inject_globals():
    return {"current_year": now_local().year, "operator_name": get_operator_name(), "signature_file": OPERATOR_NAMES.get(get_operator_name()), "is_admin": is_admin_user()}

@app.before_request
def require_login():
    # Rotas públicas mínimas: login e arquivos estáticos.
    if request.endpoint in {"login", "static"}:
        return
    if not session.get("logged_in"):
        return redirect(url_for("login"))



@_run_once
def ensure_notifications_tables():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            kind TEXT NOT NULL DEFAULT 'INFO',
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            target_type TEXT NOT NULL DEFAULT 'ALL',
            target_value TEXT,
            link TEXT,
            read_by TEXT
        )
    """)
    conn.commit()
    conn.close()

def _notification_read_set(value):
    if not value:
        return set()
    return {x.strip() for x in str(value).split(",") if x.strip()}

def create_notification(kind, title, message, target_type="ALL", target_value=None, link=None, read_for=None):
    ensure_notifications_tables()
    conn = get_db()
    read_by = str(read_for or "").strip()
    cur = conn.execute(
        "INSERT INTO notifications (created_at, kind, title, message, target_type, target_value, link, read_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (datetime.now().isoformat(timespec="seconds"), kind, title, message, target_type, target_value, link, read_by)
    )
    conn.commit()
    nid = cur.lastrowid
    conn.close()
    return nid

def get_visible_notifications(username):
    ensure_notifications_tables()
    username = str(username or "").strip()
    conn = get_db()
    rows = conn.execute(
        "SELECT id, created_at, kind, title, message, target_type, target_value, link, read_by "
        "FROM notifications ORDER BY id DESC LIMIT 150"
    ).fetchall()
    conn.close()

    is_global_admin = username.lower() in {"alisson", "supervisão"}
    visible = []
    for r in rows:
        nid, created_at, kind, title, message, target_type, target_value, link, read_by = r
        ok = target_type == "ALL"
        if target_type == "USER":
            ok = str(target_value or "").strip().lower() == username.lower()
        elif target_type == "MESA":
            # A Central de Notificações é global: qualquer usuário autenticado
            # pode visualizar eventos operacionais, independentemente da mesa
            # em que esteja alocado na dinâmica do dia. O campo target_value
            # continua preservando a mesa de origem para filtro/contexto.
            ok = True
        if ok:
            rs = _notification_read_set(read_by)
            visible.append({
                "id": nid, "created_at": created_at, "kind": kind,
                "title": title, "message": message,
                "target_type": target_type, "target_value": target_value,
                "link": link, "read": username in rs
            })
    return visible

def mark_notification_read(notification_id, username):
    ensure_notifications_tables()
    conn = get_db()
    row = conn.execute("SELECT read_by FROM notifications WHERE id=?", (notification_id,)).fetchone()
    if not row:
        conn.close()
        return False
    users = _notification_read_set(row[0])
    users.add(str(username or "").strip())
    conn.execute("UPDATE notifications SET read_by=? WHERE id=?", (",".join(sorted(users)), notification_id))
    conn.commit()
    conn.close()
    return True


@app.route('/notificacoes')
def notificacoes():
    username = session.get("usuario") or session.get("user") or session.get("username") or session.get("login_user") or session.get("operator_name")
    if not username:
        return jsonify({"ok": False, "error": "Não autenticado"}), 401
    items = get_visible_notifications(username)
    return jsonify({"ok": True, "items": items, "unread": sum(1 for x in items if not x["read"])})

@app.route('/notificacoes/<int:notification_id>/ler', methods=['POST'])
def notificacoes_ler(notification_id):
    username = session.get("usuario") or session.get("user") or session.get("username") or session.get("login_user") or session.get("operator_name")
    if not username:
        return jsonify({"ok": False, "error": "Não autenticado"}), 401
    return jsonify({"ok": mark_notification_read(notification_id, username)})

@app.route('/notificacoes/ler-todas', methods=['POST'])
def notificacoes_ler_todas():
    username = session.get("usuario") or session.get("user") or session.get("username") or session.get("login_user") or session.get("operator_name")
    if not username:
        return jsonify({"ok": False, "error": "Não autenticado"}), 401
    ensure_notifications_tables()
    items = get_visible_notifications(username)
    for item in items:
        if not item["read"]:
            mark_notification_read(item["id"], username)
    return jsonify({"ok": True})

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


SHIFT_WINDOWS = [
    {"code":"1º TURNO", "label":"MANHÃ", "start":"06:40", "end":"14:50"},
    {"code":"2º TURNO", "label":"TARDE", "start":"15:00", "end":"22:50"},
    {"code":"3º TURNO", "label":"MADRUGADA", "start":"23:00", "end":"06:40"},
]

def get_current_shift(now=None):
    """Return the operational shift for the real São Paulo clock.

    There are intentional gaps between 14:50–15:00 and 22:50–23:00.
    The 3rd shift crosses midnight and remains active until 06:40.
    """
    now = now or now_local()
    current = now.time()
    from datetime import time
    if time(6, 40) <= current <= time(14, 50):
        return SHIFT_WINDOWS[0]
    if time(15, 0) <= current <= time(22, 50):
        return SHIFT_WINDOWS[1]
    if current >= time(23, 0) or current < time(6, 40):
        return SHIFT_WINDOWS[2]
    return None

@_run_once
def ensure_turno_periodo_column():
    with sqlite3.connect(DB) as con:
        cols = {r[1] for r in con.execute("PRAGMA table_info(turnos)").fetchall()}
        if "periodo" not in cols: con.execute("ALTER TABLE turnos ADD COLUMN periodo TEXT")

@app.route("/")
def dashboard():
    ensure_turno_periodo_column()
    now = now_local(); operator = get_operator_name(); current_shift = get_current_shift(now)
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row
        last = con.execute("SELECT * FROM turnos ORDER BY id DESC LIMIT 1").fetchone()
        total_os = con.execute("SELECT COUNT(*) n FROM os_sla").fetchone()["n"]
        total_triagem = con.execute("SELECT COUNT(*) n FROM triagens").fetchone()["n"]
        total_deslocados = con.execute("SELECT COUNT(*) n FROM deslocados").fetchone()["n"]
        active_turn = None
        if current_shift:
            shift_date = turno_business_date(now, current_shift)
            active_turn = con.execute(
                """SELECT * FROM turnos
                   WHERE operador=? AND data=? AND periodo=?
                     AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM')
                   ORDER BY id DESC LIMIT 1""",
                (operator, shift_date, current_shift["code"]),
            ).fetchone()
        shift_cards=[]
        for sh in SHIFT_WINDOWS:
            d=turno_business_date(now, sh)
            row=con.execute("SELECT * FROM turnos WHERE data=? AND periodo=? ORDER BY id DESC LIMIT 1",(d,sh["code"])).fetchone()
            shift_cards.append({"code":sh["code"],"label":sh["label"],"start":sh["start"],"end":sh["end"],"row":row,"is_current":bool(current_shift and current_shift["code"]==sh["code"])})
            pending_passages = []
        if current_shift:
            prev_code = previous_shift_for(current_shift["code"])
            prev_now = now
            if current_shift["code"] == "1º TURNO":
                prev_date = (now.date() - timedelta(days=1)).isoformat()
            else:
                prev_date = now.date().isoformat()
            pending_passages = con.execute(
                """SELECT * FROM turnos
                   WHERE data=? AND periodo=? AND turno_status='AGUARDANDO_RECEBIMENTO'
                   ORDER BY id DESC""",
                (prev_date, prev_code),
            ).fetchall()
    return render_template(
        "dashboard.html",
        last=last, total_os=total_os, total_triagem=total_triagem,
        total_deslocados=total_deslocados, operator_name=operator,
        current_shift=current_shift, shift_cards=shift_cards,
        active_turn=active_turn, pending_passages=pending_passages,
        is_admin=is_admin_user(), mesa_dinamica=current_mesa_dinamica_dashboard()
    )



def _mesa_ciclo_fim(now, shift):
    """Calcula o fim real do turno atual para a validade da dinâmica."""
    from datetime import datetime, time
    end_h, end_m = map(int, shift["end"].split(":"))
    end_date = now.date()
    if shift["code"] == "3º TURNO" and now.time() >= time(23, 0):
        end_date = end_date + timedelta(days=1)
    return datetime.combine(end_date, time(end_h, end_m))


def _archive_expired_mesa_ciclos(now=None):
    """Ao virar o turno, transforma a dinâmica salva em histórico e encerra o ciclo."""
    now = now or now_local()
    now_iso = now.isoformat(timespec="seconds")
    with get_db() as con:
        expired = con.execute(
            "SELECT * FROM mesa_dinamica_ciclos WHERE status='ATIVA' AND fim_em<=?",
            (now_iso,),
        ).fetchall()
        for ciclo in expired:
            if ciclo["salvo"]:
                cur = con.execute(
                    "SELECT 1 FROM mesa_dinamica_historico WHERE ciclo_id=?",
                    (ciclo["id"],),
                ).fetchone()
                if not cur:
                    cur = con.execute(
                        "INSERT INTO mesa_dinamica_historico(ciclo_id,data,periodo,salvo_em,salvo_por,arquivado_em) VALUES(?,?,?,?,?,?)",
                        (ciclo["id"], ciclo["data"], ciclo["periodo"], ciclo["atualizado_em"], ciclo["atualizado_por"] or "Alisson", now_iso),
                    )
                    hid = cur.lastrowid
                    rows = con.execute(
                        "SELECT mesa, username FROM mesa_dinamica WHERE data=?",
                        (ciclo["data"],),
                    ).fetchall()
                    for row in rows:
                        con.execute(
                            "INSERT OR IGNORE INTO mesa_dinamica_historico_itens(historico_id,mesa,username) VALUES(?,?,?)",
                            (hid, row["mesa"], row["username"]),
                        )
            con.execute("UPDATE mesa_dinamica_ciclos SET status='HISTORICO' WHERE id=?", (ciclo["id"],))
            con.execute("DELETE FROM mesa_dinamica WHERE data=?", (ciclo["data"],))


def ensure_daily_mesa_dinamica(data=None):
    """Garante uma dinâmica para o turno atual; ela só aparece como oficial após SALVAR."""
    now = now_local()
    _archive_expired_mesa_ciclos(now)
    shift = get_current_shift(now)
    if not shift:
        return
    data = data or now.strftime("%Y-%m-%d")
    fim = _mesa_ciclo_fim(now, shift)
    now_iso = now.isoformat(timespec="seconds")
    with get_db() as con:
        ciclo = con.execute(
            "SELECT * FROM mesa_dinamica_ciclos WHERE data=? AND periodo=?",
            (data, shift["code"]),
        ).fetchone()
        if ciclo and ciclo["status"] == "ATIVA":
            return
        con.execute(
            "INSERT OR IGNORE INTO mesa_dinamica_ciclos(data,periodo,inicio_em,fim_em,atualizado_em,atualizado_por,salvo,status) VALUES(?,?,?,?,?,?,0,'ATIVA')",
            (data, shift["code"], now_iso, fim.isoformat(timespec="seconds"), now_iso, "SISTEMA"),
        )
        # Só a primeira abertura do ciclo recebe a distribuição-base.
        exists = con.execute("SELECT COUNT(*) n FROM mesa_dinamica WHERE data=?", (data,)).fetchone()["n"]
        if exists == 0:
            for username in DISTRIBUTABLE_OPERATORS:
                rows = con.execute(
                    "SELECT mesa FROM user_mesa_access WHERE username=? AND ativo=1 AND mesa IS NOT NULL ORDER BY mesa",
                    (username,),
                ).fetchall()
                if not rows:
                    rows = con.execute(
                        "SELECT mesa FROM user_mesas WHERE username=? AND ativo=1 AND mesa IS NOT NULL",
                        (username,),
                    ).fetchall()
                for row in rows:
                    con.execute(
                        "INSERT OR IGNORE INTO mesa_dinamica(data,username,mesa,atualizado_por,atualizado_em) VALUES(?,?,?,?,?)",
                        (data, username, row["mesa"], "SISTEMA", now_iso),
                    )
        con.execute("DELETE FROM mesa_dinamica WHERE data=? AND username=?", (data, "Alisson"))


def daily_mesa_assignment(username, data=None):
    data = data or now_local().strftime("%Y-%m-%d")
    ensure_daily_mesa_dinamica(data)
    with get_db() as con:
        rows = con.execute("SELECT mesa FROM mesa_dinamica WHERE data=? AND username=? ORDER BY mesa", (data, username)).fetchall()
    return [r["mesa"] for r in rows]


def daily_mesa_map(data=None):
    data = data or now_local().strftime("%Y-%m-%d")
    ensure_daily_mesa_dinamica(data)
    with get_db() as con:
        rows = con.execute("SELECT username, mesa FROM mesa_dinamica WHERE data=? ORDER BY username, mesa", (data,)).fetchall()
    result = {}
    for r in rows:
        result.setdefault(r["username"], []).append(r["mesa"])
    return result


def current_mesa_dinamica_dashboard():
    now = now_local()
    _archive_expired_mesa_ciclos(now)
    shift = get_current_shift(now)
    if not shift:
        return None
    data = now.strftime("%Y-%m-%d")
    ensure_daily_mesa_dinamica(data)
    with get_db() as con:
        ciclo = con.execute(
            "SELECT * FROM mesa_dinamica_ciclos WHERE data=? AND periodo=? AND status='ATIVA' AND salvo=1",
            (data, shift["code"]),
        ).fetchone()
        if not ciclo:
            return None
        rows = con.execute("SELECT mesa, username FROM mesa_dinamica WHERE data=? ORDER BY mesa, username", (data,)).fetchall()
    mesas = {f"MESA {i}": [] for i in range(1, 6)}
    for r in rows:
        if r["mesa"] in mesas:
            mesas[r["mesa"]].append(r["username"])
    return {"data": data, "periodo": shift["code"], "fim_em": ciclo["fim_em"], "salvo_em": ciclo["atualizado_em"], "salvo_por": ciclo["atualizado_por"], "mesas": mesas}


def mesa_dinamica_historico():
    with get_db() as con:
        rows = con.execute(
            "SELECT h.*, COUNT(i.id) AS total_itens FROM mesa_dinamica_historico h LEFT JOIN mesa_dinamica_historico_itens i ON i.historico_id=h.id GROUP BY h.id ORDER BY h.data DESC, h.arquivado_em DESC"
        ).fetchall()
        return rows


def mesa_dinamica_historico_detalhe(hid):
    with get_db() as con:
        hist = con.execute("SELECT * FROM mesa_dinamica_historico WHERE id=?", (hid,)).fetchone()
        if not hist:
            return None, {}
        rows = con.execute("SELECT mesa, username FROM mesa_dinamica_historico_itens WHERE historico_id=? ORDER BY mesa, username", (hid,)).fetchall()
    mesas = {f"MESA {i}": [] for i in range(1, 6)}
    for r in rows:
        if r["mesa"] in mesas:
            mesas[r["mesa"]].append(r["username"])
    return hist, mesas


def current_user_mesas(username=None):
    username = username or get_operator_name()
    with get_db() as con:
        rows=con.execute(
            """SELECT mesa FROM user_mesa_access WHERE username=? AND ativo=1
               UNION SELECT mesa FROM user_mesas WHERE username=? AND ativo=1 AND mesa IS NOT NULL
               ORDER BY mesa""", (username, username)).fetchall()
    return [r["mesa"] for r in rows if r["mesa"]]

def current_user_mesa(username=None):
    mesas=current_user_mesas(username)
    return mesas[0] if mesas else None

def _chat_users(con, username):
    data = now_local().strftime("%Y-%m-%d")
    # A dinâmica do dia é informativa no chat; o acesso aos canais continua livre.
    rows = con.execute(
        """SELECT u.username,
                  COALESCE(REPLACE(GROUP_CONCAT(DISTINCT d.mesa), ',', ' · '), u.mesa) AS mesa
           FROM user_mesas u
           LEFT JOIN mesa_dinamica d ON d.username=u.username AND d.data=?
           WHERE u.ativo=1 AND u.username<>?
           GROUP BY u.username, u.mesa
           ORDER BY u.username""", (data, username)).fetchall()
    return rows

@app.route("/mesas")
def mesas():
    user = get_operator_name()
    ensure_daily_mesa_dinamica()
    return render_template(
        "mesas.html",
        operator_name=user,
        operators=DISTRIBUTABLE_OPERATORS,
        mesa_assignment=daily_mesa_map(),
        is_focal=(user in FOCAL_USERS),
        current_dynamic=current_mesa_dinamica_dashboard(),
        history=mesa_dinamica_historico(),
    )


@app.get("/mesas/historico/<int:hid>")
def mesas_historico_detalhe(hid):
    hist, assignments = mesa_dinamica_historico_detalhe(hid)
    if not hist:
        return redirect(url_for("mesas"))
    return render_template("mesas_historico_detalhe.html", operator_name=get_operator_name(), history_item=hist, assignments=assignments)


@app.route("/chat")
def chat():
    user=get_operator_name()
    # Gio é folguista e deve ter acesso direto a todos os canais.
    # Todos os demais analistas também podem visualizar os canais das mesas.
    mesas=[f"MESA {i}" for i in range(1,6)]
    ensure_daily_mesa_dinamica()
    with get_db() as con:
        users=[dict(x) for x in _chat_users(con,user)]
        if mesas:
            marks=','.join('?'*len(mesas))
            unread=con.execute(f"""SELECT COUNT(*) n FROM chat_messages m
                LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
                WHERE r.message_id IS NULL AND m.sender<>?
                AND (m.channel_type='GERAL' OR (m.channel_type='MESA' AND m.channel_key IN ({marks}))
                     OR (m.channel_type='PRIVADA' AND m.recipient=?))""", [user,user,*mesas,user]).fetchone()["n"]
        else:
            unread=con.execute("""SELECT COUNT(*) n FROM chat_messages m
                LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
                WHERE r.message_id IS NULL AND m.sender<>?
                AND (m.channel_type='GERAL' OR (m.channel_type='PRIVADA' AND m.recipient=?))""", (user,user,user)).fetchone()["n"]
    return render_template("chat.html", users=users, user_mesas=mesas, user_mesa=(mesas[0] if mesas else None), unread=unread, operator_name=user, mesa_assignment=daily_mesa_map(), operators=DISTRIBUTABLE_OPERATORS)

@app.get("/chat/dinamica")
def chat_dinamica():
    ensure_daily_mesa_dinamica()
    data = now_local().strftime("%Y-%m-%d")
    with get_db() as con:
        rows = con.execute("SELECT username, mesa FROM mesa_dinamica WHERE data=? ORDER BY username", (data,)).fetchall()
    assignments = {f"MESA {i}": [] for i in range(1,6)}
    for r in rows:
        if r["mesa"] in assignments:
            assignments[r["mesa"]].append(r["username"])
    return jsonify({"ok": True, "data": data, "assignments": assignments})

@app.post("/chat/dinamica/salvar")
def chat_dinamica_salvar():
    if get_operator_name() != "Alisson":
        return jsonify({"ok": False, "error": "Acesso restrito."}), 403
    payload = request.get_json(silent=True) or {}
    assignments = payload.get("assignments") or {}
    mesas = {f"MESA {i}" for i in range(1,6)}
    for mesa, users in assignments.items():
        if mesa not in mesas or not isinstance(users, list):
            return jsonify({"ok": False, "error": "Configuração de mesa inválida."}), 400
        if len(users) != len(set(users)):
            return jsonify({"ok": False, "error": "Há analista duplicado dentro da mesma mesa."}), 400
        for username in users:
            if username not in DISTRIBUTABLE_OPERATORS:
                return jsonify({"ok": False, "error": "Analista inválido ou não distribuível."}), 400
    data = now_local().strftime("%Y-%m-%d")
    now = now_local().isoformat(timespec="seconds")
    shift = get_current_shift(now_local())
    if not shift:
        return jsonify({"ok": False, "error": "Não há turno operacional ativo neste momento."}), 400
    with get_db() as con:
        con.execute("DELETE FROM mesa_dinamica WHERE data=?", (data,))
        for mesa, users in assignments.items():
            for username in users:
                con.execute(
                    "INSERT INTO mesa_dinamica(data,username,mesa,atualizado_por,atualizado_em) VALUES(?,?,?,?,?)",
                    (data, username, mesa, "Alisson", now)
                )
        con.execute(
            "UPDATE mesa_dinamica_ciclos SET salvo=1, atualizado_em=?, atualizado_por='Alisson', status='ATIVA' WHERE data=? AND periodo=?",
            (now, data, shift["code"]),
        )
    return jsonify({"ok": True, "data": data, "periodo": shift["code"], "fim_em": _mesa_ciclo_fim(now_local(), shift).isoformat(timespec="seconds"), "assignments": assignments})


@app.get("/chat/messages")
def chat_messages():
    ensure_chat_schema()
    user=get_operator_name(); kind=request.args.get("kind","MESA").upper(); key=request.args.get("key","")
    mesas=[f"MESA {i}" for i in range(1,6)]
    if kind=="MESA":
        if key not in mesas: return jsonify([]),403
        where="m.channel_type='MESA' AND m.channel_key=?"; params=[key]
    elif kind=="GERAL":
        key="CCO"; where="m.channel_type='GERAL'"; params=[]
    elif kind=="PRIVADA":
        if not key or key==user: return jsonify([])
        where="m.channel_type='PRIVADA' AND ((m.sender=? AND m.recipient=?) OR (m.sender=? AND m.recipient=?))"
        params=[user,key,key,user]
    else: return jsonify([])
    with get_db() as con:
        rows=con.execute(f"""SELECT m.*,CASE WHEN r.message_id IS NULL THEN 0 ELSE 1 END lida
            FROM chat_messages m LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
            WHERE {where} ORDER BY m.id DESC LIMIT 100""",[user]+params).fetchall()
    return jsonify([dict(x) for x in reversed(rows)])

@app.post("/chat/send")
def chat_send():
    ensure_chat_schema()
    user=get_operator_name(); msg=request.form.get("message","").strip(); kind=request.form.get("kind","MESA").upper(); key=request.form.get("key","").strip()
    if not msg: return jsonify({"ok":False,"error":"Mensagem vazia."}),400
    mesas=[f"MESA {i}" for i in range(1,6)]
    if kind=="MESA":
        if key not in mesas:return jsonify({"ok":False,"error":"Canal de mesa inválido."}),403
        recipient=None
    elif kind=="GERAL": key="CCO"; recipient=None
    elif kind=="PRIVADA":
        if not key or key==user:return jsonify({"ok":False,"error":"Destinatário inválido."}),400
        recipient=key; key="PRIVADA"
    else:return jsonify({"ok":False,"error":"Canal inválido."}),400
    now=now_local().isoformat(timespec="seconds")
    with get_db() as con:
        cur=con.execute("""INSERT INTO chat_messages(sender,recipient,channel_type,channel_key,message,created_at)
                           VALUES(?,?,?,?,?,?)""",(user,recipient,kind,key,msg,now))
        message_id=cur.lastrowid

    # Toda nova mensagem também gera uma notificação na Central,
    # apontando diretamente para o canal/conversa correspondente.
    if kind == "MESA":
        create_notification(
            "CHAT",
            f"Nova mensagem · {key}",
            f"{user}: {msg}",
            target_type="MESA",
            target_value=key,
            link=f"/chat?kind=MESA&key={quote(key)}"
        )
    elif kind == "PRIVADA":
        create_notification(
            "CHAT",
            f"Nova mensagem de {user}",
            msg,
            target_type="USER",
            target_value=recipient,
            link=f"/chat?kind=PRIVADA&key={quote(user)}"
        )
    else:  # GERAL
        create_notification(
            "CHAT",
            "Nova mensagem · CCO — GERAL",
            f"{user}: {msg}",
            target_type="ALL",
            link="/chat?kind=GERAL&key=CCO"
        )

    return jsonify({"ok":True,"id":message_id})

@app.post("/chat/read")
def chat_read():
    ensure_chat_schema()
    user=get_operator_name(); now=now_local().isoformat(timespec="seconds")
    with get_db() as con:
        for raw in request.form.getlist("message_id"):
            try: mid=int(raw)
            except ValueError: continue
            con.execute("INSERT OR IGNORE INTO chat_reads(message_id,username,read_at) VALUES(?,?,?)",(mid,user,now))
    return jsonify({"ok":True})

@app.get("/chat/unread_sources")
def chat_unread_sources():
    ensure_chat_schema()
    user=get_operator_name(); mesas=[f"MESA {i}" for i in range(1,6)]
    with get_db() as con:
        rows=con.execute(f"""SELECT m.id,m.sender,m.channel_type,m.channel_key,m.created_at
            FROM chat_messages m
            LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
            WHERE r.message_id IS NULL AND m.sender<>?
            AND (m.channel_type='GERAL' OR (m.channel_type='MESA' AND m.channel_key IN ({','.join('?'*len(mesas))}))
                 OR (m.channel_type='PRIVADA' AND m.recipient=?))
            ORDER BY m.id DESC""", (user,user,*mesas,user)).fetchall()
    sources={}
    for r in rows:
        if r['channel_type']=='MESA':
            kind='MESA'; key=r['channel_key']; label=r['channel_key']; icon='🏢'
        elif r['channel_type']=='GERAL':
            kind='GERAL'; key='CCO'; label='CCO — GERAL'; icon='📢'
        else:
            kind='PRIVADA'; key=r['sender']; label=r['sender']; icon='💬'
        sk=f"{kind}:{key}"
        if sk not in sources:
            sources[sk]={"kind":kind,"key":key,"label":label,"icon":icon,"count":0,"latest_id":r['id'],"sender":r['sender'],"created_at":r['created_at']}
        sources[sk]["count"]+=1
    return jsonify({"ok":True,"total":len(rows),"sources":list(sources.values())})

@app.get("/chat/unread")
def chat_unread():
    ensure_chat_schema()
    user=get_operator_name(); mesas=[f"MESA {i}" for i in range(1,6)]
    with get_db() as con:
        if mesas:
            marks=','.join('?'*len(mesas))
            n=con.execute(f"""SELECT COUNT(*) n FROM chat_messages m
              LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
              WHERE r.message_id IS NULL AND m.sender<>?
              AND (m.channel_type='GERAL' OR (m.channel_type='MESA' AND m.channel_key IN ({marks}))
                   OR (m.channel_type='PRIVADA' AND m.recipient=?))""",(user,user,*mesas,user)).fetchone()["n"]
        else:
            n=con.execute("""SELECT COUNT(*) n FROM chat_messages m
              LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
              WHERE r.message_id IS NULL AND m.sender<>?
              AND (m.channel_type='GERAL' OR (m.channel_type='PRIVADA' AND m.recipient=?))""",(user,user,user)).fetchone()["n"]
    return jsonify({"unread":n})

def notify_mesa_passage(turno_id):
    now=now_local().isoformat(timespec="seconds")
    with get_db() as con:
        t=con.execute("SELECT * FROM turnos WHERE id=?",(turno_id,)).fetchone()
        if not t or not t["mesa"]: return
        msg=(f"🟠 NOVA PASSAGEM DE TURNO\n{t['mesa']} · {t['periodo'] or 'TURNO'} · "
             f"{t['data'][8:10]}/{t['data'][5:7]}/{t['data'][:4]}\n"
             f"{t['operador']} disponibilizou uma nova passagem.\n"
             f"ABRA A VISIBILIDADE PARA LER E ASSUMIR.")
        con.execute("""INSERT INTO chat_messages(sender,channel_type,channel_key,message,turn_id,is_system,created_at)
                       VALUES(?,?,?,?,?,1,?)""",("ATZ TURNO","MESA",t["mesa"],msg,turno_id,now))
    # A notificação nasce NÃO LIDA para todos os usuários que podem vê-la,
    # inclusive para o operador que gerou o evento. O badge só diminui quando
    # o usuário abre/clica na notificação ou usa "marcar todas como lidas".
    create_notification(
        "PASSAGENS",
        "Nova passagem de turno",
        f'{t["mesa"]} · {t["periodo"] or "TURNO"} · {t["operador"]} disponibilizou uma nova passagem.',
        target_type="MESA",
        target_value=t["mesa"],
        link="/turnos"
    )

@app.route("/sla")
def sla():
    return render_template("sla.html")

def _parse_time(value):
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    return None

@app.route("/sla/calcular", methods=["POST"])
def calcular_sla():
    cliente = request.form.get("cliente", "").strip().upper()
    tipo = request.form.get("tipo", "Eventual").strip()
    os_num = request.form.get("os", "").strip()
    cidade = request.form.get("cidade", "").strip()
    disparo = request.form.get("disparo", "").strip()
    aceite = request.form.get("aceite", "").strip()
    agendamento = request.form.get("agendamento", "").strip()
    chegada = request.form.get("chegada", "").strip()
    nc = request.form.get("nc") == "on"
    sla_raw = request.form.get("sla_minutos", "").strip()
    sla_minutos = int(sla_raw) if sla_raw.isdigit() else None

    resultado = "N/C"
    detalhe = "Cidade fora da base / sem motorista da empresa."
    deadline = "—"
    margem = "—"

    chegada_dt = _parse_time(chegada)
    if not os_num or not cidade:
        resultado = "PREENCHIMENTO INCOMPLETO"
        detalhe = "Informe a OS e a cidade/origem."
    elif nc:
        resultado = "N/C"
    elif tipo == "Eventual":
        inicio = _parse_time(disparo)
        if not inicio or not chegada_dt or sla_minutos is None:
            resultado = "PREENCHIMENTO INCOMPLETO"
            detalhe = "Para eventual, informe disparo, chegada e prazo SLA."
        else:
            limite = inicio + __import__('datetime').timedelta(minutes=sla_minutos)
            # datetime.strptime usa data fictícia; ajuste a chegada para o mesmo eixo do turno.
            chegada_cmp = chegada_dt
            if chegada_cmp < inicio:
                chegada_cmp += __import__('datetime').timedelta(days=1)
            deadline = limite.strftime("%H:%M:%S")
            diff = int((limite - chegada_cmp).total_seconds())
            margem = ("+" if diff >= 0 else "-") + str(abs(diff)//60).zfill(2) + ":" + str(abs(diff)%60).zfill(2)
            if chegada_cmp <= limite:
                resultado = "CUMPRIU SLA"
                detalhe = f"Chegada dentro do prazo de {sla_minutos} minutos."
            else:
                resultado = "NÃO CUMPRIU SLA"
                detalhe = f"Chegada após o limite de {sla_minutos} minutos."
    else:
        limite = _parse_time(agendamento)
        if not limite or not chegada_dt:
            resultado = "PREENCHIMENTO INCOMPLETO"
            detalhe = "Para agendada, informe agendamento e chegada."
        else:
            deadline = limite.strftime("%H:%M:%S")
            diff = int((limite - chegada_dt).total_seconds())
            margem = ("+" if diff >= 0 else "-") + str(abs(diff)//60).zfill(2) + ":" + str(abs(diff)%60).zfill(2)
            if chegada_dt <= limite:
                resultado = "CUMPRIU SLA"
                detalhe = "Chegada realizada antes ou no horário agendado."
            else:
                resultado = "NÃO CUMPRIU SLA"
                detalhe = "Chegada realizada após o horário agendado."

    with sqlite3.connect(DB) as con:
        turno = con.execute("SELECT id FROM turnos WHERE data=? ORDER BY id DESC LIMIT 1", (now_local().strftime("%Y-%m-%d"),)).fetchone()
        turno_id = turno[0] if turno else None
        con.execute("INSERT INTO os_sla (turno_id,os,cliente,tipo,cidade,disparo,aceite,agendamento,chegada,resultado,criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (turno_id,os_num,cliente,tipo,cidade,disparo,aceite,agendamento,chegada,resultado,now_local().isoformat(timespec="seconds")))

    return render_template("sla_result.html", cliente=cliente, tipo=tipo, os_num=os_num, cidade=cidade, disparo=disparo, aceite=aceite, agendamento=agendamento, chegada=chegada, sla_minutos=sla_minutos, resultado=resultado, detalhe=detalhe, deadline=deadline, margem=margem)


@app.route("/focal/historico")
def focal_historico():
    if get_operator_name() not in {"Alisson", "Supervisão"}:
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
    if get_operator_name() not in {"Alisson", "Supervisão"}:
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
    if get_operator_name() not in {"Alisson", "Supervisão"}:
        return redirect(url_for("dashboard"))

    selected_date = request.args.get("data") or now_local().strftime("%Y-%m-%d")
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



MESA_CLIENTES = {
    "MESA 1": {"RUMO"},
    "MESA 2": {"RUMO"},
    "MESA 3": {"MOBILIDADE CONTÍNUA"},
    "MESA 4": {"VLI", "G4S"},
    "MESA 5": {"MRS", "LORAM", "RAÍZEN"},
}

def cliente_permitido_na_mesa(mesa, cliente):
    mesa = (mesa or "").strip().upper()
    cliente = (cliente or "").strip().upper()
    return cliente in MESA_CLIENTES.get(mesa, set())


@app.route("/troca-de-turno", methods=["GET", "POST"])
def troca_de_turno():
    mesas = [
        {
            "id": "MESA 1",
            "titulo": "MESA 1",
            "descricao": "ZTO · CENTRAL · NORTE",
            "clientes": ["ZTO", "CENTRAL", "NORTE"],
            "icon": "01",
        },
        {
            "id": "MESA 2",
            "titulo": "MESA 2",
            "descricao": "BAIXADA · SUL · OUTRAS OPERAÇÕES",
            "clientes": ["BAIXADA", "SUL", "OUTRAS"],
            "icon": "02",
        },
        {
            "id": "MESA 3",
            "titulo": "MESA 3",
            "descricao": "MOBILIDADE CONTÍNUA",
            "clientes": ["MOBILIDADE CONTÍNUA"],
            "icon": "03",
        },
        {
            "id": "MESA 4",
            "titulo": "MESA 4",
            "descricao": "VLI · G4S",
            "clientes": ["VLI", "G4S"],
            "icon": "04",
        },
        {
            "id": "MESA 5",
            "titulo": "MESA 5",
            "descricao": "MRS · LORAM · RAÍZEN",
            "clientes": ["MRS", "LORAM", "RAÍZEN"],
            "icon": "05",
        },
    ]

    if request.method == "GET":
        # Uma troca em andamento não pode voltar à escolha de mesa.
        # Para trocar de mesa, o operador precisa cancelar a troca inteira.
        with get_db() as con:
            ativo = con.execute(
                "SELECT id FROM turnos WHERE operador=? AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM') ORDER BY id DESC LIMIT 1",
                (get_operator_name(),),
            ).fetchone()
        if ativo:
            return redirect(url_for("turno_opcoes", turno_id=ativo["id"]))

    if request.method == "POST":
        mesa = (request.form.get("mesa") or "").strip().upper()
        permitidas = {m["id"] for m in mesas}
        if mesa not in permitidas:
            return redirect(url_for("troca_de_turno"))

        now_dt = now_local()
        shift = get_current_shift(now_dt)
        if not shift:
            return redirect(url_for("troca_de_turno"))
        data = turno_business_date(now_dt, shift)
        now = now_dt.isoformat(timespec="seconds")
        ensure_turno_periodo_column()
        with sqlite3.connect(DB) as con:
            existing = con.execute(
                """SELECT id FROM turnos
                   WHERE data=? AND periodo=? AND mesa=? AND operador=?
                     AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM') 
                   ORDER BY id DESC LIMIT 1""",
                (data, shift["code"], mesa, get_operator_name()),
            ).fetchone()
            if existing:
                turno_id = existing[0]
            else:
                cur = con.execute(
                    """INSERT INTO turnos(
                        data, criado_em, operador, troca_enviada, mesa, periodo, turno_status
                    ) VALUES (?,?,?,?,?,?,?)""",
                    (data, now, get_operator_name(), 0, mesa, shift["code"], "EM_ANDAMENTO"),
                )
                turno_id = cur.lastrowid
        session["turno_id"] = turno_id
        session["turno_mesa"] = mesa
        return redirect(url_for("turno_opcoes", turno_id=turno_id))

    return render_template(
        "troca_mesas.html",
        mesas=mesas,
        operator_name=get_operator_name(),
        data_default=now_local().strftime("%Y-%m-%d"),
    )


@app.route("/turno/<int:turno_id>/opcoes")
def turno_opcoes(turno_id):
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("troca_de_turno"))
        if (turno["operador"] or "") != get_operator_name():
            return redirect(url_for("dashboard"))
        total_triagem = con.execute(
            "SELECT COUNT(*) n FROM triagens WHERE turno_id=?", (turno_id,)
        ).fetchone()["n"]
    session["turno_id"] = turno_id
    session["turno_mesa"] = turno["mesa"]
    return render_template(
        "turno_opcoes.html",
        turno=turno,
        turno_id=turno_id,
        troca_concluida=bool(turno["troca_enviada"]),
        triagem_iniciada=total_triagem > 0,
    )


@app.route("/troca-de-turno/registrar/<int:turno_id>", methods=["POST"])
def registrar_troca(turno_id):
    now = now_local().isoformat(timespec="seconds")
    with sqlite3.connect(DB) as con:
        turno = con.execute("SELECT id FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("troca_de_turno"))

        # O bloco de deslocamento é obrigatório: o analista precisa registrar
        # um deslocamento ou marcar explicitamente que não houve.
        desloc_ok = (request.form.get("nao_houve_deslocamento") == "1")
        desloc_idx = 0
        for g in TURN_CARDS:
            for it in g["items"]:
                if it.get("tipo") == "deslocamento":
                    desloc_idx = sum(len(x["items"]) for x in TURN_CARDS[:TURN_CARDS.index(g)]) + g["items"].index(it)
                    break
            else:
                continue
            break
        desloc_preenchido = any((request.form.get(f"desloc_{campo}_{desloc_idx}") or "").strip() for campo in ("motorista","os","tempo","regiao"))
        if not (desloc_ok or desloc_preenchido):
            return redirect(url_for("questionario", turno_id=turno_id) + "#deslocamento-obrigatorio")

        # Evita duplicação caso o navegador reenvie o formulário.
        con.execute("DELETE FROM questionarios WHERE turno_id=?", (turno_id,))
        con.execute("DELETE FROM deslocados WHERE turno_id=?", (turno_id,))
        con.execute("DELETE FROM observacoes WHERE turno_id=?", (turno_id,))
        con.execute("DELETE FROM permanencias WHERE turno_id=?", (turno_id,))
        con.execute("DELETE FROM corridas_agendadas WHERE turno_id=?", (turno_id,))

        observacao_geral = (request.form.get("observacao_geral") or "").strip()
        if observacao_geral:
            con.execute("INSERT INTO observacoes(turno_id,texto,criado_em) VALUES(?,?,?)", (turno_id, observacao_geral, now))

        for local in ("ITU", "APUCARANA"):
            motorista = (request.form.get(f"permanencia_{local.lower()}_motorista") or "").strip()
            ate = (request.form.get(f"permanencia_{local.lower()}_ate") or "").strip()
            obs = (request.form.get(f"permanencia_{local.lower()}_observacao") or "").strip()
            if motorista or ate or obs:
                con.execute("INSERT INTO permanencias(turno_id,local,motorista,ate_horas,observacao,criado_em) VALUES(?,?,?,?,?,?)", (turno_id, local, motorista, ate, obs, now))

        i=0
        while True:
            os_num=(request.form.get(f"ag_os_{i}") or "").strip()
            cliente=(request.form.get(f"ag_cliente_{i}") or "").strip()
            regiao=(request.form.get(f"ag_regiao_{i}") or "").strip()
            horario=(request.form.get(f"ag_horario_{i}") or "").strip()
            if not any((os_num,cliente,regiao,horario)):
                if i>30: break
                i+=1; continue
            if os_num:
                con.execute("INSERT INTO corridas_agendadas(turno_id,os,cliente,regiao,horario,criado_em) VALUES(?,?,?,?,?,?)", (turno_id,os_num,cliente,regiao,horario,now))
            i+=1
            if i>50: break

        if desloc_ok and not desloc_preenchido:
            con.execute("INSERT INTO questionarios(turno_id,secao,pergunta,resposta,criado_em) VALUES(?,?,?,?,?)",
                         (turno_id, "DESLOCAMENTOS", "Motorista deslocado", "Não houve deslocamento.", now))

        idx = 0
        for group in TURN_CARDS:
            for item in group["items"]:
                titulo = item["titulo"]
                tipo = item.get("tipo", "normal")
                if tipo == "yesno":
                    marcado = request.form.get(f"engrenos_{idx}") == "SIM"
                    detalhe = (request.form.get(f"detail_{idx}") or "").strip()
                    if marcado:
                        resposta = "SIM" + (f" — {detalhe}" if detalhe else "")
                        con.execute(
                            """INSERT INTO questionarios
                               (turno_id, secao, pergunta, resposta, criado_em)
                               VALUES (?,?,?,?,?)""",
                            (turno_id, group["section"], titulo, resposta, now),
                        )
                elif tipo == "deslocamento":
                    motorista = (request.form.get(f"desloc_motorista_{idx}") or "").strip()
                    os_num = (request.form.get(f"desloc_os_{idx}") or "").strip()
                    tempo = (request.form.get(f"desloc_tempo_{idx}") or "").strip()
                    regiao = (request.form.get(f"desloc_regiao_{idx}") or "").strip()
                    if motorista or os_num or tempo or regiao:
                        partes = []
                        if motorista: partes.append(f"Motorista: {motorista}")
                        if os_num: partes.append(f"OS: {os_num}")
                        if tempo: partes.append(f"Tempo no apoio: {tempo}")
                        if regiao: partes.append(f"Região coberta: {regiao}")
                        resposta = " | ".join(partes)
                        con.execute(
                            """INSERT INTO questionarios
                               (turno_id, secao, pergunta, resposta, criado_em)
                               VALUES (?,?,?,?,?)""",
                            (turno_id, group["section"], titulo, resposta, now),
                        )
                        con.execute(
                            "INSERT INTO deslocados(turno_id, motorista, origem, destino, criado_em) VALUES (?,?,?,?,?)",
                            (turno_id, motorista, "", regiao, now),
                        )
                else:
                    marcado = request.form.get(f"card_{idx}") == "1"
                    detalhe = (request.form.get(f"detail_{idx}") or "").strip()
                    if marcado:
                        resposta = detalhe if detalhe else "Selecionado para acompanhamento."
                        con.execute(
                            """INSERT INTO questionarios
                               (turno_id, secao, pergunta, resposta, criado_em)
                               VALUES (?,?,?,?,?)""",
                            (turno_id, group["section"], titulo, resposta, now),
                        )
                idx += 1

        con.execute(
            """UPDATE turnos
               SET troca_enviada=1,
                   passagem_finalizada_em=?,
                   turno_status='AGUARDANDO_TRIAGEM'
               WHERE id=?""",
            (now, turno_id),
        )
    return redirect(url_for("troca_revisao", turno_id=turno_id))

# Compatibilidade: links antigos que apontem para /questionario continuam abrindo a troca.
@app.route("/questionario-legado", methods=["GET", "POST"])
def questionario_legacy():
    if request.method == "POST":
        turno_id = session.get("turno_id")
        if turno_id:
            return registrar_troca(turno_id)
        return redirect(url_for("troca_de_turno"))
    return redirect(url_for("troca_de_turno"))

@app.post("/troca-de-turno/<int:turno_id>/alterar-mesa")
def alterar_mesa_troca(turno_id):
    # A mesa é definida no início e permanece travada durante toda a troca.
    # Para corrigir uma escolha, a troca inteira deve ser cancelada e reiniciada.
    return redirect(url_for("questionario", turno_id=turno_id))

@app.post("/troca-de-turno/<int:turno_id>/cancelar")
def cancelar_troca(turno_id):
    """Cancela e elimina integralmente um rascunho de troca ainda não publicado.

    Cancelar não é um estado de retomada: a troca é descartada e o analista
    volta ao início para montar uma nova passagem do zero.
    """
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno or (turno["operador"] or "") != get_operator_name():
            return redirect(url_for("dashboard"))
        if (turno["turno_status"] or "EM_ANDAMENTO") not in ("EM_ANDAMENTO", "AGUARDANDO_TRIAGEM"):
            return redirect(url_for("dashboard"))

        # Remove todos os dados vinculados ao rascunho antes de apagar o turno.
        # Assim, uma nova passagem não herda nada da tentativa cancelada.
        child_tables = (
            "questionarios", "triagens", "deslocados", "os_sla",
            "observacoes", "permanencias", "corridas_agendadas",
            "rumo_draft_triagens", "rumo_draft_cities",
        )
        for table in child_tables:
            try:
                con.execute(f"DELETE FROM {table} WHERE turno_id=?", (turno_id,))
            except sqlite3.OperationalError:
                # Algumas instalações antigas podem ainda não possuir uma
                # tabela de rascunho; isso não impede o cancelamento.
                pass
        con.execute("DELETE FROM turnos WHERE id=?", (turno_id,))

    if session.get("turno_id") == turno_id:
        session.pop("turno_id", None)
        session.pop("turno_mesa", None)
    return redirect(url_for("dashboard"))


@app.post("/avisos-operacionais/criar")
def criar_aviso_operacional():
    texto = (request.form.get("texto") or "").strip()
    duracao = request.form.get("duracao") or "24"
    try:
        horas = int(duracao)
    except ValueError:
        horas = 24
    horas = max(1, min(horas, 168))
    if texto:
        agora = now_local()
        expira = agora + timedelta(hours=horas)
        with get_db() as con:
            con.execute("INSERT INTO avisos_operacionais(texto,criado_por,criado_em,expira_em,ativo) VALUES(?,?,?,?,1)",
                         (texto, get_operator_name(), agora.isoformat(timespec="seconds"), expira.isoformat(timespec="seconds")))
    return redirect(request.referrer or url_for("dashboard"))

@app.post("/avisos-operacionais/<int:aviso_id>/encerrar")
def encerrar_aviso_operacional(aviso_id):
    with get_db() as con:
        con.execute("UPDATE avisos_operacionais SET ativo=0 WHERE id=?", (aviso_id,))
    return redirect(request.referrer or url_for("dashboard"))

@app.route("/avisos-operacionais")
def avisos_operacionais():
    agora = now_local().isoformat(timespec="seconds")
    with get_db() as con:
        con.execute("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", (agora,))
        rows = con.execute("SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC", (agora,)).fetchall()
    return {"avisos": [dict(r) for r in rows]}

@app.route("/questionario")
def questionario():
    turno_id = request.args.get("turno_id", type=int) or session.get("turno_id")
    if not turno_id:
        return redirect(url_for("troca_de_turno"))

    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        agora = now_local().isoformat(timespec="seconds")
        con.execute("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", (agora,))
        avisos_ativos = con.execute("SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC", (agora,)).fetchall()
    if not turno:
        return redirect(url_for("troca_de_turno"))
    if (turno["operador"] or "") != get_operator_name():
        return redirect(url_for("dashboard"))
    if (turno["turno_status"] or "EM_ANDAMENTO") not in ("EM_ANDAMENTO", "AGUARDANDO_TRIAGEM"):
        return redirect(url_for("turno_opcoes", turno_id=turno_id))

    turn_cards = list(TURN_CARDS)
    if (turno["mesa"] or "") == "MESA 3":
        turn_cards.append({"section":"PERMANÊNCIAS", "items":[{"titulo":"Permanências", "descricao":"Registre atuações prolongadas da Mesa 3 em localidades específicas.", "tipo":"permanencias"}]})
    turn_cards.append({"section":"CORRIDAS AGENDADAS", "items":[{"titulo":"Corridas agendadas", "descricao":"Registre as corridas que o próximo turno precisa acompanhar.", "tipo":"agendadas"}]})
    return render_template(
        "questionario.html",
        turn_cards=turn_cards,
        operator_name=get_operator_name(),
        turno=turno,
        turno_id=turno_id,
        mesa=turno["mesa"] or "MESA NÃO INFORMADA",
        avisos_ativos=avisos_ativos,
    )


@app.route("/triagem")
def triagem():
    # A triagem pode ser aberta diretamente a partir da revisão, portanto
    # priorizamos o turno informado na URL/sessão. Isso evita depender de
    # uma nova busca pelo turno corrente (especialmente em viradas de horário).
    ensure_turno_periodo_column()
    clients = [
        {"key": "MRS", "name": "MRS", "cities": len(MRS_DRIVERS), "drivers": sum(len(v) for v in MRS_DRIVERS.values())},
        {"key": "VLI", "name": "VLI", "cities": len(VLI_DRIVERS), "drivers": sum(len(v) for v in VLI_DRIVERS.values())},
        {"key": "RUMO", "name": "RUMO", "cities": sum(len(v) for m in RUMO_CITIES.values() for v in m.values()), "drivers": sum(1 for r in RUMO_DRIVER_SEED if r[2])},
        {"key": "LORAM", "name": "LORAM", "cities": 0, "drivers": 0, "soon": True},
        {"key": "RAÍZEN", "name": "RAÍZEN", "cities": 0, "drivers": 0, "soon": True},
    ]
    active_turn = None
    requested_id = request.args.get("turno_id", type=int) or session.get("turno_id")
    with get_db() as con:
        if requested_id:
            active_turn = con.execute("SELECT * FROM turnos WHERE id=?", (requested_id,)).fetchone()
            if active_turn:
                session["turno_id"] = active_turn["id"]
        if not active_turn:
            current = get_current_shift(now_local())
            if current:
                d = turno_business_date(now_local(), current)
                active_turn = con.execute(
                    """SELECT * FROM turnos
                       WHERE operador=? AND data=? AND periodo=?
                         AND COALESCE(turno_status,'EM_ANDAMENTO') <> 'RECEBIDA'
                       ORDER BY id DESC LIMIT 1""",
                    (get_operator_name(), d, current["code"]),
                ).fetchone()
                if active_turn:
                    session["turno_id"] = active_turn["id"]

    if active_turn and (active_turn["operador"] or "") != get_operator_name():
        return redirect(url_for("triagem"))

    # A tela de escolha de malha mostra todas as opções, mas somente as que
    # pertencem à mesa escolhida ficam habilitadas. A trava também existe no
    # servidor, para impedir acesso por URL manual.
    mesa_atual = (active_turn["mesa"] if active_turn else "") or ""
    for client in clients:
        client["allowed"] = bool(active_turn) and cliente_permitido_na_mesa(mesa_atual, client["key"])
        if client["allowed"] and client["key"] in {"MRS", "VLI"}:
            client["href"] = url_for("triagem_malha", malha=client["key"], turno_id=active_turn["id"])
        elif client["allowed"] and client["key"] == "RUMO":
            client["href"] = url_for("triagem_rumo")
        else:
            client["href"] = "#"

    return render_template("triagem_clientes.html", clients=clients, active_turn=active_turn)

@app.route("/triagem/RUMO")
def triagem_rumo():
    turno_id = session.get("turno_id")
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone() if turno_id else None
    if not turno or (turno["operador"] or "") != get_operator_name() or not cliente_permitido_na_mesa(turno["mesa"], "RUMO"):
        return redirect(url_for("triagem", turno_id=turno_id) if turno_id else url_for("troca_de_turno"))
    conn = get_db()
    mesas = []
    total_completed = 0
    total_cities = sum(len(cities) for blocos in RUMO_CITIES.values() for cities in blocos.values())

    for mesa, blocos in RUMO_CITIES.items():
        cities = [c for b in blocos.values() for c in b]
        placeholders = ",".join("?" for _ in cities)
        count = conn.execute(
            f"SELECT COUNT(*) FROM motoristas WHERE cliente='RUMO' AND cidade IN ({placeholders})",
            cities
        ).fetchone()[0] if cities else 0
        completed = conn.execute(
            "SELECT COUNT(*) FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND concluida=1",
            (turno_id, mesa)
        ).fetchone()[0] if turno_id else 0
        total_completed += completed
        mesas.append({
            "mesa": mesa, "blocos": list(blocos.keys()),
            "cities": len(cities), "drivers": count, "completed": completed
        })
    conn.close()

    return render_template(
        "triagem_rumo_mesas.html",
        mesas=mesas, total_completed=total_completed, total_cities=total_cities
    )

@app.route("/triagem/RUMO/<mesa>")
def triagem_rumo_mesa(mesa):
    mesa = mesa.upper().replace("_", " ")
    if mesa not in RUMO_CITIES:
        return redirect(url_for("triagem_rumo"))

    turno_id = session.get("turno_id")
    with get_db() as con_guard:
        turno_guard = con_guard.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone() if turno_id else None
    if not turno_guard or (turno_guard["operador"] or "") != get_operator_name() or turno_guard["mesa"] not in {"MESA 1", "MESA 2"}:
        return redirect(url_for("triagem", turno_id=turno_id) if turno_id else url_for("troca_de_turno"))
    conn = get_db()
    blocos = []
    total_completed = 0
    total_cities = 0

    for bloco, cidades in RUMO_CITIES[mesa].items():
        city_cards = []
        for cidade in cidades:
            total = conn.execute(
                "SELECT COUNT(*) FROM motoristas WHERE cliente='RUMO' AND mesa=? AND bloco=? AND cidade=? AND ativo=1",
                (mesa, bloco, cidade)
            ).fetchone()[0]
            done = bool(conn.execute(
                "SELECT 1 FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND cidade=? AND concluida=1",
                (turno_id, mesa, cidade)
            ).fetchone()) if turno_id else False
            city_cards.append({"nome": cidade, "drivers": total, "completed": done})
            total_cities += 1
            total_completed += 1 if done else 0
        blocos.append({"nome": bloco, "cidades": city_cards})
    conn.close()

    return render_template(
        "triagem_rumo_mesa.html",
        mesa=mesa, blocos=blocos,
        total_completed=total_completed, total_cities=total_cities
    )

@app.route("/triagem/RUMO/<mesa>/<path:cidade>")
def triagem_rumo_cidade(mesa, cidade):
    mesa = mesa.upper().replace("_", " ")
    cidade = cidade.strip()
    if mesa not in RUMO_CITIES or not any(cidade == c for cities in RUMO_CITIES[mesa].values() for c in cities):
        return redirect(url_for("triagem_rumo"))
    bloco = next(b for b,cities in RUMO_CITIES[mesa].items() if cidade in cities)

    turno_id = session.get("turno_id")
    with get_db() as con_guard:
        turno_guard = con_guard.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone() if turno_id else None
    if not turno_guard or (turno_guard["operador"] or "") != get_operator_name() or turno_guard["mesa"] not in {"MESA 1", "MESA 2"}:
        return redirect(url_for("triagem", turno_id=turno_id) if turno_id else url_for("troca_de_turno"))
    conn = get_db()
    rows = conn.execute(
        "SELECT nome, telefone, carro, placa FROM motoristas WHERE cliente='RUMO' AND mesa=? AND bloco=? AND cidade=? AND ativo=1 ORDER BY nome",
        (mesa, bloco, cidade)
    ).fetchall()

    draft = {}
    visited = False
    if turno_id:
        drows = conn.execute(
            """SELECT motorista, jornada, status, mostrar
               FROM rumo_draft_triagens
               WHERE turno_id=? AND mesa=? AND cidade=?""",
            (turno_id, mesa, cidade)
        ).fetchall()
        draft = {r["motorista"]: dict(r) for r in drows}
        visited = conn.execute(
            "SELECT 1 FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND cidade=? AND concluida=1",
            (turno_id, mesa, cidade)
        ).fetchone() is not None
    conn.close()

    drivers = []
    for d in rows:
        item = dict(d)
        saved = draft.get(item["nome"])
        item["checked"] = (saved is not None) if visited else True
        item["jornada_saved"] = saved["jornada"] if saved else ""
        item["status_saved"] = saved["status"] if saved else "DISPONÍVEL"
        item["mostrar_saved"] = bool(saved["mostrar"]) if saved else (not visited)
        drivers.append(item)

    return render_template(
        "triagem_rumo_cidade.html",
        mesa=mesa, bloco=bloco, cidade=cidade, drivers=drivers,
        data_default=now_local().strftime("%Y-%m-%d"),
        visited=visited,
    )

@app.route("/triagem/<malha>")
def triagem_malha(malha):
    # A malha só pode ser aberta se pertencer à mesa escolhida no início.
    # A validação é feita no servidor para impedir mistura por URL manual.
    ensure_turno_periodo_column()
    malha = malha.upper()
    turno_id = request.args.get("turno_id", type=int) or session.get("turno_id")
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone() if turno_id else None
    if not turno:
        return redirect(url_for("triagem"))
    if (turno["operador"] or "") != get_operator_name():
        return redirect(url_for("dashboard"))
    if not cliente_permitido_na_mesa(turno["mesa"], malha):
        return redirect(url_for("triagem", turno_id=turno_id))

    if malha == "MRS":
        drivers = {cidade:list(nomes) for cidade,nomes in MRS_DRIVERS.items()}
        with get_db() as con:
            jaragua_rows = con.execute(
                "SELECT nome FROM motoristas WHERE cliente='MRS' AND ativo=1 AND (cidade='Jaraguá do Sul/SC' OR cidade='Jaragua do Sul/SC') ORDER BY nome"
            ).fetchall()
        if jaragua_rows:
            drivers.setdefault("Corupá/SC", []).extend([r["nome"] for r in jaragua_rows])
    elif malha == "VLI":
        drivers = VLI_DRIVERS
        jaragua_rows = []
    else:
        return redirect(url_for("triagem", turno_id=turno_id))

    session["turno_id"] = turno["id"]
    return render_template(
        "triagem_malha.html",
        malha=malha, drivers=drivers,
        jaragua_drivers=({r["nome"] for r in jaragua_rows} if malha == "MRS" else set()),
        data_default=turno["data"],
        active_turn=turno,
    )


@app.post("/triagem/salvar")
def salvar_triagem():
    data = request.form.get("data") or now_local().strftime("%Y-%m-%d")
    now = now_local().isoformat(timespec="seconds")
    malha = request.form.get("malha", "MRS").upper()
    turno_id_guard = session.get("turno_id")
    with get_db() as con_guard:
        turno_guard = con_guard.execute("SELECT * FROM turnos WHERE id=?", (turno_id_guard,)).fetchone() if turno_id_guard else None
    if not turno_guard or (turno_guard["operador"] or "") != get_operator_name():
        return redirect(url_for("triagem"))
    cliente_guard = "RUMO" if malha.startswith("RUMO - MESA ") else malha
    if not cliente_permitido_na_mesa(turno_guard["mesa"], cliente_guard):
        return redirect(url_for("triagem", turno_id=turno_id_guard))
    if malha not in {"MRS", "VLI"} and not malha.startswith("RUMO - MESA "):
        return redirect(url_for("triagem"))

    # RUMO: cada cidade é salva como RASCUNHO, sem gerar relatório.
    # O fechamento real só acontece quando o operador finaliza a triagem consolidada.
    if malha.startswith("RUMO - MESA "):
        mesa = malha.replace("RUMO - ", "", 1)
        cidade_atual = request.form.get("cidade", "").strip()
        bloco = next(
            (b for b, cities in RUMO_CITIES.get(mesa, {}).items() if cidade_atual in cities),
            None
        )
        if not bloco:
            return redirect(url_for("triagem_rumo"))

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

            # Substitui somente o rascunho desta cidade.
            con.execute(
                "DELETE FROM rumo_draft_triagens WHERE turno_id=? AND mesa=? AND cidade=?",
                (turno_id, mesa, cidade_atual),
            )

            selected = request.form.getlist("driver_key")
            for key in selected:
                parts = key.split("|||", 2)
                if len(parts) != 3:
                    continue
                city, driver, idx = parts
                if city != cidade_atual:
                    continue
                form_key = f"RUMO__{mesa}__{city}__{idx}"
                jornada = request.form.get(f"jornada_{form_key}", "").strip() or "SEM JORNADA"
                status = request.form.get(f"status_{form_key}", "INDISPONÍVEL")
                mostrar = 1 if request.form.get(f"mostrar_{form_key}") else 0
                con.execute(
                    """INSERT INTO rumo_draft_triagens
                       (turno_id,mesa,bloco,cidade,motorista,jornada,status,mostrar,atualizado_em)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (turno_id, mesa, bloco, cidade_atual, driver, jornada, status, mostrar, now),
                )

            con.execute(
                """INSERT INTO rumo_draft_cities
                   (turno_id,mesa,bloco,cidade,concluida,atualizado_em)
                   VALUES (?,?,?,?,1,?)
                   ON CONFLICT(turno_id,mesa,cidade) DO UPDATE SET
                     bloco=excluded.bloco, concluida=1, atualizado_em=excluded.atualizado_em""",
                (turno_id, mesa, bloco, cidade_atual, now),
            )

        return redirect(url_for("triagem_rumo_mesa", mesa=mesa.replace(" ", "_")))

    # MRS/VLI preservam o comportamento anterior: uma gravação por malha.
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
            con.execute("UPDATE turnos SET data=?, operador=? WHERE id=?", (data, get_operator_name(), turno_id))

        con.execute("DELETE FROM triagens WHERE turno_id=? AND malha=?", (turno_id, malha))
        for city, drivers in base.items():
            for idx, driver in enumerate(drivers):
                form_key = f"{malha}__{city}__{idx}"
                jornada = request.form.get(f"jornada_{form_key}", "SEM JORNADA")
                default_status = "NÃO RESPONDEU" if malha == "MRS" and city == "Corupá/SC" else "INDISPONÍVEL"
                status = request.form.get(f"status_{form_key}", default_status)
                mostrar = 1 if request.form.get(f"mostrar_{form_key}") else 0
                con.execute(
                    """INSERT INTO triagens
                       (turno_id,cidade,motorista,malha,jornada,status,mostrar,criado_em)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (turno_id, city, driver, malha, jornada, status, mostrar, now),
                )
    return redirect(url_for("triagem_conclusao", turno_id=turno_id))

@app.route("/triagem/conclusao")
def triagem_conclusao():
    turno_id = request.args.get("turno_id", type=int) or session.get("turno_id")
    if not turno_id:
        return redirect(url_for("triagem"))
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("triagem"))
        malhas = con.execute(
            """SELECT malha, COUNT(*) total, COUNT(CASE WHEN mostrar=1 THEN 1 END) visiveis
               FROM triagens WHERE turno_id=? GROUP BY malha ORDER BY malha""",
            (turno_id,),
        ).fetchall()
        total = con.execute("SELECT COUNT(*) FROM triagens WHERE turno_id=?", (turno_id,)).fetchone()[0]
    return render_template(
        "triagem_conclusao.html",
        turno=turno,
        malhas=[dict(r) for r in malhas],
        total=total,
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )

@app.post("/triagem/finalizar")
def finalizar_triagem():
    turno_id = request.form.get("turno_id", type=int) or session.get("turno_id")
    if not turno_id:
        return redirect(url_for("triagem"))
    now = now_local().isoformat(timespec="seconds")
    with get_db() as con:
        turno = con.execute("SELECT id FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("triagem"))
        con.execute(
            """UPDATE turnos
               SET triagem_finalizada_em=?,
                   turno_finalizado_em=?,
                   entregue_em=?,
                   turno_status='AGUARDANDO_RECEBIMENTO'
               WHERE id=?""",
            (now, now, now, turno_id),
        )
    notify_mesa_passage(turno_id)
    return redirect(url_for("registros_confirmacao", turno_id=turno_id))

@app.route("/triagem/RUMO/revisao")
def triagem_rumo_revisao():
    turno_id = session.get("turno_id")
    if not turno_id:
        return redirect(url_for("triagem_rumo"))

    conn = get_db()
    completed = conn.execute(
        """SELECT mesa, bloco, cidade
           FROM rumo_draft_cities
           WHERE turno_id=? AND concluida=1
           ORDER BY CASE mesa WHEN 'MESA 1' THEN 1 ELSE 2 END, bloco, cidade""",
        (turno_id,)
    ).fetchall()
    total = sum(len(cities) for blocos in RUMO_CITIES.values() for cities in blocos.values())
    conn.close()
    return render_template(
        "triagem_rumo_revisao.html",
        completed=[dict(r) for r in completed],
        total=total,
        turno_id=turno_id,
    )


@app.post("/triagem/RUMO/finalizar")
def finalizar_triagem_rumo():
    turno_id = session.get("turno_id")
    if not turno_id:
        return redirect(url_for("triagem_rumo"))

    now = now_local().isoformat(timespec="seconds")
    try:
        with sqlite3.connect(DB) as con:
            con.row_factory = sqlite3.Row
            # Garante que bancos antigos do Render tenham as tabelas novas.
            con.execute("""CREATE TABLE IF NOT EXISTS rumo_draft_cities (
                id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL,
                bloco TEXT NOT NULL, cidade TEXT NOT NULL, concluida INTEGER DEFAULT 0,
                atualizado_em TEXT NOT NULL, UNIQUE(turno_id, mesa, cidade)
            )""")
            con.execute("""CREATE TABLE IF NOT EXISTS rumo_draft_triagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL,
                bloco TEXT NOT NULL, cidade TEXT NOT NULL, motorista TEXT NOT NULL, jornada TEXT,
                status TEXT, mostrar INTEGER DEFAULT 1, atualizado_em TEXT NOT NULL,
                UNIQUE(turno_id, mesa, cidade, motorista)
            )""")
            cities = con.execute(
                "SELECT mesa, cidade FROM rumo_draft_cities WHERE turno_id=? AND concluida=1",
                (turno_id,)
            ).fetchall()
            if not cities:
                return redirect(url_for("triagem_rumo"))

            drafts = con.execute(
                """SELECT cidade, motorista, mesa, jornada, status, mostrar
                   FROM rumo_draft_triagens WHERE turno_id=?
                   ORDER BY mesa, cidade, motorista""",
                (turno_id,)
            ).fetchall()

            # Substitui apenas os registros Rumo já finalizados neste turno.
            con.execute("DELETE FROM triagens WHERE turno_id=? AND malha LIKE 'RUMO - MESA %'", (turno_id,))
            for r in drafts:
                con.execute(
                    """INSERT INTO triagens
                       (turno_id,cidade,motorista,malha,jornada,status,mostrar,criado_em)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (turno_id, r["cidade"], r["motorista"], f"RUMO - {r['mesa']}",
                     r["jornada"], r["status"], r["mostrar"], now),
                )

            con.execute("UPDATE turnos SET operador=?, data=? WHERE id=?",
                         (get_operator_name(), now_local().strftime("%Y-%m-%d"), turno_id))
            # Só limpa o rascunho depois que toda a gravação definitiva terminou.
            con.execute("DELETE FROM rumo_draft_triagens WHERE turno_id=?", (turno_id,))
            con.execute("DELETE FROM rumo_draft_cities WHERE turno_id=?", (turno_id,))

        return redirect(url_for("triagem_conclusao", turno_id=turno_id))
    except sqlite3.Error:
        # Em caso de falha, mantém o rascunho intacto para não perder o trabalho.
        return redirect(url_for("triagem_rumo_revisao"))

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

    # Expira avisos vencidos e carrega os avisos operacionais ativos para a revisão.
    agora = now_local().isoformat(timespec="seconds")
    conn.execute("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", (agora,))
    avisos_ativos = conn.execute(
        "SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC",
        (agora,),
    ).fetchall()

    qrows = conn.execute(
        "SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id",
        (turno_id,),
    ).fetchall()
    observacoes = conn.execute("SELECT texto FROM observacoes WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
    permanencias = conn.execute("SELECT local, motorista, ate_horas, observacao FROM permanencias WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
    corridas_agendadas = conn.execute("SELECT os, cliente, regiao, horario FROM corridas_agendadas WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
    conn.close()

    respostas = [dict(r) for r in qrows]
    ativos = [r for r in respostas if r["resposta"] != "NÃO SE APLICA"]
    return render_template(
        "troca_revisao.html",
        turno=turno,
        respostas=ativos,
        observacoes=[dict(r) for r in observacoes],
        permanencias=[dict(r) for r in permanencias],
        corridas_agendadas=[dict(r) for r in corridas_agendadas],
        avisos_ativos=[dict(r) for r in avisos_ativos],
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )




@app.route("/registros/confirmacao/<int:turno_id>")
def registros_confirmacao(turno_id):
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
    if not turno:
        return redirect(url_for("dashboard"))
    return render_template(
        "registros_confirmacao.html",
        turno=turno,
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )

@app.route("/passagem/<int:turno_id>")
def passagem_recebimento(turno_id):
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("dashboard"))
        total_triagem = con.execute(
            "SELECT COUNT(*) n FROM triagens WHERE turno_id=? AND mostrar=1", (turno_id,)
        ).fetchone()["n"]
        total_itens_troca = con.execute(
            "SELECT COUNT(*) n FROM questionarios WHERE turno_id=?", (turno_id,)
        ).fetchone()["n"]
        agora = now_local().isoformat(timespec="seconds")
        con.execute("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", (agora,))
        avisos_ativos = con.execute("SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC", (agora,)).fetchall()
    return render_template(
        "passagem_recebimento.html",
        turno=turno,
        total_triagem=total_triagem,
        total_itens_troca=total_itens_troca,
        avisos_ativos=[dict(r) for r in avisos_ativos],
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
        pode_assumir=(
            turno["turno_status"] == "AGUARDANDO_RECEBIMENTO"
            and not turno["recebido_por"]
            and turno["operador"] != get_operator_name()
        ),
        bloqueio_auto_assuncao=(
            turno["turno_status"] == "AGUARDANDO_RECEBIMENTO"
            and not turno["recebido_por"]
            and turno["operador"] == get_operator_name()
        ),
        assumido=bool(turno["recebido_por"]),
    )


@app.route("/passagem/<int:turno_id>/disponibilidade")
def passagem_disponibilidade(turno_id):
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("dashboard"))
        # A visualização é sempre permitida (inclusive antes de assumir);
        # só a ação de "Assumir" propriamente dita é que segue restrita.
        triagens = con.execute(
            """SELECT malha, cidade, motorista, jornada, status, mostrar
               FROM triagens WHERE turno_id=? ORDER BY malha, cidade, motorista""",
            (turno_id,),
        ).fetchall()
    triagem_list = [dict(r) for r in triagens if r["mostrar"]]
    triagem_grouped = {}
    for item in triagem_list:
        malha = item.get("malha") or "OUTRAS"
        cidade = item.get("cidade") or "CIDADE NÃO INFORMADA"
        triagem_grouped.setdefault(malha, {}).setdefault(cidade, []).append(item)
    triagem_grouped = {
        malha: {
            cidade: sorted(motoristas, key=lambda x: (x.get("motorista") or "").upper())
            for cidade, motoristas in cidades.items()
        }
        for malha, cidades in triagem_grouped.items()
    }
    return render_template(
        "passagem_disponibilidade.html",
        turno=turno,
        triagem_grouped=triagem_grouped,
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
        pode_assumir=(
            turno["turno_status"] == "AGUARDANDO_RECEBIMENTO"
            and not turno["recebido_por"]
            and turno["operador"] != get_operator_name()
        ),
        bloqueio_auto_assuncao=(
            turno["turno_status"] == "AGUARDANDO_RECEBIMENTO"
            and not turno["recebido_por"]
            and turno["operador"] == get_operator_name()
        ),
    )


@app.route("/passagem/<int:turno_id>/troca")
def passagem_troca_detalhe(turno_id):
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("dashboard"))
        # A visualização é sempre permitida (inclusive antes de assumir);
        # só a ação de "Assumir" propriamente dita é que segue restrita.
        qrows = con.execute(
            "SELECT secao, pergunta, resposta, criado_em FROM questionarios WHERE turno_id=? ORDER BY id",
            (turno_id,),
        ).fetchall()
        deslocados = con.execute(
            "SELECT motorista, origem, destino, criado_em FROM deslocados WHERE turno_id=? ORDER BY id",
            (turno_id,),
        ).fetchall()
        ocorrencias = con.execute(
            "SELECT categoria, descricao, regiao, os, criado_em FROM ocorrencias WHERE turno_id=? ORDER BY id",
            (turno_id,),
        ).fetchall()
        os_rows = con.execute(
            "SELECT os, cliente, tipo, cidade, resultado, criado_em FROM os_sla WHERE turno_id=? ORDER BY id",
            (turno_id,),
        ).fetchall()
        observacoes = con.execute("SELECT texto, criado_em FROM observacoes WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
        permanencias = con.execute("SELECT local, motorista, ate_horas, observacao, criado_em FROM permanencias WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
        corridas_agendadas = con.execute("SELECT os, cliente, regiao, horario, criado_em FROM corridas_agendadas WHERE turno_id=? ORDER BY id", (turno_id,)).fetchall()
        agora = now_local().isoformat(timespec="seconds")
        con.execute("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", (agora,))
        avisos_ativos = con.execute("SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC", (agora,)).fetchall()
    return render_template(
        "passagem_troca.html",
        turno=turno,
        respostas=[dict(r) for r in qrows],
        deslocados=[dict(r) for r in deslocados],
        ocorrencias=[dict(r) for r in ocorrencias],
        os_rows=[dict(r) for r in os_rows],
        observacoes=[dict(r) for r in observacoes],
        permanencias=[dict(r) for r in permanencias],
        corridas_agendadas=[dict(r) for r in corridas_agendadas],
        avisos_ativos=[dict(r) for r in avisos_ativos],
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )

@app.post("/passagem/<int:turno_id>/assumir")
def assumir_passagem(turno_id):
    now = now_local().isoformat(timespec="seconds")
    with get_db() as con:
        turno = con.execute("SELECT * FROM turnos WHERE id=?", (turno_id,)).fetchone()
        if not turno:
            return redirect(url_for("dashboard"))
        if turno["turno_status"] != "AGUARDANDO_RECEBIMENTO" or turno["recebido_por"]:
            return redirect(url_for("dashboard"))
        # O próprio autor da passagem nunca pode assumi-la.
        # A validação é feita no servidor para impedir qualquer burla pelo navegador.
        if turno["operador"] == get_operator_name():
            return redirect(url_for("passagem_recebimento", turno_id=turno_id))
        con.execute(
            """UPDATE turnos
               SET recebido_por=?, recebido_em=?, turno_status='RECEBIDA'
               WHERE id=?""",
            (get_operator_name(), now, turno_id),
        )
    # Avisa a Supervisão especificamente de que a passagem foi assumida,
    # além da notificação geral de mesa que já existe para outros eventos.
    create_notification(
        "PASSAGENS",
        "Passagem assumida",
        f'{turno["mesa"]} · {turno["periodo"] or "TURNO"} assumida por {get_operator_name()}.',
        target_type="USER",
        target_value="Supervisão",
        link=url_for("passagem_recebimento", turno_id=turno_id)
    )
    return redirect(url_for("passagem_recebimento", turno_id=turno_id))


@app.route("/painel-central")
def painel_central():
    """Central operacional de consulta das passagens de turno."""
    ensure_turno_periodo_column()
    agora = now_local()
    limite_24h = (agora - timedelta(hours=24)).isoformat(timespec="seconds")
    inicio_7d = (agora - timedelta(days=7)).isoformat(timespec="seconds")

    with get_db() as con:
        turnos = con.execute(
            """SELECT t.*,
                      (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
                      (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id) AS total_triagem,
                      (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
                      (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias
               FROM turnos t
               WHERE t.entregue_em IS NOT NULL
                 AND t.entregue_em >= ?
                 AND t.entregue_em <= ?
                 AND (t.turno_status IN ('AGUARDANDO_RECEBIMENTO','RECEBIDA')
                      OR t.triagem_finalizada_em IS NOT NULL)
               ORDER BY
                  CASE t.mesa
                    WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3
                    WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
                  t.data DESC, t.id DESC""",
            (limite_24h, agora.isoformat(timespec="seconds")),
        ).fetchall()

        historico_7d = con.execute(
            """SELECT COUNT(*) AS n FROM turnos
               WHERE entregue_em IS NOT NULL
                 AND entregue_em >= ?
                 AND entregue_em <= ?""",
            (inicio_7d, agora.isoformat(timespec="seconds")),
        ).fetchone()["n"]

    mesas = {f"MESA {i}": [] for i in range(1, 6)}
    for t in turnos:
        mesas.setdefault(t["mesa"] or "SEM MESA", []).append(t)

    metricas = {
        "mesas": 5,
        "disponiveis": len(turnos),
        "andamento": sum(1 for t in turnos if t["turno_status"] == "AGUARDANDO_RECEBIMENTO"),
        "finalizadas": sum(1 for t in turnos if t["recebido_por"]),
        "historico_7d": historico_7d,
    }

    return render_template(
        "painel_central.html",
        mesas=mesas,
        metricas=metricas,
        visibilidade_limite=limite_24h,
        agora=agora,
        current_shift=get_current_shift(agora),
        operator_name=get_operator_name(),
    )

@app.route("/turnos")
def turnos_operacao():
    """Rota legada: mantém links antigos apontando para o Painel Central."""
    return redirect(url_for("painel_central"))


@app.route("/acompanhamento")
def acompanhamento():
    if get_operator_name() not in ACOMPANHAMENTO_USERS:
        return redirect(url_for("dashboard"))

    ensure_turno_periodo_column()
    data = request.args.get("data") or now_local().strftime("%Y-%m-%d")
    periodo = (request.args.get("periodo") or "TODOS").strip()
    mesa = (request.args.get("mesa") or "TODAS").strip().upper()
    operador = (request.args.get("operador") or "TODOS").strip()

    where = ["t.data=?"]
    params = [data]
    if periodo != "TODOS":
        where.append("t.periodo=?")
        params.append(periodo)
    if mesa != "TODAS":
        where.append("t.mesa=?")
        params.append(mesa)
    if operador != "TODOS":
        where.append("t.operador=?")
        params.append(operador)

    with get_db() as con:
        turnos = con.execute(
            f"""SELECT t.*,
                      (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
                      (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id) AS total_triagem,
                      (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
                      (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias,
                      (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os,
                      (SELECT COUNT(*) FROM permanencias p WHERE p.turno_id=t.id) AS total_permanencias,
                      (SELECT COUNT(*) FROM corridas_agendadas c WHERE c.turno_id=t.id) AS total_agendadas
               FROM turnos t
               WHERE {' AND '.join(where)}
               ORDER BY CASE t.periodo WHEN '1º TURNO' THEN 1 WHEN '2º TURNO' THEN 2 WHEN '3º TURNO' THEN 3 ELSE 9 END,
                        CASE t.mesa WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3 WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
                        t.id DESC""",
            tuple(params),
        ).fetchall()

    metricas = {
        "total": len(turnos),
        "passagens": sum(1 for t in turnos if t["passagem_finalizada_em"]),
        "triagens": sum(1 for t in turnos if t["triagem_finalizada_em"]),
        "recebidas": sum(1 for t in turnos if t["recebido_por"]),
        "aguardando": sum(1 for t in turnos if t["turno_status"] == "AGUARDANDO_RECEBIMENTO"),
    }

    return render_template(
        "acompanhamento.html",
        turnos=turnos,
        data=data,
        periodo=periodo,
        mesa=mesa,
        operador=operador,
        operadores=OPERATORS,
        metricas=metricas,
    )


@app.route("/registros")
def registros():
    blocked = require_admin()
    if blocked:
        return blocked
    with get_db() as con:
        turnos = con.execute(
            """SELECT t.*,
                      (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
                      (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id) AS total_triagem,
                      (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
                      (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias
               FROM turnos t
               WHERE t.turno_status IN ('AGUARDANDO_RECEBIMENTO','RECEBIDA')
                  OR t.triagem_finalizada_em IS NOT NULL
               ORDER BY t.data DESC, t.id DESC"""
        ).fetchall()
    return render_template("registros.html", turnos=turnos)

@app.route("/ocorrencias", methods=["GET", "POST"])
def ocorrencias():
    if request.method == "POST":
        categoria = request.form.get("categoria", "").strip().upper()
        if categoria not in {"ACIDENTE", "REGIAO_SEM_ACESSO", "OUTRO_INCIDENTE"}:
            return redirect(url_for("ocorrencias"))

        agora = now_local().isoformat(timespec="seconds")
        with get_db() as con:
            con.execute(
                """INSERT INTO ocorrencias(
                    turno_id, operador, categoria, classificacao, os,
                    data_ocorrencia, horario_ocorrencia, municipio_local,
                    descricao, origem_destino, jornada_uso, quantidade_corridas,
                    regiao, tipo_incidente, evidencias, criado_em
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    session.get("turno_id"),
                    get_operator_name(),
                    categoria,
                    request.form.get("classificacao", "").strip(),
                    request.form.get("os", "").strip(),
                    request.form.get("data_ocorrencia", "").strip(),
                    request.form.get("horario_ocorrencia", "").strip(),
                    request.form.get("municipio_local", "").strip(),
                    request.form.get("descricao", "").strip(),
                    request.form.get("origem_destino", "").strip(),
                    request.form.get("jornada_uso", "").strip(),
                    request.form.get("quantidade_corridas", "").strip(),
                    request.form.get("regiao", "").strip(),
                    request.form.get("tipo_incidente", "").strip(),
                    request.form.get("evidencias", "").strip(),
                    agora,
                ),
            )
        return redirect(url_for("ocorrencias", salvo=1))

    with get_db() as con:
        registros = con.execute(
            """SELECT * FROM ocorrencias
               ORDER BY id DESC LIMIT 12"""
        ).fetchall()
    return render_template(
        "ocorrencias.html",
        registros=registros,
        salvo=request.args.get("salvo") == "1",
        data_default=now_local().strftime("%Y-%m-%d"),
    )

@app.route("/deslocados")
def deslocados():
    return render_template("deslocados.html")


@app.route("/historico")
def historico():
    """Histórico operacional unificado, visível para todos os analistas.

    A consulta fica em uma única tela e organiza cada passagem por:
    TURNO → MESA → ANALISTA, com os registros da operação disponíveis
    dentro do próprio item expansível.
    """
    ensure_turno_periodo_column()
    data = request.args.get("data") or now_local().strftime("%Y-%m-%d")
    periodo = (request.args.get("periodo") or "TODOS").strip()
    mesa = (request.args.get("mesa") or "TODAS").strip().upper()
    operador = (request.args.get("operador") or "TODOS").strip()

    where = ["t.data=?"]
    params = [data]
    if periodo != "TODOS":
        where.append("t.periodo=?")
        params.append(periodo)
    if mesa != "TODAS":
        where.append("t.mesa=?")
        params.append(mesa)
    if operador != "TODOS":
        where.append("t.operador=?")
        params.append(operador)

    with get_db() as con:
        turnos = con.execute(
            f"""SELECT t.*,
                      (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
                      (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id AND tr.mostrar=1) AS total_triagem,
                      (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
                      (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias,
                      (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os,
                      (SELECT COUNT(*) FROM permanencias p WHERE p.turno_id=t.id) AS total_permanencias,
                      (SELECT COUNT(*) FROM corridas_agendadas c WHERE c.turno_id=t.id) AS total_agendadas
               FROM turnos t
               WHERE {' AND '.join(where)}
               ORDER BY CASE t.periodo WHEN '1º TURNO' THEN 1 WHEN '2º TURNO' THEN 2 WHEN '3º TURNO' THEN 3 ELSE 9 END,
                        CASE t.mesa WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3 WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
                        t.id DESC""",
            tuple(params),
        ).fetchall()

        detalhes = {}
        for t in turnos:
            tid = t["id"]
            detalhes[tid] = {
                "questionarios": con.execute(
                    "SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id",
                    (tid,),
                ).fetchall(),
                "triagens": con.execute(
                    "SELECT malha, cidade, motorista, jornada, status, mostrar FROM triagens WHERE turno_id=? ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END, malha, cidade, motorista",
                    (tid,),
                ).fetchall(),
                "deslocados": con.execute(
                    "SELECT motorista, origem, destino, criado_em FROM deslocados WHERE turno_id=? ORDER BY id",
                    (tid,),
                ).fetchall(),
                "ocorrencias": con.execute(
                    "SELECT categoria, classificacao, os, municipio_local, descricao, criado_em FROM ocorrencias WHERE turno_id=? ORDER BY id",
                    (tid,),
                ).fetchall(),
                "os_sla": con.execute(
                    "SELECT os, cliente, tipo, cidade, disparo, aceite, agendamento, chegada, resultado FROM os_sla WHERE turno_id=? ORDER BY id",
                    (tid,),
                ).fetchall(),
                "observacoes": con.execute(
                    "SELECT texto, criado_em FROM observacoes WHERE turno_id=? ORDER BY id",
                    (tid,),
                ).fetchall(),
                "permanencias": con.execute("SELECT local, motorista, ate_horas, observacao, criado_em FROM permanencias WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "corridas_agendadas": con.execute("SELECT os, cliente, regiao, horario, criado_em FROM corridas_agendadas WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
            }

    return render_template(
        "historico.html",
        turnos=turnos,
        detalhes=detalhes,
        data=data,
        periodo=periodo,
        mesa=mesa,
        operador=operador,
        operadores=OPERATORS,
    )

@app.route("/historico/troca")
def historico_troca():
    data = request.args.get("data") or now_local().strftime("%Y-%m-%d")
    with get_db() as con:
        turnos = con.execute(
            """SELECT t.*,
                      (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_itens,
                      (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id AND tr.mostrar=1) AS total_triagem,
                      (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os,
                      (SELECT COUNT(*) FROM permanencias p WHERE p.turno_id=t.id) AS total_permanencias,
                      (SELECT COUNT(*) FROM corridas_agendadas c WHERE c.turno_id=t.id) AS total_agendadas,
                      (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados
               FROM turnos t
               WHERE t.data=? AND t.troca_enviada=1
               ORDER BY t.id DESC""",
            (data,),
        ).fetchall()
    return render_template("historico_troca.html", data=data, turnos=turnos)


@app.route("/historico/triagem")
def historico_triagem():
    data = request.args.get("data") or now_local().strftime("%Y-%m-%d")
    with get_db() as con:
        grupos = con.execute(
            """SELECT t.id, t.data, t.criado_em, t.operador,
                      COUNT(tr.id) AS total_registros,
                      COUNT(DISTINCT tr.malha) AS total_malhas,
                      COUNT(DISTINCT tr.cidade) AS total_cidades
               FROM turnos t
               JOIN triagens tr ON tr.turno_id=t.id
               WHERE t.data=?
               GROUP BY t.id
               ORDER BY t.id DESC""",
            (data,),
        ).fetchall()

        detalhes = {}
        for g in grupos:
            detalhes[g["id"]] = con.execute(
                """SELECT malha, cidade, motorista, jornada, status, mostrar
                   FROM triagens
                   WHERE turno_id=?
                   ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END,
                            malha, cidade, motorista""",
                (g["id"],),
            ).fetchall()

    return render_template(
        "historico_triagem.html",
        data=data,
        grupos=grupos,
        detalhes=detalhes,
    )


# Compatibilidade com o histórico antigo por data.
@app.route("/historico/<data>")
def historico_data(data):
    return redirect(url_for("historico_troca", data=data))


@app.route("/fechamento")
def fechamento():
    requested_id = request.args.get("turno_id", type=int)
    conn = get_db()
    turno = conn.execute("SELECT * FROM turnos WHERE id = ?", (requested_id,)).fetchone() if requested_id else conn.execute("SELECT * FROM turnos ORDER BY id DESC LIMIT 1").fetchone()
    if not turno:
        conn.close()
        return redirect(url_for("triagem"))
    rows = conn.execute("""SELECT malha, cidade, motorista, status, jornada FROM triagens WHERE turno_id = ? AND mostrar = 1 ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END, malha, cidade, motorista""", (turno["id"],)).fetchall()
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
        mesa=turno["mesa"] or "MESA NÃO INFORMADA",
        data_display=f"{turno['data'][8:10]}/{turno['data'][5:7]}/{turno['data'][0:4]}",
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
