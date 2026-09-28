// Rotas: login, notificações, dashboard, dinâmica das mesas e chat.

import { AUTHORIZED_USERS, jsonResponse, redirect, route } from "./core.js";
import { DISTRIBUTABLE_OPERATORS, SHIFT_WINDOWS } from "./data.js";
import {
  MESAS, chatUsers, createNotification, currentMesaDinamicaDashboard, dailyMesaMap, ensureDailyMesaDinamica,
  getCurrentShift, getVisibleNotifications, markNotificationRead, mesaCicloFim, mesaDinamicaHistorico,
  mesaDinamicaHistoricoDetalhe, previousShiftFor, pyQuote, turnoBusinessDate,
} from "./logic.js";
import { addDays, isoDate, isoSeconds, nowLocal } from "./time.js";

// ---------------------------------------------------------------------------
// Notificações
// ---------------------------------------------------------------------------

function notificationUser(ctx) {
  const s = ctx.session;
  return s.usuario || s.user || s.username || s.login_user || s.operator_name || null;
}

route("notificacoes", ["GET"], async (ctx) => {
  const username = notificationUser(ctx);
  if (!username) return jsonResponse({ ok: false, error: "Não autenticado" }, 401);
  const items = await getVisibleNotifications(ctx.db, username);
  return { ok: true, items, unread: items.filter((x) => !x.read).length };
});

route("notificacoes_ler", ["POST"], async (ctx, { notification_id }) => {
  const username = notificationUser(ctx);
  if (!username) return jsonResponse({ ok: false, error: "Não autenticado" }, 401);
  return { ok: await markNotificationRead(ctx.db, notification_id, username) };
});

route("notificacoes_ler_todas", ["POST"], async (ctx) => {
  const username = notificationUser(ctx);
  if (!username) return jsonResponse({ ok: false, error: "Não autenticado" }, 401);
  const items = await getVisibleNotifications(ctx.db, username);
  for (const item of items) {
    if (!item.read) await markNotificationRead(ctx.db, item.id, username);
  }
  return { ok: true };
});

// ---------------------------------------------------------------------------
// Login
// ---------------------------------------------------------------------------

route("login", ["GET", "POST"], async (ctx) => {
  let error = null;
  if (ctx.method === "POST") {
    const usuario = (ctx.form("usuario", "") || "").trim();
    const senha = ctx.form("senha", "");
    const appPassword = ctx.env.APP_PASSWORD || "autonomoz";
    if (AUTHORIZED_USERS.includes(usuario) && senha === appPassword) {
      for (const k of Object.keys(ctx.session)) delete ctx.session[k];
      ctx.session.logged_in = true;
      ctx.session.login_user = usuario;
      ctx.session.operator_name = usuario;
      return redirect(ctx.urlFor("dashboard"));
    }
    error = "Usuário ou senha incorretos.";
  }
  return ctx.render("login.html", { error, operators: AUTHORIZED_USERS });
});

route("logout", ["GET"], async (ctx) => {
  for (const k of Object.keys(ctx.session)) delete ctx.session[k];
  return redirect(ctx.urlFor("login"));
});

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

route("dashboard", ["GET"], async (ctx) => {
  const db = ctx.db;
  const now = nowLocal();
  const operator = ctx.operatorName();
  const currentShift = getCurrentShift(now);
  const last = await db.get("SELECT * FROM turnos ORDER BY id DESC LIMIT 1");
  const totalOs = (await db.get("SELECT COUNT(*) AS n FROM os_sla")).n;
  const totalTriagem = (await db.get("SELECT COUNT(*) AS n FROM triagens")).n;
  const totalDeslocados = (await db.get("SELECT COUNT(*) AS n FROM deslocados")).n;
  let activeTurn = null;
  if (currentShift) {
    activeTurn = await db.get(
      `SELECT * FROM turnos
        WHERE operador=? AND data=? AND periodo=?
          AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM')
        ORDER BY id DESC LIMIT 1`,
      [operator, turnoBusinessDate(now), currentShift.code],
    );
  }
  const shiftCards = [];
  for (const sh of SHIFT_WINDOWS) {
    const row = await db.get("SELECT * FROM turnos WHERE data=? AND periodo=? ORDER BY id DESC LIMIT 1", [turnoBusinessDate(now), sh.code]);
    shiftCards.push({
      code: sh.code, label: sh.label, start: sh.start, end: sh.end, row,
      is_current: Boolean(currentShift && currentShift.code === sh.code),
    });
  }
  let pendingPassages = [];
  if (currentShift) {
    const prevCode = previousShiftFor(currentShift.code);
    const prevDate = currentShift.code === "1º TURNO" ? isoDate(addDays(now, -1)) : isoDate(now);
    pendingPassages = await db.all(
      `SELECT * FROM turnos
        WHERE data=? AND periodo=? AND turno_status='AGUARDANDO_RECEBIMENTO'
        ORDER BY id DESC`,
      [prevDate, prevCode],
    );
  }
  return ctx.render("dashboard.html", {
    last, total_os: totalOs, total_triagem: totalTriagem, total_deslocados: totalDeslocados,
    operator_name: operator, current_shift: currentShift, shift_cards: shiftCards,
    active_turn: activeTurn, pending_passages: pendingPassages, is_admin: ctx.isAdminUser(),
    mesa_dinamica: await currentMesaDinamicaDashboard(db),
  });
});

// ---------------------------------------------------------------------------
// Dinâmica das mesas
// ---------------------------------------------------------------------------

route("mesas", ["GET"], async (ctx) => {
  const user = ctx.operatorName();
  await ensureDailyMesaDinamica(ctx.db);
  return ctx.render("mesas.html", {
    operator_name: user,
    operators: DISTRIBUTABLE_OPERATORS,
    mesa_assignment: await dailyMesaMap(ctx.db),
    is_focal: ctx.isFocalUser(),
    current_dynamic: await currentMesaDinamicaDashboard(ctx.db),
    history: await mesaDinamicaHistorico(ctx.db),
  });
});

route("mesas_historico_detalhe", ["GET"], async (ctx, { hid }) => {
  const [hist, assignments] = await mesaDinamicaHistoricoDetalhe(ctx.db, hid);
  if (!hist) return redirect(ctx.urlFor("mesas"));
  return ctx.render("mesas_historico_detalhe.html", { operator_name: ctx.operatorName(), history_item: hist, assignments });
});

// ---------------------------------------------------------------------------
// Chat
// ---------------------------------------------------------------------------

const UNREAD_WHERE = `r.message_id IS NULL AND m.sender<>?
  AND (m.channel_type='GERAL' OR (m.channel_type='MESA' AND m.channel_key IN (?,?,?,?,?))
       OR (m.channel_type='PRIVADA' AND m.recipient=?))`;

async function unreadCount(db, user) {
  const row = await db.get(
    `SELECT COUNT(*) AS n FROM chat_messages m
       LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
      WHERE ${UNREAD_WHERE}`,
    [user, user, ...MESAS, user],
  );
  return row.n;
}

route("chat", ["GET"], async (ctx) => {
  const user = ctx.operatorName();
  await ensureDailyMesaDinamica(ctx.db);
  const users = await chatUsers(ctx.db, user);
  const unread = await unreadCount(ctx.db, user);
  return ctx.render("chat.html", {
    users, user_mesas: MESAS, user_mesa: MESAS[0], unread, operator_name: user,
    mesa_assignment: await dailyMesaMap(ctx.db), operators: DISTRIBUTABLE_OPERATORS,
  });
});

route("chat_dinamica", ["GET"], async (ctx) => {
  await ensureDailyMesaDinamica(ctx.db);
  const data = isoDate(nowLocal());
  const rows = await ctx.db.all("SELECT username, mesa FROM mesa_dinamica WHERE data=? ORDER BY username", [data]);
  const assignments = Object.fromEntries(MESAS.map((m) => [m, []]));
  for (const r of rows) if (assignments[r.mesa]) assignments[r.mesa].push(r.username);
  return { ok: true, data, assignments };
});

route("chat_dinamica_salvar", ["POST"], async (ctx) => {
  if (ctx.operatorName() !== "Alisson") return jsonResponse({ ok: false, error: "Acesso restrito." }, 403);
  const payload = (await ctx.json()) || {};
  const assignments = (payload && typeof payload === "object" && payload.assignments) || {};
  for (const [mesa, users] of Object.entries(assignments)) {
    if (!MESAS.includes(mesa) || !Array.isArray(users)) {
      return jsonResponse({ ok: false, error: "Configuração de mesa inválida." }, 400);
    }
    if (users.length !== new Set(users).size) {
      return jsonResponse({ ok: false, error: "Há analista duplicado dentro da mesma mesa." }, 400);
    }
    for (const username of users) {
      if (!DISTRIBUTABLE_OPERATORS.includes(username)) {
        return jsonResponse({ ok: false, error: "Analista inválido ou não distribuível." }, 400);
      }
    }
  }
  const nowDt = nowLocal();
  const data = isoDate(nowDt);
  const now = isoSeconds(nowDt);
  const shift = getCurrentShift(nowDt);
  if (!shift) return jsonResponse({ ok: false, error: "Não há turno operacional ativo neste momento." }, 400);
  await ctx.db.tx(async (t) => {
    await t.run("DELETE FROM mesa_dinamica WHERE data=?", [data]);
    for (const [mesa, users] of Object.entries(assignments)) {
      for (const username of users) {
        await t.run(
          "INSERT INTO mesa_dinamica(data,username,mesa,atualizado_por,atualizado_em) VALUES(?,?,?,?,?)",
          [data, username, mesa, "Alisson", now],
        );
      }
    }
    await t.run(
      "UPDATE mesa_dinamica_ciclos SET salvo=1, atualizado_em=?, atualizado_por='Alisson', status='ATIVA' WHERE data=? AND periodo=?",
      [now, data, shift.code],
    );
  });
  return { ok: true, data, periodo: shift.code, fim_em: isoSeconds(mesaCicloFim(nowLocal(), shift)), assignments };
});

route("chat_messages", ["GET"], async (ctx) => {
  const user = ctx.operatorName();
  const kind = (ctx.arg("kind", "MESA") || "").toUpperCase();
  const key = ctx.arg("key", "");
  let where;
  let params;
  if (kind === "MESA") {
    if (!MESAS.includes(key)) return jsonResponse([], 403);
    where = "m.channel_type='MESA' AND m.channel_key=?";
    params = [key];
  } else if (kind === "GERAL") {
    where = "m.channel_type='GERAL'";
    params = [];
  } else if (kind === "PRIVADA") {
    if (!key || key === user) return [];
    where = "m.channel_type='PRIVADA' AND ((m.sender=? AND m.recipient=?) OR (m.sender=? AND m.recipient=?))";
    params = [user, key, key, user];
  } else {
    return [];
  }
  const rows = await ctx.db.all(
    `SELECT m.*, CASE WHEN r.message_id IS NULL THEN 0 ELSE 1 END AS lida
       FROM chat_messages m LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
      WHERE ${where} ORDER BY m.id DESC LIMIT 100`,
    [user, ...params],
  );
  return rows.reverse();
});

route("chat_send", ["POST"], async (ctx) => {
  const user = ctx.operatorName();
  const msg = (ctx.form("message", "") || "").trim();
  const kind = (ctx.form("kind", "MESA") || "").toUpperCase();
  let key = (ctx.form("key", "") || "").trim();
  if (!msg) return jsonResponse({ ok: false, error: "Mensagem vazia." }, 400);
  let recipient = null;
  if (kind === "MESA") {
    if (!MESAS.includes(key)) return jsonResponse({ ok: false, error: "Canal de mesa inválido." }, 403);
  } else if (kind === "GERAL") {
    key = "CCO";
  } else if (kind === "PRIVADA") {
    if (!key || key === user) return jsonResponse({ ok: false, error: "Destinatário inválido." }, 400);
    recipient = key;
    key = "PRIVADA";
  } else {
    return jsonResponse({ ok: false, error: "Canal inválido." }, 400);
  }
  const now = isoSeconds(nowLocal());
  const row = await ctx.db.get(
    "INSERT INTO chat_messages(sender,recipient,channel_type,channel_key,message,created_at) VALUES(?,?,?,?,?,?) RETURNING id",
    [user, recipient, kind, key, msg, now],
  );
  // Toda mensagem também vira notificação apontando para a conversa.
  if (kind === "MESA") {
    await createNotification(ctx.db, "CHAT", `Nova mensagem · ${key}`, `${user}: ${msg}`,
      { targetType: "MESA", targetValue: key, link: `/chat?kind=MESA&key=${pyQuote(key)}` });
  } else if (kind === "PRIVADA") {
    await createNotification(ctx.db, "CHAT", `Nova mensagem de ${user}`, msg,
      { targetType: "USER", targetValue: recipient, link: `/chat?kind=PRIVADA&key=${pyQuote(user)}` });
  } else {
    await createNotification(ctx.db, "CHAT", "Nova mensagem · CCO — GERAL", `${user}: ${msg}`,
      { targetType: "ALL", link: "/chat?kind=GERAL&key=CCO" });
  }
  return { ok: true, id: row.id };
});

route("chat_read", ["POST"], async (ctx) => {
  const user = ctx.operatorName();
  const now = isoSeconds(nowLocal());
  const ids = ctx.formAll("message_id").map((raw) => (/^\s*[-+]?\d+\s*$/.test(raw) ? parseInt(raw, 10) : null)).filter((x) => x !== null);
  if (ids.length) {
    await ctx.db.tx(async (t) => {
      for (const mid of ids) {
        await t.run("INSERT INTO chat_reads(message_id,username,read_at) VALUES(?,?,?) ON CONFLICT DO NOTHING", [mid, user, now]);
      }
    });
  }
  return { ok: true };
});

route("chat_unread_sources", ["GET"], async (ctx) => {
  const user = ctx.operatorName();
  const rows = await ctx.db.all(
    `SELECT m.id, m.sender, m.channel_type, m.channel_key, m.created_at
       FROM chat_messages m
       LEFT JOIN chat_reads r ON r.message_id=m.id AND r.username=?
      WHERE ${UNREAD_WHERE}
      ORDER BY m.id DESC`,
    [user, user, ...MESAS, user],
  );
  const sources = new Map();
  for (const r of rows) {
    let kind; let key; let label; let icon;
    if (r.channel_type === "MESA") { kind = "MESA"; key = r.channel_key; label = r.channel_key; icon = "🏢"; }
    else if (r.channel_type === "GERAL") { kind = "GERAL"; key = "CCO"; label = "CCO — GERAL"; icon = "📢"; }
    else { kind = "PRIVADA"; key = r.sender; label = r.sender; icon = "💬"; }
    const sk = `${kind}:${key}`;
    if (!sources.has(sk)) {
      sources.set(sk, { kind, key, label, icon, count: 0, latest_id: r.id, sender: r.sender, created_at: r.created_at });
    }
    sources.get(sk).count += 1;
  }
  return { ok: true, total: rows.length, sources: Array.from(sources.values()) };
});

route("chat_unread", ["GET"], async (ctx) => {
  return { unread: await unreadCount(ctx.db, ctx.operatorName()) };
});
