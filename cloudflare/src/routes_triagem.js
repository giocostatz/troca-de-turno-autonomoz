// Rotas: triagem de motoristas (MRS, VLI e Rumo com rascunho por cidade).

import { redirect, route } from "./core.js";
import { MRS_DRIVERS, RUMO_CITIES, RUMO_DRIVER_SEED, VLI_DRIVERS } from "./data.js";
import { clientePermitidoNaMesa, dataDisplay, getCurrentShift, notifyMesaPassage, turnoBusinessDate, truthy } from "./logic.js";
import { isoDate, isoSeconds, nowLocal } from "./time.js";

const sumLengths = (obj) => Object.values(obj).reduce((acc, v) => acc + v.length, 0);
const rumoCitiesOf = (mesa) => Object.values(RUMO_CITIES[mesa] || {}).flat();
const TOTAL_RUMO_CITIES = Object.values(RUMO_CITIES).reduce((acc, blocos) => acc + sumLengths(blocos), 0);

route("triagem", ["GET"], async (ctx) => {
  const operator = ctx.operatorName();
  const clients = [
    { key: "MRS", name: "MRS", cities: Object.keys(MRS_DRIVERS).length, drivers: sumLengths(MRS_DRIVERS) },
    { key: "VLI", name: "VLI", cities: Object.keys(VLI_DRIVERS).length, drivers: sumLengths(VLI_DRIVERS) },
    { key: "RUMO", name: "RUMO", cities: TOTAL_RUMO_CITIES, drivers: RUMO_DRIVER_SEED.filter((r) => r[2]).length },
    { key: "LORAM", name: "LORAM", cities: 0, drivers: 0, soon: true },
    { key: "RAÍZEN", name: "RAÍZEN", cities: 0, drivers: 0, soon: true },
  ];
  let activeTurn = null;
  const requestedId = ctx.argInt("turno_id") || ctx.session.turno_id;
  if (requestedId) {
    activeTurn = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [requestedId]);
    if (activeTurn) ctx.session.turno_id = activeTurn.id;
  }
  if (!activeTurn) {
    const now = nowLocal();
    const current = getCurrentShift(now);
    if (current) {
      activeTurn = await ctx.db.get(
        `SELECT * FROM turnos
          WHERE operador=? AND data=? AND periodo=?
            AND COALESCE(turno_status,'EM_ANDAMENTO') <> 'RECEBIDA'
          ORDER BY id DESC LIMIT 1`,
        [operator, turnoBusinessDate(now), current.code],
      );
      if (activeTurn) ctx.session.turno_id = activeTurn.id;
    }
  }
  if (activeTurn && (activeTurn.operador || "") !== operator) return redirect(ctx.urlFor("triagem"));

  // Só as malhas da mesa escolhida ficam habilitadas (também travado no servidor).
  const mesaAtual = (activeTurn ? activeTurn.mesa : "") || "";
  for (const client of clients) {
    client.allowed = Boolean(activeTurn) && clientePermitidoNaMesa(mesaAtual, client.key);
    if (client.allowed && (client.key === "MRS" || client.key === "VLI")) {
      client.href = ctx.urlFor("triagem_malha", { malha: client.key, turno_id: activeTurn.id });
    } else if (client.allowed && client.key === "RUMO") {
      client.href = ctx.urlFor("triagem_rumo");
    } else {
      client.href = "#";
    }
  }
  return ctx.render("triagem_clientes.html", { clients, active_turn: activeTurn });
});

async function guardRumo(ctx, turnoId, allowedCheck) {
  const turno = turnoId ? await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]) : null;
  if (!turno || (turno.operador || "") !== ctx.operatorName() || !allowedCheck(turno)) {
    return { blocked: redirect(turnoId ? ctx.urlFor("triagem", { turno_id: turnoId }) : ctx.urlFor("troca_de_turno")) };
  }
  return { turno };
}

route("triagem_rumo", ["GET"], async (ctx) => {
  const turnoId = ctx.session.turno_id;
  const { blocked } = await guardRumo(ctx, turnoId, (t) => clientePermitidoNaMesa(t.mesa, "RUMO"));
  if (blocked) return blocked;
  const mesas = [];
  let totalCompleted = 0;
  for (const [mesa, blocos] of Object.entries(RUMO_CITIES)) {
    const cities = rumoCitiesOf(mesa);
    const count = cities.length
      ? (await ctx.db.get(`SELECT COUNT(*) AS n FROM motoristas WHERE cliente='RUMO' AND cidade IN (${cities.map(() => "?").join(",")})`, cities)).n
      : 0;
    const completed = turnoId
      ? (await ctx.db.get("SELECT COUNT(*) AS n FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND concluida=1", [turnoId, mesa])).n
      : 0;
    totalCompleted += completed;
    mesas.push({ mesa, blocos: Object.keys(blocos), cities: cities.length, drivers: count, completed });
  }
  return ctx.render("triagem_rumo_mesas.html", { mesas, total_completed: totalCompleted, total_cities: TOTAL_RUMO_CITIES });
});

route("triagem_rumo_revisao", ["GET"], async (ctx) => {
  const turnoId = ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("triagem_rumo"));
  const completed = await ctx.db.all(
    `SELECT mesa, bloco, cidade
       FROM rumo_draft_cities
      WHERE turno_id=? AND concluida=1
      ORDER BY CASE mesa WHEN 'MESA 1' THEN 1 ELSE 2 END, bloco, cidade`,
    [turnoId],
  );
  return ctx.render("triagem_rumo_revisao.html", { completed, total: TOTAL_RUMO_CITIES, turno_id: turnoId });
});

route("finalizar_triagem_rumo", ["POST"], async (ctx) => {
  const turnoId = ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("triagem_rumo"));
  const now = isoSeconds(nowLocal());
  try {
    const cities = await ctx.db.all("SELECT mesa, cidade FROM rumo_draft_cities WHERE turno_id=? AND concluida=1", [turnoId]);
    if (!cities.length) return redirect(ctx.urlFor("triagem_rumo"));
    await ctx.db.tx(async (t) => {
      const drafts = await t.all(
        `SELECT cidade, motorista, mesa, jornada, status, mostrar
           FROM rumo_draft_triagens WHERE turno_id=?
          ORDER BY mesa, cidade, motorista`,
        [turnoId],
      );
      // Substitui apenas os registros Rumo já finalizados neste turno.
      await t.run("DELETE FROM triagens WHERE turno_id=? AND malha LIKE 'RUMO - MESA %'", [turnoId]);
      for (const r of drafts) {
        await t.run(
          "INSERT INTO triagens (turno_id,cidade,motorista,malha,jornada,status,mostrar,criado_em) VALUES (?,?,?,?,?,?,?,?)",
          [turnoId, r.cidade, r.motorista, `RUMO - ${r.mesa}`, r.jornada, r.status, r.mostrar, now],
        );
      }
      await t.run("UPDATE turnos SET operador=?, data=? WHERE id=?", [ctx.operatorName(), isoDate(nowLocal()), turnoId]);
      // Só limpa o rascunho depois que toda a gravação definitiva terminou.
      await t.run("DELETE FROM rumo_draft_triagens WHERE turno_id=?", [turnoId]);
      await t.run("DELETE FROM rumo_draft_cities WHERE turno_id=?", [turnoId]);
    });
    return redirect(ctx.urlFor("triagem_conclusao", { turno_id: turnoId }));
  } catch (e) {
    // Em caso de falha, o rascunho fica intacto para não perder o trabalho.
    console.error("finalizar_triagem_rumo", e);
    return redirect(ctx.urlFor("triagem_rumo_revisao"));
  }
});

const inRumoMesas = (t) => t.mesa === "MESA 1" || t.mesa === "MESA 2";

route("triagem_rumo_mesa", ["GET"], async (ctx, params) => {
  const mesa = params.mesa.toUpperCase().replace(/_/g, " ");
  if (!RUMO_CITIES[mesa]) return redirect(ctx.urlFor("triagem_rumo"));
  const turnoId = ctx.session.turno_id;
  const { blocked } = await guardRumo(ctx, turnoId, inRumoMesas);
  if (blocked) return blocked;
  const blocos = [];
  let totalCompleted = 0;
  let totalCities = 0;
  for (const [bloco, cidades] of Object.entries(RUMO_CITIES[mesa])) {
    const cityCards = [];
    for (const cidade of cidades) {
      const total = (await ctx.db.get(
        "SELECT COUNT(*) AS n FROM motoristas WHERE cliente='RUMO' AND mesa=? AND bloco=? AND cidade=? AND ativo=1",
        [mesa, bloco, cidade],
      )).n;
      const done = turnoId
        ? Boolean(await ctx.db.get("SELECT 1 AS ok FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND cidade=? AND concluida=1", [turnoId, mesa, cidade]))
        : false;
      cityCards.push({ nome: cidade, drivers: total, completed: done });
      totalCities++;
      if (done) totalCompleted++;
    }
    blocos.push({ nome: bloco, cidades: cityCards });
  }
  return ctx.render("triagem_rumo_mesa.html", { mesa, blocos, total_completed: totalCompleted, total_cities: totalCities });
});

route("triagem_rumo_cidade", ["GET"], async (ctx, params) => {
  const mesa = params.mesa.toUpperCase().replace(/_/g, " ");
  const cidade = params.cidade.trim();
  if (!RUMO_CITIES[mesa] || !rumoCitiesOf(mesa).includes(cidade)) return redirect(ctx.urlFor("triagem_rumo"));
  const bloco = Object.entries(RUMO_CITIES[mesa]).find(([, cities]) => cities.includes(cidade))[0];
  const turnoId = ctx.session.turno_id;
  const { blocked } = await guardRumo(ctx, turnoId, inRumoMesas);
  if (blocked) return blocked;
  const rows = await ctx.db.all(
    "SELECT nome, telefone, carro, placa FROM motoristas WHERE cliente='RUMO' AND mesa=? AND bloco=? AND cidade=? AND ativo=1 ORDER BY nome",
    [mesa, bloco, cidade],
  );
  let draft = {};
  let visited = false;
  if (turnoId) {
    const drows = await ctx.db.all(
      "SELECT motorista, jornada, status, mostrar FROM rumo_draft_triagens WHERE turno_id=? AND mesa=? AND cidade=?",
      [turnoId, mesa, cidade],
    );
    draft = Object.fromEntries(drows.map((r) => [r.motorista, r]));
    visited = Boolean(await ctx.db.get(
      "SELECT 1 AS ok FROM rumo_draft_cities WHERE turno_id=? AND mesa=? AND cidade=? AND concluida=1",
      [turnoId, mesa, cidade],
    ));
  }
  const drivers = rows.map((d) => {
    const saved = draft[d.nome];
    return {
      ...d,
      checked: visited ? saved !== undefined : true,
      jornada_saved: saved ? saved.jornada : "",
      status_saved: saved ? saved.status : "DISPONÍVEL",
      mostrar_saved: saved ? truthy(saved.mostrar) : !visited,
    };
  });
  return ctx.render("triagem_rumo_cidade.html", { mesa, bloco, cidade, drivers, data_default: isoDate(nowLocal()), visited });
});

route("salvar_triagem", ["POST"], async (ctx) => {
  const operator = ctx.operatorName();
  const data = ctx.form("data") || isoDate(nowLocal());
  const now = isoSeconds(nowLocal());
  const malha = (ctx.form("malha", "MRS") || "").toUpperCase();
  const turnoGuardId = ctx.session.turno_id;
  const turnoGuard = turnoGuardId ? await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoGuardId]) : null;
  if (!turnoGuard || (turnoGuard.operador || "") !== operator) return redirect(ctx.urlFor("triagem"));
  const clienteGuard = malha.startsWith("RUMO - MESA ") ? "RUMO" : malha;
  if (!clientePermitidoNaMesa(turnoGuard.mesa, clienteGuard)) return redirect(ctx.urlFor("triagem", { turno_id: turnoGuardId }));
  if (!["MRS", "VLI"].includes(malha) && !malha.startsWith("RUMO - MESA ")) return redirect(ctx.urlFor("triagem"));

  // Garante o turno da sessão (cria um novo se tiver sumido) e atualiza data/operador.
  async function ensureTurno(t) {
    let turnoId = ctx.session.turno_id;
    const exists = turnoId ? await t.get("SELECT id FROM turnos WHERE id=?", [turnoId]) : null;
    if (!exists) {
      const ins = await t.get("INSERT INTO turnos(data, criado_em, operador, troca_enviada) VALUES (?,?,?,0) RETURNING id", [data, now, operator]);
      turnoId = ins.id;
      ctx.session.turno_id = turnoId;
    } else {
      await t.run("UPDATE turnos SET data=?, operador=? WHERE id=?", [data, operator, turnoId]);
    }
    return turnoId;
  }

  // RUMO: cada cidade vira RASCUNHO; o fechamento é na revisão consolidada.
  if (malha.startsWith("RUMO - MESA ")) {
    const mesa = malha.replace("RUMO - ", "");
    const cidadeAtual = (ctx.form("cidade", "") || "").trim();
    const blocoEntry = Object.entries(RUMO_CITIES[mesa] || {}).find(([, cities]) => cities.includes(cidadeAtual));
    if (!blocoEntry) return redirect(ctx.urlFor("triagem_rumo"));
    const bloco = blocoEntry[0];
    await ctx.db.tx(async (t) => {
      const turnoId = await ensureTurno(t);
      await t.run("DELETE FROM rumo_draft_triagens WHERE turno_id=? AND mesa=? AND cidade=?", [turnoId, mesa, cidadeAtual]);
      for (const key of ctx.formAll("driver_key")) {
        const parts = splitN(key, "|||", 3);
        if (parts.length !== 3) continue;
        const [city, driver, idx] = parts;
        if (city !== cidadeAtual) continue;
        const formKey = `RUMO__${mesa}__${city}__${idx}`;
        const jornada = (ctx.form(`jornada_${formKey}`, "") || "").trim() || "SEM JORNADA";
        const status = ctx.form(`status_${formKey}`, "INDISPONÍVEL");
        const mostrar = ctx.form(`mostrar_${formKey}`) ? 1 : 0;
        await t.run(
          `INSERT INTO rumo_draft_triagens (turno_id,mesa,bloco,cidade,motorista,jornada,status,mostrar,atualizado_em)
           VALUES (?,?,?,?,?,?,?,?,?)`,
          [turnoId, mesa, bloco, cidadeAtual, driver, jornada, status, mostrar, now],
        );
      }
      await t.run(
        `INSERT INTO rumo_draft_cities (turno_id,mesa,bloco,cidade,concluida,atualizado_em)
         VALUES (?,?,?,?,1,?)
         ON CONFLICT(turno_id,mesa,cidade) DO UPDATE SET
           bloco=excluded.bloco, concluida=1, atualizado_em=excluded.atualizado_em`,
        [turnoId, mesa, bloco, cidadeAtual, now],
      );
    });
    return redirect(ctx.urlFor("triagem_rumo_mesa", { mesa: mesa.replace(/ /g, "_") }));
  }

  // MRS/VLI: uma gravação por malha.
  const base = malha === "MRS" ? MRS_DRIVERS : VLI_DRIVERS;
  const turnoId = await ctx.db.tx(async (t) => {
    const id = await ensureTurno(t);
    await t.run("DELETE FROM triagens WHERE turno_id=? AND malha=?", [id, malha]);
    for (const [city, drivers] of Object.entries(base)) {
      for (let idx = 0; idx < drivers.length; idx++) {
        const formKey = `${malha}__${city}__${idx}`;
        const jornada = ctx.form(`jornada_${formKey}`, "SEM JORNADA");
        const defaultStatus = malha === "MRS" && city === "Corupá/SC" ? "NÃO RESPONDEU" : "INDISPONÍVEL";
        const status = ctx.form(`status_${formKey}`, defaultStatus);
        const mostrar = ctx.form(`mostrar_${formKey}`) ? 1 : 0;
        await t.run(
          "INSERT INTO triagens (turno_id,cidade,motorista,malha,jornada,status,mostrar,criado_em) VALUES (?,?,?,?,?,?,?,?)",
          [id, city, drivers[idx], malha, jornada, status, mostrar, now],
        );
      }
    }
    return id;
  });
  return redirect(ctx.urlFor("triagem_conclusao", { turno_id: turnoId }));
});

// str.split(sep, maxsplit) do Python
function splitN(s, sep, n) {
  const parts = s.split(sep);
  if (parts.length <= n) return parts;
  return [...parts.slice(0, n - 1), parts.slice(n - 1).join(sep)];
}

route("triagem_conclusao", ["GET"], async (ctx) => {
  const turnoId = ctx.argInt("turno_id") || ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("triagem"));
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("triagem"));
  const malhas = await ctx.db.all(
    `SELECT malha, COUNT(*) AS total, COUNT(CASE WHEN mostrar=1 THEN 1 END) AS visiveis
       FROM triagens WHERE turno_id=? GROUP BY malha ORDER BY malha`,
    [turnoId],
  );
  const total = (await ctx.db.get("SELECT COUNT(*) AS n FROM triagens WHERE turno_id=?", [turnoId])).n;
  return ctx.render("triagem_conclusao.html", { turno, malhas, total, data_display: dataDisplay(turno.data) });
});

route("finalizar_triagem", ["POST"], async (ctx) => {
  const turnoId = ctx.formInt("turno_id") || ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("triagem"));
  const now = isoSeconds(nowLocal());
  const turno = await ctx.db.get("SELECT id FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("triagem"));
  await ctx.db.run(
    `UPDATE turnos
        SET triagem_finalizada_em=?, turno_finalizado_em=?, entregue_em=?, turno_status='AGUARDANDO_RECEBIMENTO'
      WHERE id=?`,
    [now, now, now, turnoId],
  );
  await notifyMesaPassage(ctx.db, turnoId);
  return redirect(ctx.urlFor("registros_confirmacao", { turno_id: turnoId }));
});

route("triagem_malha", ["GET"], async (ctx, params) => {
  const malha = params.malha.toUpperCase();
  const turnoId = ctx.argInt("turno_id") || ctx.session.turno_id;
  const turno = turnoId ? await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]) : null;
  if (!turno) return redirect(ctx.urlFor("triagem"));
  if ((turno.operador || "") !== ctx.operatorName()) return redirect(ctx.urlFor("dashboard"));
  if (!clientePermitidoNaMesa(turno.mesa, malha)) return redirect(ctx.urlFor("triagem", { turno_id: turnoId }));
  let drivers;
  let jaraguaRows = [];
  if (malha === "MRS") {
    drivers = Object.fromEntries(Object.entries(MRS_DRIVERS).map(([c, nomes]) => [c, [...nomes]]));
    jaraguaRows = await ctx.db.all(
      "SELECT nome FROM motoristas WHERE cliente='MRS' AND ativo=1 AND (cidade='Jaraguá do Sul/SC' OR cidade='Jaragua do Sul/SC') ORDER BY nome",
    );
    if (jaraguaRows.length) (drivers["Corupá/SC"] ||= []).push(...jaraguaRows.map((r) => r.nome));
  } else if (malha === "VLI") {
    drivers = VLI_DRIVERS;
  } else {
    return redirect(ctx.urlFor("triagem", { turno_id: turnoId }));
  }
  ctx.session.turno_id = turno.id;
  return ctx.render("triagem_malha.html", {
    malha, drivers,
    jaragua_drivers: malha === "MRS" ? new Set(jaraguaRows.map((r) => r.nome)) : new Set(),
    data_default: turno.data,
    active_turn: turno,
  });
});
