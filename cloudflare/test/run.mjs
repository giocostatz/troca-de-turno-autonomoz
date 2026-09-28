// Teste de ponta a ponta: roda o app inteiro (as mesmas rotas e telas do
// Worker) contra um SQLite em memória, simulando vários operadores e turnos.
//   npm test

import { handle, templateEnv } from "../src/app.js";
import { createSqliteDb } from "./sqlite-db.mjs";

const env = { APP_PASSWORD: "senha-teste", SECRET_KEY: "chave-teste" };
const db = createSqliteDb();
templateEnv();

let failures = 0;
let checks = 0;
const timings = [];

function check(cond, msg) {
  checks++;
  if (!cond) { failures++; console.log("  ✗", msg); }
}

// Relógio fixo em horário de São Paulo (UTC-3).
function setClock(isoLocal) {
  globalThis.__ATZ_FAKE_NOW__ = Date.parse(isoLocal + "-03:00");
}

class Client {
  constructor(name) { this.name = name; this.cookie = ""; }

  async req(method, path, { form, json, headers = {} } = {}) {
    const init = { method, headers: { ...headers } };
    if (this.cookie) init.headers.Cookie = this.cookie;
    if (form) {
      const body = new URLSearchParams();
      for (const [k, v] of Array.isArray(form) ? form : Object.entries(form)) body.append(k, v);
      init.body = body.toString();
      init.headers["Content-Type"] = "application/x-www-form-urlencoded";
    }
    if (json) {
      init.body = JSON.stringify(json);
      init.headers["Content-Type"] = "application/json";
    }
    const t0 = performance.now();
    const res = await handle(new Request("https://atz.test" + path, init), env, db);
    const ms = performance.now() - t0;
    const setCookie = res.headers.get("Set-Cookie");
    if (setCookie) {
      const v = setCookie.split(";")[0];
      this.cookie = v.endsWith("=") ? "" : v;
    }
    const text = await res.text();
    timings.push({ path: `${method} ${path.split("?")[0]}`, ms, size: text.length });
    return { status: res.status, location: res.headers.get("Location"), text, json: () => JSON.parse(text) };
  }

  get(path, opts) { return this.req("GET", path, opts); }
  post(path, opts) { return this.req("POST", path, opts); }

  async login(password = env.APP_PASSWORD) {
    return this.post("/login", { form: { usuario: this.name, senha: password } });
  }
}

// Confere uma página HTML: status e ausência de restos de template/JS.
function page(res, label, mustContain = []) {
  check(res.status === 200, `${label}: status ${res.status} (esperado 200) ${res.location || ""} ${res.status >= 500 ? res.text.slice(0, 200) : ""}`);
  for (const bad of ["undefined", "[object Object]", "NaN", "{{", "{%"]) {
    // "undefined" pode aparecer legitimamente em JS das páginas; checamos fora de <script>.
    const html = res.text.replace(/<script[\s\S]*?<\/script>/g, "").replace(/<style[\s\S]*?<\/style>/g, "");
    check(!html.includes(bad), `${label}: contém "${bad}"`);
  }
  for (const s of mustContain) check(res.text.includes(s), `${label}: deveria conter "${s}"`);
}

function redirects(res, label, to) {
  check(res.status === 302, `${label}: status ${res.status} (esperado 302) ${res.status >= 500 ? res.text.slice(0, 300) : ""}`);
  if (to !== undefined) check((res.location || "").startsWith(to), `${label}: redireciona para ${res.location} (esperado ${to})`);
}

// Simula o envio de um formulário pelo navegador a partir do HTML renderizado.
function browserForm(html, formSelectorText) {
  let formHtml = html;
  if (formSelectorText) {
    const idx = html.indexOf(formSelectorText);
    const start = html.lastIndexOf("<form", idx);
    const end = html.indexOf("</form>", idx);
    formHtml = html.slice(start, end);
  }
  const fields = [];
  const attr = (tag, name) => {
    const m = new RegExp(`\\b${name}\\s*=\\s*("([^"]*)"|'([^']*)')`, "i").exec(tag);
    return m ? decode(m[2] ?? m[3]) : null;
  };
  const decode = (s) => s.replace(/&#34;/g, '"').replace(/&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  for (const m of formHtml.matchAll(/<input\b[^>]*>/gi)) {
    const tag = m[0];
    const name = attr(tag, "name");
    if (!name) continue;
    const type = (attr(tag, "type") || "text").toLowerCase();
    if ((type === "checkbox" || type === "radio") && !/\bchecked\b/i.test(tag)) continue;
    if (type === "submit" || type === "button") continue;
    fields.push([name, attr(tag, "value") ?? (type === "checkbox" ? "on" : "")]);
  }
  for (const m of formHtml.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/gi)) {
    const name = attr(m[1], "name");
    if (!name) continue;
    const options = [...m[2].matchAll(/<option\b([^>]*)>([\s\S]*?)<\/option>/gi)];
    const sel = options.find((o) => /\bselected\b/i.test(o[1])) || options[0];
    if (sel) fields.push([name, attr(sel[1], "value") ?? decode(sel[2].trim())]);
  }
  for (const m of formHtml.matchAll(/<textarea\b([^>]*)>([\s\S]*?)<\/textarea>/gi)) {
    const name = attr(m[1], "name");
    if (name) fields.push([name, decode(m[2])]);
  }
  return fields;
}

const setField = (fields, name, value) => {
  const f = fields.find(([n]) => n === name);
  if (f) f[1] = value; else fields.push([name, value]);
  return fields;
};

// ---------------------------------------------------------------------------

async function main() {
  // ===== 3º turno (madrugada) =====
  setClock("2026-09-27T23:30:00");

  const anon = new Client("anon");
  redirects(await anon.get("/"), "GET / sem login", "/login");
  redirects(await anon.get("/historico"), "GET /historico sem login", "/login");
  redirects(await anon.get("/nao-existe"), "404 sem login", "/login");
  page(await anon.get("/login"), "login", ["Bárbara", "Supervisão"]);
  const bad = await new Client("Bárbara").login("errada");
  page(bad, "login senha errada", ["Usuário ou senha incorretos."]);
  const intruso = await new Client("Hacker").login();
  page(intruso, "login usuário não autorizado", ["Usuário ou senha incorretos."]);

  const barbara = new Client("Bárbara");
  redirects(await barbara.login(), "login Bárbara", "/");
  page(await barbara.get("/"), "dashboard Bárbara", ["Bárbara", "MADRUGADA"]);
  check((await barbara.get("/nao-existe")).status === 404, "404 logado");
  check((await barbara.get("/triagem/finalizar")).status === 302, "GET em rota só-POST cai na rota de malha (como no Werkzeug)");

  for (const [path, must] of [
    ["/mesas", []], ["/chat", ["MESA 1"]], ["/sla", []], ["/ocorrencias", []], ["/historico", []],
    ["/historico/troca", []], ["/historico/triagem", []], ["/painel-central", ["PAINEL CENTRAL"]], ["/deslocados", []],
    ["/triagem", []], ["/troca-de-turno", ["MESA 1", "MESA 5"]],
  ]) page(await barbara.get(path), `GET ${path}`, must);
  redirects(await barbara.get("/turnos"), "/turnos legado", "/painel-central");
  redirects(await barbara.get("/focal"), "focal bloqueado p/ Bárbara", "/");
  redirects(await barbara.get("/acompanhamento"), "acompanhamento bloqueado", "/");
  redirects(await barbara.get("/registros"), "registros bloqueado", "/");
  redirects(await barbara.get("/fechamento"), "fechamento sem turnos", "/triagem");
  redirects(await barbara.get("/historico/2026-09-01"), "historico por data legado", "/historico/troca?data=2026-09-01");

  // --- Troca de turno da Bárbara na MESA 1 ---
  let r = await barbara.post("/troca-de-turno", { form: { mesa: "MESA 1" } });
  redirects(r, "escolher MESA 1", "/turno/1/opcoes");
  page(await barbara.get("/turno/1/opcoes"), "opções do turno");
  redirects(await barbara.get("/troca-de-turno"), "troca em andamento volta às opções", "/turno/1/opcoes");
  const q = await barbara.get("/questionario?turno_id=1");
  page(q, "questionário", ["MESA 1", "CORRIDAS AGENDADAS"]);

  // Sem deslocamento marcado -> volta ao questionário
  r = await barbara.post("/troca-de-turno/registrar/1", { form: { observacao_geral: "teste" } });
  redirects(r, "troca sem deslocamento", "/questionario?turno_id=1#deslocamento-obrigatorio");

  const qFields = browserForm(q.text, "registrar");
  setField(qFields, "card_0", "1");
  setField(qFields, "detail_0", "Demanda aberta em Rio Verde");
  setField(qFields, "engrenos_3", "SIM");
  setField(qFields, "detail_3", "Engreno OS 123");
  setField(qFields, "desloc_motorista_5", "João Teste");
  setField(qFields, "desloc_regiao_5", "Anápolis/GO");
  setField(qFields, "observacao_geral", "Observação <b>com HTML</b> & acentuação");
  setField(qFields, "ag_os_0", "OS-777");
  setField(qFields, "ag_cliente_0", "RUMO");
  setField(qFields, "ag_horario_0", "04:30");
  r = await barbara.post("/troca-de-turno/registrar/1", { form: qFields });
  redirects(r, "registrar troca", "/troca-de-turno/revisao?turno_id=1");
  const rev = await barbara.get("/troca-de-turno/revisao?turno_id=1");
  page(rev, "revisão da troca", ["Demanda aberta em Rio Verde", "SIM — Engreno OS 123", "OS-777", "&lt;b&gt;com HTML&lt;/b&gt;"]);
  const nq = (await db.get("SELECT COUNT(*) AS n FROM questionarios WHERE turno_id=1")).n;
  check(nq === 3, `questionário gravou 3 respostas (gravou ${nq})`);
  // Reenvio não duplica
  await barbara.post("/troca-de-turno/registrar/1", { form: qFields });
  check((await db.get("SELECT COUNT(*) AS n FROM questionarios WHERE turno_id=1")).n === 3, "reenvio não duplica respostas");

  // --- Triagem Rumo (MESA 1) ---
  page(await barbara.get("/triagem"), "triagem (clientes)", ["RUMO"]);
  redirects(await barbara.get("/triagem/MRS?turno_id=1"), "MRS bloqueada na MESA 1", "/triagem?turno_id=1");
  page(await barbara.get("/triagem/RUMO"), "triagem Rumo (mesas)", ["MESA 1"]);
  const mesaPage = await barbara.get("/triagem/RUMO/MESA_1");
  page(mesaPage, "triagem Rumo MESA 1", ["São José do Rio Preto/SP"]);
  const cityHref = /href="(\/triagem\/RUMO\/MESA_1\/[^"]*Rio%20Preto[^"]*)"/.exec(mesaPage.text);
  check(!!cityHref, "link da cidade no formato do Flask");
  const cityPage = await barbara.get(cityHref ? cityHref[1] : "/triagem/RUMO/MESA_1/S%C3%A3o%20Jos%C3%A9%20do%20Rio%20Preto/SP");
  page(cityPage, "triagem Rumo cidade", ["Alankenis Feitosa Matos"]);
  const cityFields = browserForm(cityPage.text, "salvar");
  check(cityFields.filter(([n]) => n === "driver_key").length === 8, `8 motoristas marcados em Rio Preto (${cityFields.filter(([n]) => n === "driver_key").length})`);
  r = await barbara.post("/triagem/salvar", { form: cityFields });
  redirects(r, "salvar cidade Rumo", "/triagem/RUMO/MESA_1");
  page(await barbara.get("/triagem/RUMO/MESA_1"), "mesa após salvar cidade");
  page(await barbara.get(cityHref[1]), "cidade já visitada");
  page(await barbara.get("/triagem/RUMO/revisao"), "revisão Rumo", ["São José do Rio Preto/SP"]);
  r = await barbara.post("/triagem/RUMO/finalizar");
  redirects(r, "finalizar Rumo", "/triagem/conclusao?turno_id=1");
  check((await db.get("SELECT COUNT(*) AS n FROM triagens WHERE turno_id=1 AND malha='RUMO - MESA 1'")).n === 8, "8 triagens Rumo gravadas");
  check((await db.get("SELECT COUNT(*) AS n FROM rumo_draft_triagens")).n === 0, "rascunho Rumo limpo");
  const concl = await barbara.get("/triagem/conclusao?turno_id=1");
  page(concl, "conclusão da triagem", ["RUMO - MESA 1"]);
  r = await barbara.post("/triagem/finalizar", { form: { turno_id: "1" } });
  redirects(r, "finalizar triagem", "/registros/confirmacao/1");
  page(await barbara.get("/registros/confirmacao/1"), "confirmação");
  const t1 = await db.get("SELECT * FROM turnos WHERE id=1");
  check(t1.turno_status === "AGUARDANDO_RECEBIMENTO" && t1.periodo === "3º TURNO" && t1.data === "2026-09-27", "turno 1 aguardando recebimento");
  check((await db.get("SELECT COUNT(*) AS n FROM chat_messages WHERE is_system=1 AND channel_key='MESA 1'")).n === 1, "aviso de passagem no chat da MESA 1");

  // Autor não pode assumir a própria passagem
  const recB = await barbara.get("/passagem/1");
  page(recB, "recebimento (autor)");
  redirects(await barbara.post("/passagem/1/assumir"), "autor tenta assumir", "/passagem/1");

  // --- Chat e notificações ---
  let j = (await barbara.post("/chat/send", { form: { kind: "MESA", key: "MESA 1", message: "Olá mesa 1" } })).json();
  check(j.ok && j.id, "chat: enviar na MESA 1");
  j = (await barbara.post("/chat/send", { form: { kind: "PRIVADA", key: "Gio", message: "Oi Gio" } })).json();
  check(j.ok, "chat: mensagem privada");
  check((await barbara.post("/chat/send", { form: { kind: "MESA", key: "MESA 9", message: "x" } })).status === 403, "chat: mesa inválida 403");
  check((await barbara.post("/chat/send", { form: { kind: "GERAL", message: "" } })).status === 400, "chat: vazia 400");
  j = (await barbara.post("/chat/send", { form: { kind: "GERAL", message: "Bom plantão" } })).json();
  check(j.ok, "chat: geral");
  j = (await barbara.get("/chat/messages?kind=MESA&key=MESA%201")).json();
  check(Array.isArray(j) && j.length === 2 && j[0].is_system === 1 && j[1].message === "Olá mesa 1", "chat: mensagens da MESA 1 em ordem");

  // --- Recebimento pelo Gio (próximo turno) ---
  setClock("2026-09-28T06:50:00");
  const gio = new Client("Gio");
  redirects(await gio.login(), "login Gio");
  page(await gio.get("/"), "dashboard Gio (1º turno)", ["MANHÃ"]);
  j = (await gio.get("/chat/unread")).json();
  check(j.unread === 4, `Gio tem 4 não lidas: aviso do sistema, mesa, privada e geral (tem ${j.unread})`);
  j = (await gio.get("/chat/unread_sources")).json();
  check(j.ok && j.total === 4 && j.sources.length === 3 && j.sources.find((x) => x.kind === "MESA").count === 2, "fontes de não lidas");
  const msgs = (await gio.get("/chat/messages?kind=PRIVADA&key=B%C3%A1rbara")).json();
  check(msgs.length === 1 && msgs[0].message === "Oi Gio", "privada visível ao destinatário");
  await gio.post("/chat/read", { form: msgs.map((m) => ["message_id", String(m.id)]) });
  check((await gio.get("/chat/unread")).json().unread === 3, "marcar lida reduz contador");
  const notif = (await gio.get("/notificacoes")).json();
  check(notif.ok && notif.items.length >= 3 && notif.unread === notif.items.length, "notificações do Gio");
  check(notif.items.some((n) => n.title === "Nova mensagem de Bárbara"), "notificação da privada");
  check((await gio.post(`/notificacoes/${notif.items[0].id}/ler`)).json().ok, "ler notificação");
  check((await gio.get("/notificacoes")).json().unread === notif.items.length - 1, "notificação lida");
  await gio.post("/notificacoes/ler-todas");
  check((await gio.get("/notificacoes")).json().unread === 0, "ler todas");

  const rec = await gio.get("/passagem/1");
  page(rec, "recebimento (Gio)", ["MESA 1"]);
  page(await gio.get("/passagem/1/disponibilidade"), "disponibilidade", ["Alankenis Feitosa Matos"]);
  page(await gio.get("/passagem/1/troca"), "detalhe da troca", ["Demanda aberta em Rio Verde"]);
  page(await gio.get("/painel-central"), "painel central com passagem", ["MESA 1"]);
  redirects(await gio.post("/passagem/1/assumir"), "Gio assume", "/passagem/1");
  const t1b = await db.get("SELECT * FROM turnos WHERE id=1");
  check(t1b.recebido_por === "Gio" && t1b.turno_status === "RECEBIDA", "passagem recebida pelo Gio");
  redirects(await gio.post("/passagem/1/assumir"), "assumir de novo -> dashboard", "/");
  page(await gio.get("/fechamento?turno_id=1"), "fechamento", ["Alankenis Feitosa Matos", "João Teste"]);
  page(await gio.get("/historico"), "histórico (tudo)", ["Bárbara"]);
  page(await gio.get("/historico?data=2026-09-27&periodo=3%C2%BA%20TURNO&mesa=MESA%201&operador=B%C3%A1rbara"), "histórico filtrado", ["Bárbara"]);
  page(await gio.get("/historico/troca?data=2026-09-27"), "histórico troca", ["Bárbara"]);
  page(await gio.get("/historico/triagem?data=2026-09-27"), "histórico triagem", ["Bárbara"]);

  // --- MESA 5 / MRS com Carlos Eduardo ---
  const carlos = new Client("Carlos Eduardo");
  await carlos.login();
  redirects(await carlos.post("/troca-de-turno", { form: { mesa: "MESA 5" } }), "Carlos MESA 5", "/turno/2/opcoes");
  const q2 = await carlos.get("/questionario?turno_id=2");
  const q2f = setField(browserForm(q2.text, "registrar"), "nao_houve_deslocamento", "1");
  redirects(await carlos.post("/troca-de-turno/registrar/2", { form: q2f }), "Carlos registra sem deslocamento", "/troca-de-turno/revisao");
  check((await db.get("SELECT resposta FROM questionarios WHERE turno_id=2")).resposta === "Não houve deslocamento.", "registro 'não houve deslocamento'");
  redirects(await carlos.get("/triagem/RUMO"), "Rumo bloqueada na MESA 5", "/triagem?turno_id=2");
  const mrs = await carlos.get("/triagem/MRS?turno_id=2");
  page(mrs, "triagem MRS", ["Itaguaí/RJ"]);
  const mrsFields = browserForm(mrs.text, "salvar");
  redirects(await carlos.post("/triagem/salvar", { form: mrsFields }), "salvar MRS", "/triagem/conclusao?turno_id=2");
  const nMrs = (await db.get("SELECT COUNT(*) AS n FROM triagens WHERE turno_id=2 AND malha='MRS'")).n;
  check(nMrs === 22, `MRS gravou 22 motoristas (${nMrs})`);
  const vli = await carlos.get("/triagem/VLI?turno_id=2");
  redirects(vli, "VLI não pertence à MESA 5", "/triagem?turno_id=2");
  redirects(await carlos.post("/triagem/finalizar", { form: { turno_id: "2" } }), "Carlos finaliza", "/registros/confirmacao/2");

  // --- Cancelar troca (Silveira, MESA 4) ---
  const silveira = new Client("Silveira");
  await silveira.login();
  redirects(await silveira.post("/troca-de-turno", { form: { mesa: "MESA 4" } }), "Silveira MESA 4", "/turno/3/opcoes");
  page(await silveira.get("/triagem/VLI?turno_id=3"), "triagem VLI", ["Araguari/MG"]);
  redirects(await silveira.post("/troca-de-turno/3/cancelar"), "cancelar troca", "/");
  check(!(await db.get("SELECT id FROM turnos WHERE id=3")), "troca cancelada apagada");
  redirects(await carlos.post("/troca-de-turno/1/cancelar"), "não cancela troca alheia", "/");

  // --- SLA, ocorrências, avisos ---
  let sla = await gio.post("/sla/calcular", { form: { cliente: "mrs", tipo: "Eventual", os: "123", cidade: "Itaguaí/RJ", disparo: "23:50", chegada: "00:35", sla_minutos: "60" } });
  page(sla, "SLA eventual virando a noite", ["CUMPRIU SLA", "00:50:00", "+15:00"]);
  sla = await gio.post("/sla/calcular", { form: { cliente: "VLI", tipo: "Agendada", os: "9", cidade: "Arcos/MG", agendamento: "08:00", chegada: "08:10:30" } });
  page(sla, "SLA agendada atrasada", ["NÃO CUMPRIU SLA", "-10:30"]);
  sla = await gio.post("/sla/calcular", { form: { cliente: "VLI", tipo: "Eventual", os: "", cidade: "" } });
  page(sla, "SLA incompleto", ["PREENCHIMENTO INCOMPLETO"]);
  check((await db.get("SELECT COUNT(*) AS n FROM os_sla")).n === 3, "SLAs gravados");

  redirects(await gio.post("/ocorrencias", { form: { categoria: "acidente", descricao: "Batida leve", municipio_local: "Itu/SP" } }), "ocorrência", "/ocorrencias?salvo=1");
  page(await gio.get("/ocorrencias?salvo=1"), "ocorrências salvas", ["Itu/SP"]);
  redirects(await gio.post("/ocorrencias", { form: { categoria: "xpto" } }), "ocorrência inválida", "/ocorrencias");

  redirects(await gio.post("/avisos-operacionais/criar", { form: { texto: "Chuva forte na BR-116", duracao: "2" }, headers: { Referer: "https://atz.test/questionario" } }), "criar aviso", "https://atz.test/questionario");
  j = (await gio.get("/avisos-operacionais")).json();
  check(j.avisos.length === 1 && j.avisos[0].expira_em === "2026-09-28T08:50:00", "aviso ativo com expiração");
  setClock("2026-09-28T09:00:00");
  check((await gio.get("/avisos-operacionais")).json().avisos.length === 0, "aviso expira");

  // --- Alisson (focal) / Supervisão ---
  setClock("2026-09-28T10:00:00");
  const alisson = new Client("Alisson");
  await alisson.login();
  page(await alisson.get("/"), "dashboard Alisson", ["MESAS"]);
  page(await alisson.get("/focal"), "focal", ["Bárbara"]);
  page(await alisson.get("/focal?data=2026-09-27"), "focal dia anterior");
  page(await alisson.get("/focal/historico"), "focal histórico");
  page(await alisson.get("/focal/historico/2026-09-27"), "focal histórico detalhe");
  page(await alisson.get("/acompanhamento?data=2026-09-27"), "acompanhamento", ["Bárbara"]);
  page(await alisson.get("/registros"), "registros", ["Bárbara"]);
  const mesas = await alisson.get("/mesas");
  page(mesas, "mesas (focal)");
  j = (await alisson.get("/chat/dinamica")).json();
  check(j.ok && j.assignments["MESA 1"].includes("Bárbara") && j.assignments["MESA 1"].includes("Gio"), "dinâmica-base do dia");
  check((await barbara.post("/chat/dinamica/salvar", { json: { assignments: {} } })).status === 403, "só Alisson salva dinâmica");
  check((await alisson.post("/chat/dinamica/salvar", { json: { assignments: { "MESA 1": ["Gio", "Gio"] } } })).status === 400, "duplicado recusado");
  j = (await alisson.post("/chat/dinamica/salvar", { json: { assignments: { "MESA 1": ["Gio", "Bárbara"], "MESA 2": ["Nohanna"], "MESA 3": [], "MESA 4": ["Silveira"], "MESA 5": ["Carlos Eduardo", "Fábio"] } } })).json();
  check(j.ok && j.periodo === "1º TURNO" && j.fim_em === "2026-09-28T14:50:00", "dinâmica salva");
  page(await alisson.get("/"), "dashboard com dinâmica salva", ["Carlos Eduardo"]);
  page(await alisson.get("/chat"), "chat do Alisson", ["Nohanna"]);
  // Virada de turno arquiva a dinâmica salva
  setClock("2026-09-28T15:05:00");
  page(await alisson.get("/mesas"), "mesas após virada");
  const hist = await db.get("SELECT * FROM mesa_dinamica_historico");
  check(hist && hist.periodo === "1º TURNO", "dinâmica arquivada no histórico");
  page(await alisson.get(`/mesas/historico/${hist ? hist.id : 0}`), "detalhe histórico da dinâmica", ["Fábio"]);
  redirects(await alisson.get("/mesas/historico/999"), "histórico inexistente", "/mesas");

  const sup = new Client("Supervisão");
  await sup.login();
  page(await sup.get("/"), "dashboard Supervisão");
  const supNotif = (await sup.get("/notificacoes")).json();
  check(supNotif.items.some((n) => n.title === "Passagem assumida"), "Supervisão recebe 'Passagem assumida'");
  page(await sup.get("/registros"), "registros (Supervisão)");

  // Intervalo entre turnos (14:50–15:00): sem turno ativo
  setClock("2026-09-28T14:55:00");
  page(await gio.get("/painel-central"), "painel no intervalo", ["INTERVALO"]);
  page(await gio.get("/"), "dashboard no intervalo");
  redirects(await gio.post("/troca-de-turno", { form: { mesa: "MESA 2" } }), "sem turno ativo não abre troca", "/troca-de-turno");

  // Logout
  redirects(await gio.get("/logout"), "logout", "/login");
  redirects(await gio.get("/"), "após logout", "/login");

  // Sessão adulterada é ignorada
  const forged = new Client("x");
  forged.cookie = "atz_session=eyJsb2dnZWRfaW4iOnRydWV9.assinaturafalsa";
  redirects(await forged.get("/"), "cookie adulterado", "/login");

  // ---------------------------------------------------------------------
  if (process.env.DUMP_QUERIES) {
    const fs = await import("node:fs");
    fs.writeFileSync(process.env.DUMP_QUERIES, JSON.stringify([...new Set(db.queries)], null, 1));
  }
  console.log(`\n${checks - failures}/${checks} verificações ok`);
  const slow = [...timings].sort((a, b) => b.ms - a.ms).slice(0, 8);
  console.log("\nRequisições mais pesadas (tempo total local, inclui SQLite):");
  for (const t of slow) console.log(`  ${t.ms.toFixed(1).padStart(6)} ms  ${String(t.size).padStart(7)} bytes  ${t.path}`);
  if (failures) process.exit(1);
}

main().catch((e) => { console.error(e); process.exit(1); });
