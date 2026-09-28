// Banco SQLite em memória (node:sqlite) com o mesmo esquema do Supabase,
// usado só nos testes locais. O app escreve SQL portável, então as mesmas
// consultas rodam aqui e no Postgres.

import { DatabaseSync } from "node:sqlite";
import { RUMO_CITIES, RUMO_DRIVER_SEED } from "../src/data.js";

const SCHEMA = `
CREATE TABLE turnos (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, criado_em TEXT NOT NULL, operador TEXT,
  troca_enviada INTEGER DEFAULT 0, mesa TEXT, passagem_finalizada_em TEXT, triagem_finalizada_em TEXT,
  turno_finalizado_em TEXT, entregue_em TEXT, recebido_por TEXT, recebido_em TEXT,
  turno_status TEXT DEFAULT 'EM_ANDAMENTO', periodo TEXT);
CREATE TABLE triagens (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, cidade TEXT, motorista TEXT, malha TEXT DEFAULT 'MRS', jornada TEXT, status TEXT, mostrar INTEGER DEFAULT 1, criado_em TEXT NOT NULL);
CREATE TABLE deslocados (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, motorista TEXT, origem TEXT, destino TEXT, criado_em TEXT NOT NULL);
CREATE TABLE os_sla (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, os TEXT, cliente TEXT, tipo TEXT, cidade TEXT, disparo TEXT, aceite TEXT, agendamento TEXT, chegada TEXT, resultado TEXT, criado_em TEXT NOT NULL);
CREATE TABLE observacoes (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, texto TEXT, criado_em TEXT NOT NULL);
CREATE TABLE permanencias (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, local TEXT NOT NULL, motorista TEXT, ate_horas TEXT, observacao TEXT, criado_em TEXT NOT NULL);
CREATE TABLE corridas_agendadas (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, os TEXT NOT NULL, cliente TEXT, regiao TEXT, horario TEXT, criado_em TEXT NOT NULL);
CREATE TABLE avisos_operacionais (id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL, criado_por TEXT NOT NULL, criado_em TEXT NOT NULL, expira_em TEXT NOT NULL, ativo INTEGER DEFAULT 1);
CREATE TABLE ocorrencias (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER, operador TEXT, categoria TEXT NOT NULL, classificacao TEXT, os TEXT, data_ocorrencia TEXT, horario_ocorrencia TEXT, municipio_local TEXT, descricao TEXT, origem_destino TEXT, jornada_uso TEXT, quantidade_corridas TEXT, regiao TEXT, tipo_incidente TEXT, evidencias TEXT, criado_em TEXT NOT NULL);
CREATE TABLE questionarios (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, secao TEXT NOT NULL, pergunta TEXT NOT NULL, resposta TEXT NOT NULL, criado_em TEXT NOT NULL);
CREATE TABLE motoristas (id INTEGER PRIMARY KEY AUTOINCREMENT, cliente TEXT NOT NULL, mesa TEXT, bloco TEXT, cidade TEXT NOT NULL, nome TEXT NOT NULL, telefone TEXT, carro TEXT, placa TEXT, ativo INTEGER DEFAULT 1, UNIQUE(cliente, cidade, nome));
CREATE TABLE rumo_draft_cities (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL, bloco TEXT NOT NULL, cidade TEXT NOT NULL, concluida INTEGER DEFAULT 0, atualizado_em TEXT NOT NULL, UNIQUE(turno_id, mesa, cidade));
CREATE TABLE rumo_draft_triagens (id INTEGER PRIMARY KEY AUTOINCREMENT, turno_id INTEGER NOT NULL, mesa TEXT NOT NULL, bloco TEXT NOT NULL, cidade TEXT NOT NULL, motorista TEXT NOT NULL, jornada TEXT, status TEXT, mostrar INTEGER DEFAULT 1, atualizado_em TEXT NOT NULL, UNIQUE(turno_id, mesa, cidade, motorista));
CREATE TABLE chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT NOT NULL, recipient TEXT, channel_type TEXT NOT NULL, channel_key TEXT NOT NULL, message TEXT NOT NULL, turn_id INTEGER, is_system INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE chat_reads (message_id INTEGER NOT NULL, username TEXT NOT NULL, read_at TEXT NOT NULL, PRIMARY KEY(message_id, username));
CREATE TABLE user_mesas (username TEXT PRIMARY KEY, mesa TEXT, ativo INTEGER DEFAULT 1);
CREATE TABLE user_mesa_access (username TEXT NOT NULL, mesa TEXT NOT NULL, ativo INTEGER DEFAULT 1, PRIMARY KEY(username, mesa));
CREATE TABLE mesa_dinamica_ciclos (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, periodo TEXT NOT NULL, inicio_em TEXT NOT NULL, fim_em TEXT NOT NULL, atualizado_em TEXT NOT NULL, atualizado_por TEXT, salvo INTEGER DEFAULT 0, status TEXT DEFAULT 'ATIVA', UNIQUE(data, periodo));
CREATE TABLE mesa_dinamica_historico (id INTEGER PRIMARY KEY AUTOINCREMENT, ciclo_id INTEGER NOT NULL UNIQUE, data TEXT NOT NULL, periodo TEXT NOT NULL, salvo_em TEXT NOT NULL, salvo_por TEXT NOT NULL, arquivado_em TEXT NOT NULL);
CREATE TABLE mesa_dinamica_historico_itens (id INTEGER PRIMARY KEY AUTOINCREMENT, historico_id INTEGER NOT NULL, mesa TEXT NOT NULL, username TEXT NOT NULL, UNIQUE(historico_id, mesa, username));
CREATE TABLE mesa_dinamica (data TEXT NOT NULL, username TEXT NOT NULL, mesa TEXT NOT NULL, atualizado_por TEXT NOT NULL, atualizado_em TEXT NOT NULL, PRIMARY KEY(data, username, mesa));
CREATE TABLE notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'INFO', title TEXT NOT NULL, message TEXT NOT NULL, target_type TEXT NOT NULL DEFAULT 'ALL', target_value TEXT, link TEXT, read_by TEXT);
`;

export function createSqliteDb() {
  const raw = new DatabaseSync(":memory:");
  raw.exec(SCHEMA);
  const queries = [];

  const exec = (query, params = []) => {
    queries.push(query);
    const clean = params.map((p) => (p === undefined ? null : typeof p === "boolean" ? Number(p) : p));
    const stmt = raw.prepare(query);
    const rows = stmt.columns().length ? stmt.all(...clean) : (stmt.run(...clean), []);
    return rows.map((r) => ({ ...r }));
  };

  let depth = 0;
  const db = {
    dialect: "sqlite",
    queries,
    raw,
    async all(q, p) { return exec(q, p); },
    async get(q, p) { return exec(q, p)[0] || null; },
    async run(q, p) { const rows = exec(q, p); return { rows, changes: rows.length }; },
    async tx(fn) {
      if (depth > 0) return fn(db);
      depth++;
      raw.exec("BEGIN");
      try {
        const r = await fn(db);
        raw.exec("COMMIT");
        return r;
      } catch (e) {
        raw.exec("ROLLBACK");
        throw e;
      } finally {
        depth--;
      }
    },
    close() {},
  };

  // Mesmas sementes do app original (seed_rumo_drivers / seed_user_mesas).
  const mesa1Cities = new Set(Object.values(RUMO_CITIES["MESA 1"]).flat());
  for (const [cidade, bloco, nome, telefone, carro, placa] of RUMO_DRIVER_SEED) {
    if (!nome) continue;
    const mesa = mesa1Cities.has(cidade) || cidade === "Goianésia/GO" || cidade === "Ceres/GO" ? "MESA 1" : "MESA 2";
    exec(
      `INSERT INTO motoristas(cliente, mesa, bloco, cidade, nome, telefone, carro, placa) VALUES ('RUMO', ?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(cliente, cidade, nome) DO UPDATE SET mesa=excluded.mesa, bloco=excluded.bloco`,
      [mesa, bloco, cidade, nome, telefone, carro, placa],
    );
  }
  const bindings = {
    "Bárbara": ["MESA 1"], Nohanna: ["MESA 2"], "Fábio": ["MESA 3"], Silveira: ["MESA 4"], "Carlos Eduardo": ["MESA 5"],
    Gio: ["MESA 1", "MESA 2", "MESA 3", "MESA 4", "MESA 5"], Alisson: ["MESA 1", "MESA 2", "MESA 3", "MESA 4", "MESA 5"],
  };
  for (const [username, mesas] of Object.entries(bindings)) {
    exec("INSERT INTO user_mesas(username, mesa, ativo) VALUES (?,?,1) ON CONFLICT DO NOTHING", [username, mesas[0]]);
    for (const mesa of mesas) exec("INSERT INTO user_mesa_access(username, mesa, ativo) VALUES (?,?,1) ON CONFLICT DO NOTHING", [username, mesa]);
  }
  queries.length = 0;
  return db;
}
