// Conexão com o Postgres do Supabase via postgres.js (compatível com Workers).
// As consultas do app são escritas com "?" (como no app original) e aqui
// viram $1, $2... antes de ir para o banco.

import postgres from "postgres";

const SUPABASE_PROJECT_REF = "qcuccvanrdxjuphdmjse";

// Mesmo ajuste do db_compat.py: o pooler do Supabase exige o usuário
// "postgres.<ref>"; URLs copiadas às vezes vêm só com "postgres".
export function normalizeDatabaseUrl(raw) {
  const url = String(raw || "").trim();
  if (!url) return url;
  try {
    const u = new URL(url);
    if (u.hostname.toLowerCase().endsWith(".pooler.supabase.com") && decodeURIComponent(u.username) === "postgres") {
      u.username = `postgres.${SUPABASE_PROJECT_REF}`;
    }
    if (!u.searchParams.has("sslmode")) u.searchParams.set("sslmode", "require");
    return u.toString();
  } catch {
    return url;
  }
}

export function toDollarParams(query) {
  let n = 0;
  let out = "";
  let quote = null;
  for (let i = 0; i < query.length; i++) {
    const c = query[i];
    if (quote) {
      out += c;
      if (c === quote) quote = null;
      continue;
    }
    if (c === "'" || c === '"') { quote = c; out += c; continue; }
    if (c === "?") { out += `$${++n}`; continue; }
    out += c;
  }
  return out;
}

const clean = (params) => (params || []).map((p) => (p === undefined ? null : p));
const plain = (rows) => Array.from(rows, (r) => ({ ...r }));

function wrap(sql, dialect) {
  const db = {
    dialect,
    async all(query, params) {
      return plain(await sql.unsafe(toDollarParams(query), clean(params)));
    },
    async get(query, params) {
      const rows = await db.all(query, params);
      return rows[0] || null;
    },
    async run(query, params) {
      const rows = await sql.unsafe(toDollarParams(query), clean(params));
      return { rows: plain(rows), changes: rows.count };
    },
    async tx(fn) {
      if (!sql.begin) return fn(db); // já dentro de uma transação
      return sql.begin((t) => fn(wrap(t, dialect)));
    },
  };
  return db;
}

export function createPgDb(env) {
  const url = env.HYPERDRIVE?.connectionString || normalizeDatabaseUrl(env.DATABASE_URL || env.SUPABASE_DATABASE_URL);
  if (!url) throw new Error("DATABASE_URL não configurada: o app não sobe sem o banco do Supabase.");
  const sql = postgres(url, {
    max: 1,
    prepare: false,
    fetch_types: false,
    connect_timeout: 10,
    idle_timeout: 5,
    types: {
      // COUNT(*), ids (bigint) e SUM(...) chegam como número, igual ao Python.
      int8: { to: 20, from: [20], serialize: (x) => String(x), parse: (x) => Number(x) },
      numeric: { to: 1700, from: [1700], serialize: (x) => String(x), parse: (x) => Number(x) },
    },
  });
  const db = wrap(sql, "pg");
  db.close = () => sql.end({ timeout: 2 });
  return db;
}
