// Ponto de entrada do Cloudflare Worker.
//  - fetch: atende o site (arquivos em /static são servidos direto pelos assets).
//  - scheduled: consulta diária ao banco para o Supabase gratuito não pausar.

import { handle, templateEnv } from "./app.js";
import { createPgDb } from "./pg.js";

// Interpreta os templates na inicialização da instância (fora do tempo de cada requisição).
templateEnv();

export default {
  async fetch(request, env, ctx) {
    let db;
    try {
      db = createPgDb(env);
      return await handle(request, env, db);
    } catch (err) {
      console.error("Erro ao atender", request.method, new URL(request.url).pathname, err?.stack || err);
      return new Response(
        "<h1>Erro interno</h1><p>Não foi possível concluir a operação. Tente novamente em instantes.</p>",
        { status: 500, headers: { "Content-Type": "text/html; charset=utf-8" } },
      );
    } finally {
      if (db) ctx.waitUntil(db.close());
    }
  },

  async scheduled(controller, env, ctx) {
    const db = createPgDb(env);
    try {
      const row = await db.get("SELECT COUNT(*) AS n FROM turnos");
      console.log(`[keepalive] banco ativo, turnos=${row.n}`);
    } finally {
      ctx.waitUntil(db.close());
    }
  },
};
