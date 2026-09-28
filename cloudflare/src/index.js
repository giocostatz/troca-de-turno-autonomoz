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
      // Diagnóstico TEMPORÁRIO (só SELECT 1): mede quantas consultas cabem numa requisição.
      const u = new URL(request.url);
      if (u.pathname === "/__diag" && u.searchParams.get("t") === "k93hQ2xv7Lp") {
        const n = Math.min(Number(u.searchParams.get("n") || 10), 200);
        const mode = u.searchParams.get("mode") || "seq";
        let done = 0;
        try {
          if (mode === "tx") await db.tx(async (t) => { for (let i = 0; i < n; i++) { await t.get("SELECT 1 AS ok"); done++; } });
          else for (let i = 0; i < n; i++) { await db.get("SELECT 1 AS ok"); done++; }
          return new Response(`ok mode=${mode} n=${n} done=${done}`);
        } catch (e) {
          return new Response(`falhou mode=${mode} depois de ${done} consultas: ${e.message}`);
        }
      }
      return await handle(request, env, db);
    } catch (err) {
      console.error("Erro ao atender", request.method, new URL(request.url).pathname, err?.stack || err);
      // Mostra só a mensagem técnica (sem stack e sem credenciais) para facilitar o suporte.
      const detail = String(err?.message || err)
        .replace(/postgres(?:ql)?:\/\/[^\s@]*@/gi, "postgresql://***@")
        .slice(0, 300)
        .replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
      return new Response(
        `<h1>Erro interno</h1><p>Não foi possível concluir a operação. Tente novamente em instantes.</p><p style="color:#888;font:12px monospace">Detalhe: ${detail}</p>`,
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
