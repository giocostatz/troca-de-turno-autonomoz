"""Render entrypoint for the persistent Supabase-backed application."""
import os

supabase_url = os.environ.get("SUPABASE_DATABASE_URL", "").strip()

# Nunca permita que o serviço online caia silenciosamente no SQLite local
# ou no antigo DATABASE_URL do Render durante a migração.
if not supabase_url:
    raise RuntimeError(
        "SUPABASE_DATABASE_URL não está configurada no Render. "
        "O serviço não será iniciado para evitar gravar dados em banco efêmero."
    )

os.environ["DATABASE_URL"] = supabase_url

# O app legado possui vários sqlite3.connect(...). Fazemos o roteamento
# explicitamente antes de importar app.py.
import sqlite3
from db_compat import connect as _db_connect, ConnectionCompat
sqlite3.connect = _db_connect

# init_db() do app legado usa executescript() apenas para criar o schema SQLite.
# O schema permanente já existe no Supabase via migration, então essa etapa
# não deve tentar executar DDL SQLite contra o PostgreSQL.
def _skip_sqlite_schema_script(self, script):
    return self

ConnectionCompat.executescript = _skip_sqlite_schema_script

import psycopg2
import app as _base
from flask import render_template, request

app = _base.app


def ensure_turno_periodo_column():
    """Garante a coluna usada pelos filtros de período do Histórico."""
    with psycopg2.connect(supabase_url) as con:
        with con.cursor() as cur:
            cur.execute(
                "ALTER TABLE public.turnos ADD COLUMN IF NOT EXISTS periodo TEXT"
            )


def verify_supabase_connection():
    """Valida a conexão no boot sem expor a string de conexão nos logs."""
    with psycopg2.connect(supabase_url) as con:
        with con.cursor() as cur:
            cur.execute("SELECT current_database(), current_schema()")
            database, schema = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM public.turnos")
            total = cur.fetchone()[0]
    print(f"[DB] Supabase conectado: database={database}, schema={schema}, turnos={total}", flush=True)


ensure_turno_periodo_column()
verify_supabase_connection()


def historico_permanente():
    """Show the complete permanent archive unless a date is selected."""
    ensure_turno_periodo_column()
    data = (request.args.get("data") or "").strip()
    periodo = (request.args.get("periodo") or "TODOS").strip()
    mesa = (request.args.get("mesa") or "TODAS").strip().upper()
    operador = (request.args.get("operador") or "TODOS").strip()

    where = []
    params = []
    if data:
        where.append("t.data=?")
        params.append(data)
    if periodo != "TODOS":
        where.append("t.periodo=?")
        params.append(periodo)
    if mesa != "TODAS":
        where.append("t.mesa=?")
        params.append(mesa)
    if operador != "TODOS":
        where.append("t.operador=?")
        params.append(operador)

    with _base.get_db() as con:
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
               {('WHERE ' + ' AND '.join(where)) if where else ''}
               ORDER BY CASE t.periodo WHEN '1º TURNO' THEN 1 WHEN '2º TURNO' THEN 2 WHEN '3º TURNO' THEN 3 ELSE 9 END,
                        CASE t.mesa WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3 WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
                        t.id DESC""",
            tuple(params),
        ).fetchall()

        detalhes = {}
        for t in turnos:
            tid = t["id"]
            detalhes[tid] = {
                "questionarios": con.execute("SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "triagens": con.execute("SELECT malha, cidade, motorista, jornada, status, mostrar FROM triagens WHERE turno_id=? ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END, malha, cidade, motorista", (tid,)).fetchall(),
                "deslocados": con.execute("SELECT motorista, origem, destino, criado_em FROM deslocados WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "ocorrencias": con.execute("SELECT categoria, classificacao, os, municipio_local, descricao, criado_em FROM ocorrencias WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "os_sla": con.execute("SELECT os, cliente, tipo, cidade, disparo, aceite, agendamento, chegada, resultado FROM os_sla WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "observacoes": con.execute("SELECT texto, criado_em FROM observacoes WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "permanencias": con.execute("SELECT local, motorista, ate_horas, observacao, criado_em FROM permanencias WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
                "corridas_agendadas": con.execute("SELECT os, cliente, regiao, horario, criado_em FROM corridas_agendadas WHERE turno_id=? ORDER BY id", (tid,)).fetchall(),
            }

    return render_template("historico.html", turnos=turnos, detalhes=detalhes, data=data, periodo=periodo, mesa=mesa, operador=operador, operadores=_base.OPERATORS)


app.view_functions["historico"] = historico_permanente
