// Servidor local para ver as telas no navegador (sem Cloudflare), usando o
// SQLite em memória com alguns dados de exemplo. Uso: node test/serve.mjs [porta]

import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { handle, templateEnv } from "../src/app.js";
import { createSqliteDb } from "./sqlite-db.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const env = { APP_PASSWORD: "senha-teste", SECRET_KEY: "chave-teste" };
const db = createSqliteDb();
templateEnv();
if (process.env.FAKE_NOW) globalThis.__ATZ_FAKE_NOW__ = Date.parse(process.env.FAKE_NOW);

const TYPES = { ".css": "text/css", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".js": "text/javascript" };

async function call(method, url, { form, cookie } = {}) {
  const init = { method, headers: {} };
  if (cookie) init.headers.Cookie = cookie;
  if (form) {
    init.body = new URLSearchParams(form).toString();
    init.headers["Content-Type"] = "application/x-www-form-urlencoded";
  }
  const res = await handle(new Request("http://localhost" + url, init), env, db);
  return { res, cookie: (res.headers.get("Set-Cookie") || "").split(";")[0] || cookie };
}

// Dados de exemplo: uma passagem da MESA 1 aguardando recebimento + chat.
async function seed() {
  let { cookie } = await call("POST", "/login", { form: { usuario: "Bárbara", senha: env.APP_PASSWORD } });
  ({ cookie } = await call("POST", "/troca-de-turno", { form: { mesa: "MESA 1" }, cookie }));
  await call("POST", "/troca-de-turno/registrar/1", {
    cookie,
    form: {
      card_0: "1", detail_0: "Demanda aberta em Rio Verde aguardando motorista.",
      engrenos_3: "SIM", detail_3: "Engreno OS 88123", desloc_motorista_5: "João Teste", desloc_regiao_5: "Anápolis/GO",
      observacao_geral: "Plantão tranquilo, atenção para chuva em Goiás.", ag_os_0: "OS-777", ag_cliente_0: "RUMO", ag_regiao_0: "Rio Verde/GO", ag_horario_0: "04:30",
    },
  });
  await call("GET", "/triagem/RUMO/MESA_1/S%C3%A3o%20Jos%C3%A9%20do%20Rio%20Preto/SP", { cookie });
  const drivers = await db.all("SELECT nome FROM motoristas WHERE cidade='São José do Rio Preto/SP' ORDER BY nome");
  const form = [["malha", "RUMO - MESA 1"], ["cidade", "São José do Rio Preto/SP"], ["data", "2026-09-27"]];
  drivers.forEach((d, i) => {
    const key = `RUMO__MESA 1__São José do Rio Preto/SP__${i}`;
    form.push(["driver_key", `São José do Rio Preto/SP|||${d.nome}|||${i}`], [`jornada_${key}`, `0${8 - (i % 5)}:30`], [`status_${key}`, i % 3 ? "DISPONÍVEL" : "INDISPONÍVEL"], [`mostrar_${key}`, "on"]);
  });
  const body = new URLSearchParams(form).toString();
  await handle(new Request("http://localhost/triagem/salvar", { method: "POST", body, headers: { Cookie: cookie, "Content-Type": "application/x-www-form-urlencoded" } }), env, db);
  await call("POST", "/triagem/RUMO/finalizar", { cookie });
  await call("POST", "/triagem/finalizar", { cookie, form: { turno_id: "1" } });
  await call("POST", "/chat/send", { cookie, form: { kind: "MESA", key: "MESA 1", message: "Passagem da MESA 1 disponível, pessoal." } });
  await call("POST", "/chat/send", { cookie, form: { kind: "GERAL", message: "Bom plantão a todos!" } });
}

await seed();

const port = Number(process.argv[2] || 8787);
http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, `http://localhost:${port}`);
    if (url.pathname.startsWith("/static/")) {
      const file = path.join(root, "public", decodeURIComponent(url.pathname));
      if (file.startsWith(path.join(root, "public")) && fs.existsSync(file)) {
        res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" });
        return fs.createReadStream(file).pipe(res);
      }
      res.writeHead(404); return res.end();
    }
    const chunks = [];
    for await (const c of req) chunks.push(c);
    const body = chunks.length ? Buffer.concat(chunks) : undefined;
    const request = new Request(url, { method: req.method, headers: req.headers, body: ["GET", "HEAD"].includes(req.method) ? undefined : body });
    const response = await handle(request, env, db);
    const headers = {};
    response.headers.forEach((v, k) => { headers[k] = v; });
    res.writeHead(response.status, headers);
    res.end(Buffer.from(await response.arrayBuffer()));
  } catch (e) {
    console.error(e);
    res.writeHead(500); res.end(String(e));
  }
}).listen(port, () => console.log(`ATZ Turno local em http://localhost:${port} (senha: ${env.APP_PASSWORD})`));
