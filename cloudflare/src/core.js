// Núcleo do app: roteamento no estilo Flask/Werkzeug, contexto da requisição,
// sessão, login obrigatório e variáveis globais das telas.

import { ENDPOINTS, renderTemplate, urlFor } from "./views.js";
import { loadSession, sessionCookie } from "./session.js";
import { nowLocal } from "./time.js";
import { OPERATOR_NAMES, OPERATORS } from "./data.js";

export const AUTHORIZED_USERS = [...OPERATORS, "Supervisão"];
export const FULL_ACCESS_USERS = new Set(["Alisson"]);
export const CHAT_ALL_ACCESS_USERS = new Set(["Gio", "Alisson", "Supervisão"]);
export const ACOMPANHAMENTO_USERS = new Set(["Supervisão", "Alisson"]);

function envList(value, fallback) {
  return new Set(String(value ?? fallback).split(",").map((x) => x.trim()).filter(Boolean));
}

// ---------------------------------------------------------------------------
// Rotas
// ---------------------------------------------------------------------------

const routes = [];

function compile(pattern) {
  const names = [];
  const re = pattern.replace(/[.+*?^${}()|[\]\\]/g, "\\$&").replace(/<(?:(int|path|string):)?([A-Za-z_]+)>/g, (m, conv, name) => {
    names.push({ name, conv: conv || "string" });
    if (conv === "int") return "(\\d+)";
    if (conv === "path") return "(.+)";
    return "([^/]+)";
  });
  return { re: new RegExp(`^${re}$`), names };
}

// Registra um handler para um endpoint (o caminho vem de ENDPOINTS).
export function route(endpoint, methods, handler) {
  const pattern = ENDPOINTS[endpoint];
  if (!pattern) throw new Error(`rota sem caminho: ${endpoint}`);
  const { re, names } = compile(pattern);
  const staticParts = pattern.split("/").filter((p) => p && !p.includes("<")).length;
  const dynamicParts = names.length;
  routes.push({ endpoint, methods: new Set(methods), handler, re, names, staticParts, dynamicParts, pattern });
  // Como no Werkzeug: caminhos com mais partes fixas ganham das variáveis.
  routes.sort((a, b) => a.dynamicParts - b.dynamicParts || b.staticParts - a.staticParts);
}

function matchRoute(method, path) {
  let pathMatched = false;
  for (const r of routes) {
    const m = r.re.exec(path);
    if (!m) continue;
    const allowed = r.methods.has(method) || (method === "HEAD" && r.methods.has("GET"));
    if (!allowed) { pathMatched = true; continue; }
    const params = {};
    let ok = true;
    r.names.forEach(({ name, conv }, i) => {
      let v;
      try { v = decodeURIComponent(m[i + 1]); } catch { ok = false; return; }
      params[name] = conv === "int" ? Number(v) : v;
    });
    if (!ok) continue;
    return { route: r, params };
  }
  return { route: null, methodNotAllowed: pathMatched };
}

// ---------------------------------------------------------------------------
// Respostas
// ---------------------------------------------------------------------------

export class Redirect {
  constructor(location) { this.location = location; }
}

export function redirect(location) {
  return new Redirect(location);
}

export function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

function htmlResponse(html, status = 200) {
  return new Response(html, { status, headers: { "Content-Type": "text/html; charset=utf-8" } });
}

// ---------------------------------------------------------------------------
// Contexto da requisição
// ---------------------------------------------------------------------------

export class Ctx {
  constructor(request, env, db, session) {
    this.request = request;
    this.env = env;
    this.db = db;
    this.session = session;
    this.url = new URL(request.url);
    this.method = request.method;
    this.args = this.url.searchParams;
    this.endpoint = null;
    this.params = {};
    this._form = null;
    this.adminUsers = envList(env.ADMIN_USERS, "Supervisão");
    this.focalUsers = envList(env.FOCAL_USERS, "Alisson");
  }

  async loadForm() {
    if (this._form) return this._form;
    const type = this.request.headers.get("Content-Type") || "";
    if (this.method !== "GET" && (type.includes("form-urlencoded") || type.includes("multipart/form-data"))) {
      this._form = await this.request.formData();
    } else {
      this._form = new FormData();
    }
    return this._form;
  }

  // request.form.get(nome, padrão)
  form(name, dflt = null) {
    const v = this._form ? this._form.get(name) : null;
    if (v === null || v === undefined) return dflt;
    return typeof v === "string" ? v : dflt;
  }

  formAll(name) {
    return this._form ? this._form.getAll(name).filter((v) => typeof v === "string") : [];
  }

  // request.args.get(nome)
  arg(name, dflt = null) {
    const v = this.args.get(name);
    return v === null ? dflt : v;
  }

  // request.args.get(nome, type=int)
  argInt(name) {
    const v = this.args.get(name);
    return v !== null && /^\s*[-+]?\d+\s*$/.test(v) ? parseInt(v, 10) : null;
  }

  formInt(name) {
    const v = this.form(name);
    return v !== null && /^\s*[-+]?\d+\s*$/.test(v) ? parseInt(v, 10) : null;
  }

  async json() {
    try { return await this.request.json(); } catch { return null; }
  }

  get referrer() {
    return this.request.headers.get("Referer");
  }

  operatorName() {
    return this.session.operator_name || this.session.login_user || "Operador";
  }

  isAdminUser() {
    const name = this.operatorName();
    return this.adminUsers.has(name) || FULL_ACCESS_USERS.has(name);
  }

  isFocalUser() {
    return this.focalUsers.has(this.operatorName());
  }

  urlFor(endpoint, params) {
    return urlFor(endpoint, params);
  }

  // render_template com os context processors do app original.
  render(name, context = {}) {
    const user = this.operatorName();
    const base = {
      is_admin: this.isAdminUser(),
      is_acompanhamento_user: ACOMPANHAMENTO_USERS.has(user),
      is_focal_user: this.focalUsers.has(user),
      current_year: nowLocal().getUTCFullYear(),
      operator_name: user,
      signature_file: OPERATOR_NAMES[user] ?? null,
      request: { endpoint: this.endpoint, args: Object.fromEntries(this.args), path: this.url.pathname, method: this.method },
      session: this.session,
    };
    return htmlResponse(renderTemplate(name, { ...base, ...context }));
  }
}

// ---------------------------------------------------------------------------
// Tratamento de uma requisição
// ---------------------------------------------------------------------------

export async function handle(request, env, db) {
  const secret = env.SECRET_KEY || "troca-de-turno-prototipo-local";
  const session = await loadSession(request, secret);
  const originalSession = JSON.stringify(session);
  const ctx = new Ctx(request, env, db, session);

  const { route: r, params, methodNotAllowed } = matchRoute(ctx.method, ctx.url.pathname);
  if (r) {
    ctx.endpoint = r.endpoint;
    ctx.params = params;
  }

  let result;
  // before_request: tudo exige login, menos a própria tela de login.
  if (ctx.endpoint !== "login" && ctx.endpoint !== "static" && !session.logged_in) {
    result = redirect(urlFor("login"));
  } else if (!r) {
    result = methodNotAllowed
      ? htmlResponse("<h1>Method Not Allowed</h1>", 405)
      : htmlResponse("<h1>Not Found</h1><p>A página solicitada não existe.</p>", 404);
  } else {
    await ctx.loadForm();
    result = await r.handler(ctx, params);
  }

  let response;
  if (result instanceof Redirect) {
    response = new Response(null, { status: 302, headers: { Location: result.location } });
  } else if (result instanceof Response) {
    response = result;
  } else if (typeof result === "string") {
    response = htmlResponse(result);
  } else {
    response = jsonResponse(result);
  }

  if (JSON.stringify(ctx.session) !== originalSession) {
    response = new Response(response.body, response);
    response.headers.append("Set-Cookie", await sessionCookie(ctx.session, secret, ctx.url.protocol === "https:"));
  }
  return response;
}
