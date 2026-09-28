// Regras de negócio compartilhadas (portadas de app.py, mesmos nomes em snake_case
// nos comentários para facilitar a comparação com o original).

import { DISTRIBUTABLE_OPERATORS, SHIFT_WINDOWS } from "./data.js";
import { addDays, isoDate, isoSeconds, nowLocal, nowServerNaive } from "./time.js";

export const MESAS = ["MESA 1", "MESA 2", "MESA 3", "MESA 4", "MESA 5"];

export const MESA_CLIENTES = {
  "MESA 1": new Set(["RUMO"]),
  "MESA 2": new Set(["RUMO"]),
  "MESA 3": new Set(["MOBILIDADE CONTÍNUA"]),
  "MESA 4": new Set(["VLI", "G4S"]),
  "MESA 5": new Set(["MRS", "LORAM", "RAÍZEN"]),
};

// cliente_permitido_na_mesa
export function clientePermitidoNaMesa(mesa, cliente) {
  const m = String(mesa || "").trim().toUpperCase();
  const c = String(cliente || "").trim().toUpperCase();
  return MESA_CLIENTES[m]?.has(c) ?? false;
}

// Python truthiness para valores vindos do banco (0/1, null, "").
export const truthy = (v) => !(v === null || v === undefined || v === 0 || v === false || v === "");

// urllib.parse.quote (mantém "/")
export function pyQuote(value) {
  return encodeURIComponent(String(value))
    .replace(/[!'()*]/g, (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase())
    .replace(/%2F/g, "/");
}

// "2026-09-27" -> "27/09/2026"
export function dataDisplay(data) {
  const d = String(data || "");
  return `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}`;
}

// ---------------------------------------------------------------------------
// Turnos
// ---------------------------------------------------------------------------

const hm = (h, m) => h * 3600 + m * 60;
const secondsOfDay = (d) => d.getUTCHours() * 3600 + d.getUTCMinutes() * 60 + d.getUTCSeconds();

// get_current_shift: janelas oficiais (há intervalos de 14:50–15:00 e 22:50–23:00).
export function getCurrentShift(now = nowLocal()) {
  const t = secondsOfDay(now);
  if (hm(6, 40) <= t && t <= hm(14, 50)) return SHIFT_WINDOWS[0];
  if (hm(15, 0) <= t && t <= hm(22, 50)) return SHIFT_WINDOWS[1];
  if (t >= hm(23, 0) || t < hm(6, 40)) return SHIFT_WINDOWS[2];
  return null;
}

// turno_business_date: data corrente do calendário
export function turnoBusinessDate(now) {
  return isoDate(now);
}

// previous_shift_for
export function previousShiftFor(code) {
  const order = ["1º TURNO", "2º TURNO", "3º TURNO"];
  const i = order.indexOf(code);
  if (i < 0) return null;
  return order[(i + 2) % 3];
}

// _mesa_ciclo_fim: fim real do turno atual (o 3º turno termina no dia seguinte).
export function mesaCicloFim(now, shift) {
  const [h, m] = shift.end.split(":").map(Number);
  let end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), h, m, 0));
  if (shift.code === "3º TURNO" && secondsOfDay(now) >= hm(23, 0)) end = addDays(end, 1);
  return end;
}

// ---------------------------------------------------------------------------
// Dinâmica das mesas
// ---------------------------------------------------------------------------

// _archive_expired_mesa_ciclos
export async function archiveExpiredMesaCiclos(db, now = nowLocal()) {
  const nowIso = isoSeconds(now);
  const expired = await db.all("SELECT * FROM mesa_dinamica_ciclos WHERE status='ATIVA' AND fim_em<=?", [nowIso]);
  if (!expired.length) return;
  await db.tx(async (t) => {
    for (const ciclo of expired) {
      if (truthy(ciclo.salvo)) {
        const cur = await t.get("SELECT 1 AS ok FROM mesa_dinamica_historico WHERE ciclo_id=?", [ciclo.id]);
        if (!cur) {
          const ins = await t.get(
            "INSERT INTO mesa_dinamica_historico(ciclo_id,data,periodo,salvo_em,salvo_por,arquivado_em) VALUES(?,?,?,?,?,?) RETURNING id",
            [ciclo.id, ciclo.data, ciclo.periodo, ciclo.atualizado_em, ciclo.atualizado_por || "Alisson", nowIso],
          );
          const rows = await t.all("SELECT mesa, username FROM mesa_dinamica WHERE data=?", [ciclo.data]);
          for (const row of rows) {
            await t.run(
              "INSERT INTO mesa_dinamica_historico_itens(historico_id,mesa,username) VALUES(?,?,?) ON CONFLICT DO NOTHING",
              [ins.id, row.mesa, row.username],
            );
          }
        }
      }
      await t.run("UPDATE mesa_dinamica_ciclos SET status='HISTORICO' WHERE id=?", [ciclo.id]);
      await t.run("DELETE FROM mesa_dinamica WHERE data=?", [ciclo.data]);
    }
  });
}

// ensure_daily_mesa_dinamica: garante a dinâmica do turno atual (oficial só após SALVAR).
export async function ensureDailyMesaDinamica(db, data = null) {
  const now = nowLocal();
  await archiveExpiredMesaCiclos(db, now);
  const shift = getCurrentShift(now);
  if (!shift) return;
  data = data || isoDate(now);
  const fim = isoSeconds(mesaCicloFim(now, shift));
  const nowIso = isoSeconds(now);
  const ciclo = await db.get("SELECT * FROM mesa_dinamica_ciclos WHERE data=? AND periodo=?", [data, shift.code]);
  if (ciclo && ciclo.status === "ATIVA") return;
  await db.tx(async (t) => {
    await t.run(
      "INSERT INTO mesa_dinamica_ciclos(data,periodo,inicio_em,fim_em,atualizado_em,atualizado_por,salvo,status) VALUES(?,?,?,?,?,?,0,'ATIVA') ON CONFLICT DO NOTHING",
      [data, shift.code, nowIso, fim, nowIso, "SISTEMA"],
    );
    // Só a primeira abertura do ciclo recebe a distribuição-base.
    const exists = (await t.get("SELECT COUNT(*) AS n FROM mesa_dinamica WHERE data=?", [data])).n;
    if (exists === 0) {
      for (const username of DISTRIBUTABLE_OPERATORS) {
        let rows = await t.all(
          "SELECT mesa FROM user_mesa_access WHERE username=? AND ativo=1 AND mesa IS NOT NULL ORDER BY mesa",
          [username],
        );
        if (!rows.length) {
          rows = await t.all("SELECT mesa FROM user_mesas WHERE username=? AND ativo=1 AND mesa IS NOT NULL", [username]);
        }
        for (const row of rows) {
          await t.run(
            "INSERT INTO mesa_dinamica(data,username,mesa,atualizado_por,atualizado_em) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
            [data, username, row.mesa, "SISTEMA", nowIso],
          );
        }
      }
    }
    await t.run("DELETE FROM mesa_dinamica WHERE data=? AND username=?", [data, "Alisson"]);
  });
}

// daily_mesa_map
export async function dailyMesaMap(db, data = null) {
  data = data || isoDate(nowLocal());
  await ensureDailyMesaDinamica(db, data);
  const rows = await db.all("SELECT username, mesa FROM mesa_dinamica WHERE data=? ORDER BY username, mesa", [data]);
  const result = {};
  for (const r of rows) (result[r.username] ||= []).push(r.mesa);
  return result;
}

function emptyMesas() {
  return Object.fromEntries(MESAS.map((m) => [m, []]));
}

// current_mesa_dinamica_dashboard
export async function currentMesaDinamicaDashboard(db) {
  const now = nowLocal();
  await archiveExpiredMesaCiclos(db, now);
  const shift = getCurrentShift(now);
  if (!shift) return null;
  const data = isoDate(now);
  await ensureDailyMesaDinamica(db, data);
  const ciclo = await db.get(
    "SELECT * FROM mesa_dinamica_ciclos WHERE data=? AND periodo=? AND status='ATIVA' AND salvo=1",
    [data, shift.code],
  );
  if (!ciclo) return null;
  const rows = await db.all("SELECT mesa, username FROM mesa_dinamica WHERE data=? ORDER BY mesa, username", [data]);
  const mesas = emptyMesas();
  for (const r of rows) if (mesas[r.mesa]) mesas[r.mesa].push(r.username);
  return { data, periodo: shift.code, fim_em: ciclo.fim_em, salvo_em: ciclo.atualizado_em, salvo_por: ciclo.atualizado_por, mesas };
}

// mesa_dinamica_historico
export async function mesaDinamicaHistorico(db) {
  return db.all(
    "SELECT h.*, COUNT(i.id) AS total_itens FROM mesa_dinamica_historico h LEFT JOIN mesa_dinamica_historico_itens i ON i.historico_id=h.id GROUP BY h.id ORDER BY h.data DESC, h.arquivado_em DESC",
  );
}

// mesa_dinamica_historico_detalhe
export async function mesaDinamicaHistoricoDetalhe(db, hid) {
  const hist = await db.get("SELECT * FROM mesa_dinamica_historico WHERE id=?", [hid]);
  if (!hist) return [null, {}];
  const rows = await db.all(
    "SELECT mesa, username FROM mesa_dinamica_historico_itens WHERE historico_id=? ORDER BY mesa, username",
    [hid],
  );
  const mesas = emptyMesas();
  for (const r of rows) if (mesas[r.mesa]) mesas[r.mesa].push(r.username);
  return [hist, mesas];
}

// _chat_users
export async function chatUsers(db, username) {
  const data = isoDate(nowLocal());
  const agg = db.dialect === "pg"
    ? "STRING_AGG(DISTINCT d.mesa, ' · ' ORDER BY d.mesa)"
    : "REPLACE(GROUP_CONCAT(DISTINCT d.mesa), ',', ' · ')";
  return db.all(
    `SELECT u.username, COALESCE(${agg}, u.mesa) AS mesa
       FROM user_mesas u
       LEFT JOIN mesa_dinamica d ON d.username=u.username AND d.data=?
      WHERE u.ativo=1 AND u.username<>?
      GROUP BY u.username, u.mesa
      ORDER BY u.username`,
    [data, username],
  );
}

// ---------------------------------------------------------------------------
// Notificações
// ---------------------------------------------------------------------------

function readSet(value) {
  if (!value) return new Set();
  return new Set(String(value).split(",").map((x) => x.trim()).filter(Boolean));
}

// create_notification
export async function createNotification(db, kind, title, message, { targetType = "ALL", targetValue = null, link = null, readFor = null } = {}) {
  const readBy = String(readFor || "").trim();
  const row = await db.get(
    "INSERT INTO notifications (created_at, kind, title, message, target_type, target_value, link, read_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
    [nowServerNaive(), kind, title, message, targetType, targetValue, link, readBy],
  );
  return row?.id ?? null;
}

// get_visible_notifications
export async function getVisibleNotifications(db, username) {
  const user = String(username || "").trim();
  const rows = await db.all(
    "SELECT id, created_at, kind, title, message, target_type, target_value, link, read_by FROM notifications ORDER BY id DESC LIMIT 150",
  );
  const visible = [];
  for (const r of rows) {
    let ok = r.target_type === "ALL";
    if (r.target_type === "USER") ok = String(r.target_value || "").trim().toLowerCase() === user.toLowerCase();
    else if (r.target_type === "MESA") ok = true; // a central é global (ver comentário no original)
    if (ok) {
      visible.push({
        id: r.id, created_at: r.created_at, kind: r.kind, title: r.title, message: r.message,
        target_type: r.target_type, target_value: r.target_value, link: r.link, read: readSet(r.read_by).has(user),
      });
    }
  }
  return visible;
}

// mark_notification_read
export async function markNotificationRead(db, id, username) {
  const row = await db.get("SELECT read_by FROM notifications WHERE id=?", [id]);
  if (!row) return false;
  const users = readSet(row.read_by);
  users.add(String(username || "").trim());
  const sorted = Array.from(users).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  await db.run("UPDATE notifications SET read_by=? WHERE id=?", [sorted.join(","), id]);
  return true;
}

// notify_mesa_passage: aviso no chat da mesa + notificação na central.
export async function notifyMesaPassage(db, turnoId) {
  const now = isoSeconds(nowLocal());
  const t = await db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!t || !t.mesa) return;
  const d = String(t.data || "");
  const msg =
    `🟠 NOVA PASSAGEM DE TURNO\n${t.mesa} · ${t.periodo || "TURNO"} · ` +
    `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}\n` +
    `${t.operador} disponibilizou uma nova passagem.\n` +
    "ABRA A VISIBILIDADE PARA LER E ASSUMIR.";
  await db.run(
    "INSERT INTO chat_messages(sender,channel_type,channel_key,message,turn_id,is_system,created_at) VALUES(?,?,?,?,?,1,?)",
    ["ATZ TURNO", "MESA", t.mesa, msg, turnoId, now],
  );
  await createNotification(db, "PASSAGENS", "Nova passagem de turno",
    `${t.mesa} · ${t.periodo || "TURNO"} · ${t.operador} disponibilizou uma nova passagem.`,
    { targetType: "MESA", targetValue: t.mesa, link: "/turnos" });
}

// Expira avisos vencidos e devolve os ativos (repetido em várias telas do original).
export async function avisosAtivos(db) {
  const agora = isoSeconds(nowLocal());
  await db.run("UPDATE avisos_operacionais SET ativo=0 WHERE ativo=1 AND expira_em <= ?", [agora]);
  return db.all("SELECT * FROM avisos_operacionais WHERE ativo=1 AND expira_em > ? ORDER BY id DESC", [agora]);
}
