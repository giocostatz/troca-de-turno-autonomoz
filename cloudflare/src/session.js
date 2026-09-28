// Sessão em cookie assinado (HMAC-SHA256), no mesmo espírito da sessão do
// Flask: o conteúdo fica no navegador, mas não pode ser alterado sem a chave.

const COOKIE_NAME = "atz_session";
const encoder = new TextEncoder();
const keyCache = new Map();

function b64urlEncode(bytes) {
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function b64urlDecode(str) {
  const b64 = str.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((str.length + 3) % 4);
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function getKey(secret) {
  let key = keyCache.get(secret);
  if (!key) {
    key = await crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
    keyCache.set(secret, key);
  }
  return key;
}

function readCookie(request, name) {
  const header = request.headers.get("Cookie") || "";
  for (const part of header.split(/;\s*/)) {
    const idx = part.indexOf("=");
    if (idx > 0 && part.slice(0, idx) === name) return part.slice(idx + 1);
  }
  return null;
}

export async function loadSession(request, secret) {
  const raw = readCookie(request, COOKIE_NAME);
  if (!raw) return {};
  const [payload, sig] = raw.split(".");
  if (!payload || !sig) return {};
  try {
    const key = await getKey(secret);
    const ok = await crypto.subtle.verify("HMAC", key, b64urlDecode(sig), encoder.encode(payload));
    if (!ok) return {};
    const data = JSON.parse(new TextDecoder().decode(b64urlDecode(payload)));
    return data && typeof data === "object" ? data : {};
  } catch {
    return {};
  }
}

export async function sessionCookie(data, secret, secure) {
  const attrs = ["Path=/", "HttpOnly", "SameSite=Lax"];
  if (secure) attrs.push("Secure");
  if (!data || Object.keys(data).length === 0) {
    return `${COOKIE_NAME}=; ${attrs.join("; ")}; Max-Age=0`;
  }
  const payload = b64urlEncode(encoder.encode(JSON.stringify(data)));
  const key = await getKey(secret);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, encoder.encode(payload)));
  return `${COOKIE_NAME}=${payload}.${b64urlEncode(sig)}; ${attrs.join("; ")}`;
}
