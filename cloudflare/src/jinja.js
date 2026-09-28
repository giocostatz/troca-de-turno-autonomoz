// Mini motor de templates compatível com o subconjunto do Jinja2 usado pelas
// telas do ATZ Turno. Interpreta a árvore diretamente (sem eval / new Function),
// porque o Cloudflare Workers não permite gerar código em tempo de execução.
//
// Suporta: {{ }}, {% if/elif/else %}, {% for a, b in x %}...{% else %},
// {% set %} (inclusive ns.attr), {% extends %}, {% block %}, filtros, testes
// ("is defined", "is none"...), slices [a:b], "a if c else b", "in", "~",
// namespace(), range() e semântica de verdade do Python (lista vazia é falsa).

export class Markup {
  constructor(value) { this.value = String(value); }
  toString() { return this.value; }
}

export class TemplateError extends Error {}

const HTML_ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&#34;", "'": "&#39;" };
export function escapeHtml(value) {
  if (value instanceof Markup) return value.value;
  return String(value).replace(/[&<>"']/g, (c) => HTML_ESCAPES[c]);
}

const hasOwn = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

function isPlainObject(v) {
  if (v === null || typeof v !== "object") return false;
  if (Array.isArray(v) || v instanceof Markup) return false;
  const proto = Object.getPrototypeOf(v);
  return proto === Object.prototype || proto === null;
}

export function truthy(v) {
  if (v === null || v === undefined || v === false) return false;
  if (typeof v === "number") return v !== 0 && !Number.isNaN(v);
  if (typeof v === "string") return v.length > 0;
  if (v instanceof Markup) return v.value.length > 0;
  if (Array.isArray(v)) return v.length > 0;
  if (v instanceof Map || v instanceof Set) return v.size > 0;
  if (isPlainObject(v)) return Object.keys(v).length > 0;
  return true;
}

// Conversão para texto no estilo do Jinja (None/undefined viram vazio).
export function toStr(v) {
  if (v === null || v === undefined) return "";
  if (v === true) return "True";
  if (v === false) return "False";
  if (v instanceof Markup) return v.value;
  if (typeof v === "number") return pyNumber(v);
  return String(v);
}

function pyNumber(n) {
  if (Number.isInteger(n)) return String(n);
  return String(n);
}

// ---------------------------------------------------------------------------
// Lexer do template (texto x {{ }} x {% %} x {# #})
// ---------------------------------------------------------------------------

function lexTemplate(src, name) {
  const parts = [];
  let i = 0;
  let line = 1;
  const re = /\{\{|\{%|\{#/g;
  while (i < src.length) {
    re.lastIndex = i;
    const m = re.exec(src);
    if (!m) {
      parts.push({ type: "text", value: src.slice(i), line });
      break;
    }
    if (m.index > i) {
      const text = src.slice(i, m.index);
      parts.push({ type: "text", value: text, line });
      line += (text.match(/\n/g) || []).length;
    }
    const open = m[0];
    const close = open === "{{" ? "}}" : open === "{%" ? "%}" : "#}";
    const end = findClose(src, m.index + 2, close);
    if (end < 0) throw new TemplateError(`${name}:${line}: '${open}' sem fechamento`);
    let inner = src.slice(m.index + 2, end);
    let lstrip = false;
    let rstrip = false;
    if (open !== "{#") {
      if (inner.startsWith("-")) { lstrip = true; inner = inner.slice(1); }
      if (inner.endsWith("-")) { rstrip = true; inner = inner.slice(0, -1); }
    }
    if (open === "{{") parts.push({ type: "output", value: inner.trim(), line, lstrip, rstrip });
    else if (open === "{%") parts.push({ type: "tag", value: inner.trim(), line, lstrip, rstrip });
    line += (src.slice(m.index, end + 2).match(/\n/g) || []).length;
    i = end + 2;
  }
  // Controle de espaços com "-" ({%- -%}).
  for (let k = 0; k < parts.length; k++) {
    const p = parts[k];
    if (p.type === "text") continue;
    if (p.lstrip && k > 0 && parts[k - 1].type === "text") parts[k - 1].value = parts[k - 1].value.replace(/\s+$/, "");
    if (p.rstrip && k + 1 < parts.length && parts[k + 1].type === "text") parts[k + 1].value = parts[k + 1].value.replace(/^\s+/, "");
  }
  return parts;
}

// Procura o fechamento ignorando o que estiver dentro de strings.
function findClose(src, from, close) {
  let quote = null;
  for (let i = from; i < src.length; i++) {
    const c = src[i];
    if (quote) {
      if (c === "\\") { i++; continue; }
      if (c === quote) quote = null;
      continue;
    }
    if (c === "'" || c === '"') { quote = c; continue; }
    if (src.startsWith(close, i)) return i;
  }
  return -1;
}

// ---------------------------------------------------------------------------
// Lexer / parser de expressões
// ---------------------------------------------------------------------------

const KEYWORDS = new Set(["and", "or", "not", "in", "is", "if", "else"]);
const OPERATORS = ["==", "!=", "<=", ">=", "//", "**", "<", ">", "+", "-", "*", "/", "%", "~", "(", ")", "[", "]", "{", "}", ".", ",", ":", "|", "="];

function lexExpr(src, where) {
  const toks = [];
  let i = 0;
  while (i < src.length) {
    const c = src[i];
    if (/\s/.test(c)) { i++; continue; }
    if (c === "'" || c === '"') {
      let j = i + 1;
      let out = "";
      while (j < src.length && src[j] !== c) {
        if (src[j] === "\\" && j + 1 < src.length) {
          const n = src[j + 1];
          out += n === "n" ? "\n" : n === "t" ? "\t" : n;
          j += 2;
        } else {
          out += src[j++];
        }
      }
      if (j >= src.length) throw new TemplateError(`${where}: string sem fechamento em "${src}"`);
      toks.push({ t: "str", v: out });
      i = j + 1;
      continue;
    }
    if (/[0-9]/.test(c)) {
      const m = /^[0-9]+(\.[0-9]+)?/.exec(src.slice(i));
      toks.push({ t: "num", v: Number(m[0]) });
      i += m[0].length;
      continue;
    }
    if (/[A-Za-z_]/.test(c)) {
      const m = /^[A-Za-z_][A-Za-z0-9_]*/.exec(src.slice(i));
      toks.push(KEYWORDS.has(m[0]) ? { t: "kw", v: m[0] } : { t: "name", v: m[0] });
      i += m[0].length;
      continue;
    }
    const op = OPERATORS.find((o) => src.startsWith(o, i));
    if (!op) throw new TemplateError(`${where}: caractere inesperado '${c}' em "${src}"`);
    toks.push({ t: "op", v: op });
    i += op.length;
  }
  toks.push({ t: "eof" });
  return toks;
}

class ExprParser {
  constructor(src, where) {
    this.src = src;
    this.where = where;
    this.toks = lexExpr(src, where);
    this.pos = 0;
  }
  peek(o = 0) { return this.toks[this.pos + o]; }
  next() { return this.toks[this.pos++]; }
  isOp(v, o = 0) { const t = this.peek(o); return t.t === "op" && t.v === v; }
  isKw(v, o = 0) { const t = this.peek(o); return t.t === "kw" && t.v === v; }
  expectOp(v) {
    const t = this.next();
    if (t.t !== "op" || t.v !== v) this.fail(`esperado '${v}'`);
    return t;
  }
  fail(msg) { throw new TemplateError(`${this.where}: ${msg} em "${this.src}"`); }
  atEnd() { return this.peek().t === "eof"; }

  parseExpression() { return this.parseCondExpr(); }

  parseCondExpr() {
    let expr = this.parseOr();
    while (this.isKw("if")) {
      this.next();
      const cond = this.parseOr();
      let otherwise = null;
      if (this.isKw("else")) { this.next(); otherwise = this.parseCondExpr(); }
      expr = { k: "cond", cond, then: expr, otherwise };
    }
    return expr;
  }
  parseOr() {
    let left = this.parseAnd();
    while (this.isKw("or")) { this.next(); left = { k: "or", left, right: this.parseAnd() }; }
    return left;
  }
  parseAnd() {
    let left = this.parseNot();
    while (this.isKw("and")) { this.next(); left = { k: "and", left, right: this.parseNot() }; }
    return left;
  }
  parseNot() {
    if (this.isKw("not")) { this.next(); return { k: "not", expr: this.parseNot() }; }
    return this.parseCompare();
  }
  parseCompare() {
    let left = this.parseMath1();
    const ops = [];
    for (;;) {
      const t = this.peek();
      if (t.t === "op" && ["==", "!=", "<", ">", "<=", ">="].includes(t.v)) {
        this.next();
        ops.push([t.v, this.parseMath1()]);
      } else if (this.isKw("in")) {
        this.next();
        ops.push(["in", this.parseMath1()]);
      } else if (this.isKw("not") && this.isKw("in", 1)) {
        this.next(); this.next();
        ops.push(["notin", this.parseMath1()]);
      } else break;
    }
    return ops.length ? { k: "compare", left, ops } : left;
  }
  parseMath1() {
    let left = this.parseConcat();
    while (this.isOp("+") || this.isOp("-")) {
      const op = this.next().v;
      left = { k: "bin", op, left, right: this.parseConcat() };
    }
    return left;
  }
  parseConcat() {
    const args = [this.parseMath2()];
    while (this.isOp("~")) { this.next(); args.push(this.parseMath2()); }
    return args.length === 1 ? args[0] : { k: "concat", args };
  }
  parseMath2() {
    let left = this.parsePow();
    while (this.isOp("*") || this.isOp("/") || this.isOp("//") || this.isOp("%")) {
      const op = this.next().v;
      left = { k: "bin", op, left, right: this.parsePow() };
    }
    return left;
  }
  parsePow() {
    let left = this.parseUnary();
    while (this.isOp("**")) { this.next(); left = { k: "bin", op: "**", left, right: this.parseUnary() }; }
    return left;
  }
  parseUnary(withFilter = true) {
    let node;
    if (this.isOp("-")) { this.next(); node = { k: "neg", expr: this.parseUnary(false) }; }
    else if (this.isOp("+")) { this.next(); node = this.parseUnary(false); }
    else node = this.parsePrimary();
    node = this.parsePostfix(node);
    if (withFilter) node = this.parseFilterExpr(node);
    return node;
  }
  parsePrimary() {
    const t = this.next();
    if (t.t === "name") {
      if (["True", "true"].includes(t.v)) return { k: "const", v: true };
      if (["False", "false"].includes(t.v)) return { k: "const", v: false };
      if (["None", "none"].includes(t.v)) return { k: "const", v: null };
      return { k: "name", name: t.v };
    }
    if (t.t === "str") {
      let v = t.v;
      while (this.peek().t === "str") v += this.next().v;
      return { k: "const", v };
    }
    if (t.t === "num") return { k: "const", v: t.v };
    if (t.t === "op" && t.v === "(") {
      if (this.isOp(")")) { this.next(); return { k: "list", items: [] }; }
      const first = this.parseExpression();
      if (this.isOp(",")) {
        const items = [first];
        while (this.isOp(",")) { this.next(); if (this.isOp(")")) break; items.push(this.parseExpression()); }
        this.expectOp(")");
        return { k: "list", items };
      }
      this.expectOp(")");
      return first;
    }
    if (t.t === "op" && t.v === "[") {
      const items = [];
      while (!this.isOp("]")) {
        items.push(this.parseExpression());
        if (!this.isOp(",")) break;
        this.next();
      }
      this.expectOp("]");
      return { k: "list", items };
    }
    if (t.t === "op" && t.v === "{") {
      const pairs = [];
      while (!this.isOp("}")) {
        const key = this.parseExpression();
        this.expectOp(":");
        pairs.push([key, this.parseExpression()]);
        if (!this.isOp(",")) break;
        this.next();
      }
      this.expectOp("}");
      return { k: "dict", pairs };
    }
    this.fail(`token inesperado '${t.v ?? t.t}'`);
  }
  parsePostfix(node) {
    for (;;) {
      if (this.isOp(".")) {
        this.next();
        const t = this.next();
        if (t.t !== "name" && t.t !== "kw" && t.t !== "num") this.fail("atributo inválido");
        node = { k: "getattr", obj: node, name: String(t.v) };
      } else if (this.isOp("[")) {
        this.next();
        node = this.parseSubscript(node);
      } else if (this.isOp("(")) {
        this.next();
        node = { k: "call", fn: node, ...this.parseArgs() };
      } else break;
    }
    return node;
  }
  parseSubscript(obj) {
    let start = null;
    let stop = null;
    let isSlice = false;
    if (!this.isOp(":")) start = this.parseExpression();
    if (this.isOp(":")) {
      isSlice = true;
      this.next();
      if (!this.isOp("]")) stop = this.parseExpression();
    }
    this.expectOp("]");
    return isSlice ? { k: "slice", obj, start, stop } : { k: "getitem", obj, key: start };
  }
  parseArgs() {
    const args = [];
    const kwargs = {};
    while (!this.isOp(")")) {
      if (this.peek().t === "name" && this.isOp("=", 1)) {
        const name = this.next().v;
        this.next();
        kwargs[name] = this.parseExpression();
      } else {
        args.push(this.parseExpression());
      }
      if (!this.isOp(",")) break;
      this.next();
    }
    this.expectOp(")");
    return { args, kwargs };
  }
  parseFilterExpr(node) {
    for (;;) {
      if (this.isOp("|")) {
        this.next();
        const name = this.next();
        if (name.t !== "name") this.fail("nome de filtro inválido");
        let args = [];
        let kwargs = {};
        if (this.isOp("(")) { this.next(); ({ args, kwargs } = this.parseArgs()); }
        node = { k: "filter", name: name.v, target: node, args, kwargs };
      } else if (this.isKw("is")) {
        this.next();
        let negated = false;
        if (this.isKw("not")) { this.next(); negated = true; }
        const t = this.next();
        const testName = t.t === "name" ? t.v : t.t === "kw" ? t.v : null;
        if (!testName) this.fail("nome de teste inválido");
        let args = [];
        if (this.isOp("(")) { this.next(); ({ args } = this.parseArgs()); }
        else if (["str", "num"].includes(this.peek().t) || (this.peek().t === "name" && !KEYWORDS.has(this.peek().v))) {
          args = [this.parsePrimary()];
        }
        node = { k: "test", name: testName.toLowerCase(), target: node, args, negated };
      } else break;
    }
    return node;
  }
}

function parseExpr(src, where) {
  const p = new ExprParser(src, where);
  const e = p.parseExpression();
  if (!p.atEnd()) p.fail("sobrou conteúdo na expressão");
  return e;
}

// ---------------------------------------------------------------------------
// Parser de instruções ({% ... %}) -> árvore
// ---------------------------------------------------------------------------

function parseTemplate(src, name) {
  const parts = lexTemplate(src, name);
  let pos = 0;
  const where = (p) => `${name}:${p.line}`;

  function parseBody(endTags) {
    const nodes = [];
    while (pos < parts.length) {
      const p = parts[pos];
      if (p.type === "text") { nodes.push({ k: "text", v: p.value }); pos++; continue; }
      if (p.type === "output") { nodes.push({ k: "output", expr: parseExpr(p.value, where(p)), line: p.line }); pos++; continue; }
      const word = p.value.split(/\s+/)[0];
      if (endTags.includes(word)) return { nodes, end: word, part: p };
      pos++;
      nodes.push(parseTag(p, word));
    }
    if (endTags.length) throw new TemplateError(`${name}: fim do arquivo esperando ${endTags.join("/")}`);
    return { nodes, end: null };
  }

  function parseTag(p, word) {
    const rest = p.value.slice(word.length).trim();
    const w = where(p);
    switch (word) {
      case "if": {
        const branches = [];
        let cond = parseExpr(rest, w);
        let otherwise = null;
        for (;;) {
          const r = parseBody(["elif", "else", "endif"]);
          branches.push({ cond, body: r.nodes });
          pos++;
          if (r.end === "elif") { cond = parseExpr(r.part.value.slice(4).trim(), where(r.part)); continue; }
          if (r.end === "else") {
            const r2 = parseBody(["endif"]);
            pos++;
            otherwise = r2.nodes;
          }
          break;
        }
        return { k: "if", branches, otherwise };
      }
      case "for": {
        const m = /^(.+?)\s+in\s+(.+)$/.exec(rest);
        if (!m) throw new TemplateError(`${w}: for inválido: ${p.value}`);
        const targets = m[1].split(",").map((s) => s.trim()).filter(Boolean);
        let iterSrc = m[2];
        let filterCond = null;
        const ifm = /^(.+?)\s+if\s+(.+)$/.exec(iterSrc);
        if (ifm && !/\belse\b/.test(ifm[2])) { iterSrc = ifm[1]; filterCond = parseExpr(ifm[2], w); }
        const iter = parseExpr(iterSrc, w);
        const r = parseBody(["else", "endfor"]);
        pos++;
        let otherwise = null;
        if (r.end === "else") {
          const r2 = parseBody(["endfor"]);
          pos++;
          otherwise = r2.nodes;
        }
        return { k: "for", targets, iter, filterCond, body: r.nodes, otherwise };
      }
      case "set": {
        const m = /^([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)\s*=\s*([\s\S]+)$/.exec(rest);
        if (!m) {
          const bm = /^([A-Za-z_][A-Za-z0-9_]*)$/.exec(rest);
          if (bm) {
            const r = parseBody(["endset"]);
            pos++;
            return { k: "setblock", name: bm[1], body: r.nodes };
          }
          throw new TemplateError(`${w}: set inválido: ${p.value}`);
        }
        const target = m[1].split(".");
        return { k: "set", target, expr: parseExpr(m[2], w) };
      }
      case "block": {
        const blockName = rest.split(/\s+/)[0];
        const r = parseBody(["endblock"]);
        pos++;
        return { k: "block", name: blockName, body: r.nodes };
      }
      case "extends":
        return { k: "extends", expr: parseExpr(rest, w) };
      default:
        throw new TemplateError(`${w}: tag não suportada: ${word}`);
    }
  }

  const r = parseBody([]);
  return r.nodes;
}

// ---------------------------------------------------------------------------
// Avaliação
// ---------------------------------------------------------------------------

const DICT_METHODS = {
  items: (o) => () => Object.entries(o),
  values: (o) => () => Object.values(o),
  keys: (o) => () => Object.keys(o),
  get: (o) => (k, d = null) => (hasOwn(o, k) ? o[k] : d),
};
const STR_METHODS = {
  upper: (s) => () => s.toUpperCase(),
  lower: (s) => () => s.toLowerCase(),
  strip: (s) => () => s.trim(),
  startswith: (s) => (p) => s.startsWith(p),
  endswith: (s) => (p) => s.endsWith(p),
  split: (s) => (sep) => (sep === undefined || sep === null ? s.trim().split(/\s+/) : s.split(sep)),
  replace: (s) => (a, b) => s.split(a).join(b),
};

function getAttr(obj, name) {
  if (obj === null || obj === undefined) return undefined;
  if (typeof obj === "string") return STR_METHODS[name] ? STR_METHODS[name](obj) : undefined;
  if (typeof obj !== "object" && typeof obj !== "function") return undefined;
  if (obj instanceof Map) return obj.get(name);
  if (hasOwn(obj, name)) return obj[name];
  if (!Array.isArray(obj) && DICT_METHODS[name] && isPlainObject(obj)) return DICT_METHODS[name](obj);
  if (name in obj && typeof obj[name] === "function" && !(name in Object.prototype)) return obj[name].bind(obj);
  if (name in obj && !(name in Object.prototype)) return obj[name];
  return undefined;
}

function getItem(obj, key) {
  if (obj === null || obj === undefined) return undefined;
  if (Array.isArray(obj) || typeof obj === "string") {
    if (typeof key === "number") {
      const i = key < 0 ? obj.length + key : key;
      return typeof obj === "string" ? obj[i] : obj[i];
    }
    return undefined;
  }
  if (typeof obj === "object") return getAttr(obj, String(key));
  return undefined;
}

function sliceOf(obj, start, stop) {
  if (obj === null || obj === undefined) return undefined;
  if (typeof obj === "string" || Array.isArray(obj)) {
    return obj.slice(start ?? 0, stop ?? undefined);
  }
  return undefined;
}

function pyEquals(a, b) {
  if (a === undefined) a = null;
  if (b === undefined) b = null;
  if (a instanceof Markup) a = a.value;
  if (b instanceof Markup) b = b.value;
  return a === b;
}

function contains(container, item) {
  if (container === null || container === undefined) return false;
  if (typeof container === "string" || container instanceof Markup) return String(container).includes(toStr(item));
  if (Array.isArray(container)) return container.some((x) => pyEquals(x, item));
  if (container instanceof Set) return container.has(item);
  if (container instanceof Map) return container.has(item);
  if (typeof container === "object") return hasOwn(container, item);
  return false;
}

function iterate(v) {
  if (v === null || v === undefined) return [];
  if (Array.isArray(v)) return v;
  if (typeof v === "string") return Array.from(v);
  if (v instanceof Map) return Array.from(v.keys());
  if (v instanceof Set) return Array.from(v);
  if (typeof v === "object") return Object.keys(v);
  throw new TemplateError(`valor não iterável: ${v}`);
}

function lookup(scope, name) {
  return name in scope ? scope[name] : undefined;
}

function evaluate(node, scope, env) {
  switch (node.k) {
    case "const": return node.v;
    case "name": return lookup(scope, node.name);
    case "list": return node.items.map((i) => evaluate(i, scope, env));
    case "dict": {
      const o = {};
      for (const [k, v] of node.pairs) o[toStr(evaluate(k, scope, env))] = evaluate(v, scope, env);
      return o;
    }
    case "getattr": return getAttr(evaluate(node.obj, scope, env), node.name);
    case "getitem": return getItem(evaluate(node.obj, scope, env), evaluate(node.key, scope, env));
    case "slice": return sliceOf(
      evaluate(node.obj, scope, env),
      node.start ? evaluate(node.start, scope, env) : null,
      node.stop ? evaluate(node.stop, scope, env) : null,
    );
    case "call": {
      const fn = evaluate(node.fn, scope, env);
      if (typeof fn !== "function") throw new TemplateError(`chamada de algo que não é função`);
      const args = node.args.map((a) => evaluate(a, scope, env));
      const kwNames = Object.keys(node.kwargs);
      if (kwNames.length) {
        const kw = {};
        for (const k of kwNames) kw[k] = evaluate(node.kwargs[k], scope, env);
        args.push(new Kwargs(kw));
      }
      return fn(...args);
    }
    case "cond":
      if (truthy(evaluate(node.cond, scope, env))) return evaluate(node.then, scope, env);
      return node.otherwise ? evaluate(node.otherwise, scope, env) : undefined;
    case "or": {
      const l = evaluate(node.left, scope, env);
      return truthy(l) ? l : evaluate(node.right, scope, env);
    }
    case "and": {
      const l = evaluate(node.left, scope, env);
      return truthy(l) ? evaluate(node.right, scope, env) : l;
    }
    case "not": return !truthy(evaluate(node.expr, scope, env));
    case "neg": return -evaluate(node.expr, scope, env);
    case "concat": return node.args.map((a) => toStr(evaluate(a, scope, env))).join("");
    case "bin": {
      const a = evaluate(node.left, scope, env);
      const b = evaluate(node.right, scope, env);
      switch (node.op) {
        case "+":
          if (Array.isArray(a) && Array.isArray(b)) return a.concat(b);
          if (typeof a === "number" && typeof b === "number") return a + b;
          if (typeof a === "string" && typeof b === "string") return a + b;
          return num(a) + num(b);
        case "-": return num(a) - num(b);
        case "*": return num(a) * num(b);
        case "/": return num(a) / num(b);
        case "//": return Math.floor(num(a) / num(b));
        case "%": return ((num(a) % num(b)) + num(b)) % num(b);
        case "**": return num(a) ** num(b);
      }
      break;
    }
    case "compare": {
      let left = evaluate(node.left, scope, env);
      for (const [op, rnode] of node.ops) {
        const right = evaluate(rnode, scope, env);
        let ok;
        switch (op) {
          case "==": ok = pyEquals(left, right); break;
          case "!=": ok = !pyEquals(left, right); break;
          case "<": ok = cmp(left, right) < 0; break;
          case ">": ok = cmp(left, right) > 0; break;
          case "<=": ok = cmp(left, right) <= 0; break;
          case ">=": ok = cmp(left, right) >= 0; break;
          case "in": ok = contains(right, left); break;
          case "notin": ok = !contains(right, left); break;
        }
        if (!ok) return false;
        left = right;
      }
      return true;
    }
    case "filter": {
      const f = env.filters[node.name];
      if (!f) throw new TemplateError(`filtro desconhecido: ${node.name}`);
      const target = evaluate(node.target, scope, env);
      const args = node.args.map((a) => evaluate(a, scope, env));
      const kw = {};
      for (const k of Object.keys(node.kwargs)) kw[k] = evaluate(node.kwargs[k], scope, env);
      return f(target, args, kw, env);
    }
    case "test": {
      const t = env.tests[node.name];
      if (!t) throw new TemplateError(`teste desconhecido: ${node.name}`);
      const target = evaluate(node.target, scope, env);
      const args = node.args.map((a) => evaluate(a, scope, env));
      const r = !!t(target, ...args);
      return node.negated ? !r : r;
    }
  }
  throw new TemplateError(`nó de expressão desconhecido: ${node.k}`);
}

function num(v) {
  if (typeof v === "number") return v;
  if (v === true) return 1;
  if (v === false || v === null || v === undefined) return 0;
  const n = Number(v);
  if (Number.isNaN(n)) throw new TemplateError(`operação numérica com valor não numérico: ${v}`);
  return n;
}

function cmp(a, b) {
  if (a instanceof Markup) a = a.value;
  if (b instanceof Markup) b = b.value;
  if (a === b) return 0;
  return a < b ? -1 : a > b ? 1 : 0;
}

export class Kwargs {
  constructor(values) { this.values = values; }
}

// Separa argumentos nomeados passados a funções globais (ex.: url_for).
export function splitArgs(args) {
  if (args.length && args[args.length - 1] instanceof Kwargs) {
    return { args: args.slice(0, -1), kwargs: args[args.length - 1].values };
  }
  return { args, kwargs: {} };
}

// ---------------------------------------------------------------------------
// Execução dos nós
// ---------------------------------------------------------------------------

function renderNodes(nodes, scope, env, out, blocks) {
  for (const n of nodes) {
    switch (n.k) {
      case "text": out.push(n.v); break;
      case "output": {
        let v;
        try {
          v = evaluate(n.expr, scope, env);
        } catch (e) {
          if (e instanceof TemplateError && !/linha/.test(e.message)) e.message = `(linha ${n.line}) ${e.message}`;
          throw e;
        }
        out.push(v instanceof Markup ? v.value : escapeHtml(toStr(v)));
        break;
      }
      case "if": {
        let done = false;
        for (const b of n.branches) {
          if (truthy(evaluate(b.cond, scope, env))) {
            renderNodes(b.body, scope, env, out, blocks);
            done = true;
            break;
          }
        }
        if (!done && n.otherwise) renderNodes(n.otherwise, scope, env, out, blocks);
        break;
      }
      case "for": {
        let items = iterate(evaluate(n.iter, scope, env));
        if (n.filterCond) {
          items = items.filter((item) => {
            const s = Object.create(scope);
            assignTargets(s, n.targets, item);
            return truthy(evaluate(n.filterCond, s, env));
          });
        }
        if (!items.length) {
          if (n.otherwise) renderNodes(n.otherwise, scope, env, out, blocks);
          break;
        }
        const length = items.length;
        const loopScope = Object.create(scope);
        items.forEach((item, index) => {
          assignTargets(loopScope, n.targets, item);
          loopScope.loop = {
            index: index + 1, index0: index, first: index === 0, last: index === length - 1,
            length, revindex: length - index, revindex0: length - index - 1,
          };
          renderNodes(n.body, loopScope, env, out, blocks);
        });
        break;
      }
      case "set": {
        const v = evaluate(n.expr, scope, env);
        if (n.target.length === 1) scope[n.target[0]] = v;
        else {
          const obj = lookup(scope, n.target[0]);
          if (!obj || typeof obj !== "object") throw new TemplateError(`set em atributo de algo que não é namespace: ${n.target.join(".")}`);
          obj[n.target[1]] = v;
        }
        break;
      }
      case "setblock": {
        const buf = [];
        renderNodes(n.body, scope, env, buf, blocks);
        scope[n.name] = new Markup(buf.join(""));
        break;
      }
      case "block": {
        const body = (blocks && blocks[n.name]) || n.body;
        renderNodes(body, scope, env, out, blocks);
        break;
      }
      case "extends": break;
    }
  }
}

function assignTargets(scope, targets, item) {
  if (targets.length === 1) { scope[targets[0]] = item; return; }
  const values = Array.isArray(item) ? item : iterate(item);
  targets.forEach((t, i) => { scope[t] = values[i]; });
}

function collectBlocks(nodes, into) {
  for (const n of nodes) {
    if (n.k === "block") {
      if (!into[n.name]) into[n.name] = n.body;
      collectBlocks(n.body, into);
    } else if (n.k === "if") {
      n.branches.forEach((b) => collectBlocks(b.body, into));
      if (n.otherwise) collectBlocks(n.otherwise, into);
    } else if (n.k === "for") {
      collectBlocks(n.body, into);
      if (n.otherwise) collectBlocks(n.otherwise, into);
    }
  }
}

// ---------------------------------------------------------------------------
// Filtros e testes
// ---------------------------------------------------------------------------

function pyFormat(fmt, args) {
  let i = 0;
  return String(fmt).replace(/%(-)?(0)?(\d+)?(?:\.(\d+))?([sdif%])/g, (m, minus, zero, width, prec, type) => {
    if (type === "%") return "%";
    const v = args[i++];
    let s;
    if (type === "d" || type === "i") s = String(Math.trunc(num(v)));
    else if (type === "f") s = num(v).toFixed(prec === undefined ? 6 : Number(prec));
    else s = toStr(v);
    if (width) {
      const w = Number(width);
      if (minus) s = s.padEnd(w, " ");
      else if (zero && type !== "s") {
        const neg = s.startsWith("-");
        s = (neg ? "-" : "") + s.replace("-", "").padStart(w - (neg ? 1 : 0), "0");
      } else s = s.padStart(w, " ");
    }
    return s;
  });
}

function toJsonHtml(v) {
  const s = JSON.stringify(v === undefined ? null : v)
    .replace(/</g, "\\u003c").replace(/>/g, "\\u003e").replace(/&/g, "\\u0026").replace(/'/g, "\\u0027");
  return new Markup(s);
}

export const defaultFilters = {
  length: (v) => (v === null || v === undefined ? 0 : Array.isArray(v) || typeof v === "string" ? v.length : v instanceof Markup ? v.value.length : v instanceof Map || v instanceof Set ? v.size : typeof v === "object" ? Object.keys(v).length : 0),
  count: (v) => defaultFilters.length(v),
  lower: (v) => toStr(v).toLowerCase(),
  upper: (v) => toStr(v).toUpperCase(),
  title: (v) => toStr(v).toLowerCase().replace(/(^|\s)\S/g, (c) => c.toUpperCase()),
  capitalize: (v) => { const s = toStr(v); return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase(); },
  trim: (v) => toStr(v).trim(),
  string: (v) => toStr(v),
  int: (v, [d = 0]) => { const n = parseInt(toStr(v), 10); return Number.isNaN(n) ? d : n; },
  float: (v, [d = 0]) => { const n = parseFloat(toStr(v)); return Number.isNaN(n) ? d : n; },
  replace: (v, [a, b]) => {
    const s = toStr(v);
    const r = s.split(toStr(a)).join(toStr(b));
    return v instanceof Markup ? new Markup(r) : r;
  },
  default: (v, [d = "", boolean = false]) => (v === undefined || (boolean && !truthy(v)) ? d : v),
  d: (v, args) => defaultFilters.default(v, args),
  join: (v, [sep = ""], kw) => iterate(v).map((x) => toStr(kw.attribute ? getAttr(x, kw.attribute) : x)).join(toStr(sep)),
  list: (v) => Array.from(iterate(v)),
  first: (v) => iterate(v)[0],
  last: (v) => { const a = iterate(v); return a[a.length - 1]; },
  sum: (v, args, kw) => iterate(v).reduce((acc, x) => acc + num(kw.attribute ? getAttr(x, kw.attribute) : x), 0),
  select: (v, [testName], kw, env) => iterate(v).filter((x) => (testName ? env.tests[testName](x) : truthy(x))),
  reject: (v, [testName], kw, env) => iterate(v).filter((x) => !(testName ? env.tests[testName](x) : truthy(x))),
  unique: (v, args, kw) => {
    const caseSensitive = kw.case_sensitive === true;
    const seen = new Set();
    const out = [];
    for (const x of iterate(v)) {
      let key = kw.attribute ? getAttr(x, kw.attribute) : x;
      if (!caseSensitive && typeof key === "string") key = key.toLowerCase();
      if (!seen.has(key)) { seen.add(key); out.push(x); }
    }
    return out;
  },
  map: (v, args, kw, env) => {
    const items = iterate(v);
    if (kw.attribute) return items.map((x) => getAttr(x, kw.attribute) ?? kw.default);
    const [name, ...rest] = args;
    const f = env.filters[name];
    if (!f) throw new TemplateError(`filtro desconhecido em map: ${name}`);
    return items.map((x) => f(x, rest, {}, env));
  },
  sort: (v, [reverse = false], kw) => {
    const items = iterate(v).slice();
    const key = (x) => (kw.attribute ? getAttr(x, kw.attribute) : x);
    items.sort((a, b) => cmp(key(a), key(b)));
    return reverse || kw.reverse ? items.reverse() : items;
  },
  format: (v, args) => pyFormat(v, args),
  tojson: (v) => toJsonHtml(v),
  safe: (v) => new Markup(toStr(v)),
  e: (v) => new Markup(escapeHtml(toStr(v))),
  escape: (v) => new Markup(escapeHtml(toStr(v))),
  round: (v, [prec = 0]) => { const f = 10 ** prec; return Math.round(num(v) * f) / f; },
  abs: (v) => Math.abs(num(v)),
  truncate: (v, [len = 255]) => { const s = toStr(v); return s.length > len ? s.slice(0, len - 3) + "..." : s; },
};

export const defaultTests = {
  defined: (v) => v !== undefined,
  undefined: (v) => v === undefined,
  none: (v) => v === null,
  number: (v) => typeof v === "number",
  string: (v) => typeof v === "string",
  sequence: (v) => Array.isArray(v) || typeof v === "string",
  mapping: (v) => isPlainObject(v),
  even: (v) => num(v) % 2 === 0,
  odd: (v) => num(v) % 2 === 1,
  true: (v) => v === true,
  false: (v) => v === false,
  divisibleby: (v, n) => num(v) % num(n) === 0,
  sameas: (v, o) => v === o,
  in: (v, c) => contains(c, v),
};

export function namespace(...args) {
  const { kwargs } = splitArgs(args);
  return { ...kwargs };
}

export function range(...args) {
  let [start, stop, step = 1] = args;
  if (stop === undefined) { stop = start; start = 0; }
  const out = [];
  if (step > 0) for (let i = start; i < stop; i += step) out.push(i);
  else for (let i = start; i > stop; i += step) out.push(i);
  return out;
}

// ---------------------------------------------------------------------------
// Ambiente: carrega fontes (objeto nome -> texto), faz cache da árvore.
// ---------------------------------------------------------------------------

export class Environment {
  constructor({ sources, globals = {}, filters = {}, tests = {} }) {
    this.sources = sources;
    this.cache = new Map();
    this.globals = { namespace, range, ...globals };
    this.filters = { ...defaultFilters, ...filters };
    this.tests = { ...defaultTests, ...tests };
  }

  getTemplate(name) {
    let tpl = this.cache.get(name);
    if (!tpl) {
      const src = this.sources[name];
      if (src === undefined) throw new TemplateError(`template não encontrado: ${name}`);
      tpl = parseTemplate(src, name);
      this.cache.set(name, tpl);
    }
    return tpl;
  }

  render(name, context = {}) {
    const root = Object.create(null);
    Object.assign(root, this.globals, context);
    const scope = Object.create(root);
    const out = [];
    let nodes = this.getTemplate(name);
    const blocks = {};
    // Cadeia de heranças: executa os "set" de nível superior do filho,
    // guarda os blocos (o mais específico vence) e renderiza o pai.
    for (let depth = 0; depth < 10; depth++) {
      const ext = nodes.find((n) => n.k === "extends");
      if (!ext) break;
      for (const n of nodes) {
        if (n.k === "set" || n.k === "setblock") renderNodes([n], scope, this, [], blocks);
      }
      collectBlocks(nodes, blocks);
      nodes = this.getTemplate(toStr(evaluate(ext.expr, scope, this)));
    }
    renderNodes(nodes, scope, this, out, blocks);
    return out.join("");
  }
}
