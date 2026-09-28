// Rotas: revisão/recebimento de passagens, painel central, acompanhamento,
// registros, ocorrências, histórico e fechamento.

import { ACOMPANHAMENTO_USERS, redirect, route } from "./core.js";
import { OPERATORS } from "./data.js";
import { MESAS, avisosAtivos, createNotification, dataDisplay, getCurrentShift } from "./logic.js";
import { addDays, addHours, isoDate, isoSeconds, nowLocal, pyDatetime } from "./time.js";

route("troca_revisao", ["GET"], async (ctx) => {
  const turnoId = ctx.argInt("turno_id") || ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("troca_de_turno"));
  const db = ctx.db;
  const turno = await db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("troca_de_turno"));
  const avisos = await avisosAtivos(db);
  const respostas = await db.all("SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id", [turnoId]);
  const observacoes = await db.all("SELECT texto FROM observacoes WHERE turno_id=? ORDER BY id", [turnoId]);
  const permanencias = await db.all("SELECT local, motorista, ate_horas, observacao FROM permanencias WHERE turno_id=? ORDER BY id", [turnoId]);
  const corridas = await db.all("SELECT os, cliente, regiao, horario FROM corridas_agendadas WHERE turno_id=? ORDER BY id", [turnoId]);
  return ctx.render("troca_revisao.html", {
    turno,
    respostas: respostas.filter((r) => r.resposta !== "NÃO SE APLICA"),
    observacoes, permanencias, corridas_agendadas: corridas, avisos_ativos: avisos,
    data_display: dataDisplay(turno.data),
  });
});

route("registros_confirmacao", ["GET"], async (ctx, { turno_id: turnoId }) => {
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("dashboard"));
  return ctx.render("registros_confirmacao.html", { turno, data_display: dataDisplay(turno.data) });
});

function assumirFlags(turno, operator) {
  const aguardando = turno.turno_status === "AGUARDANDO_RECEBIMENTO" && !turno.recebido_por;
  return {
    pode_assumir: aguardando && turno.operador !== operator,
    bloqueio_auto_assuncao: aguardando && turno.operador === operator,
  };
}

route("passagem_recebimento", ["GET"], async (ctx, { turno_id: turnoId }) => {
  const db = ctx.db;
  const turno = await db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("dashboard"));
  const totalTriagem = (await db.get("SELECT COUNT(*) AS n FROM triagens WHERE turno_id=? AND mostrar=1", [turnoId])).n;
  const totalItensTroca = (await db.get("SELECT COUNT(*) AS n FROM questionarios WHERE turno_id=?", [turnoId])).n;
  const avisos = await avisosAtivos(db);
  return ctx.render("passagem_recebimento.html", {
    turno, total_triagem: totalTriagem, total_itens_troca: totalItensTroca, avisos_ativos: avisos,
    data_display: dataDisplay(turno.data), ...assumirFlags(turno, ctx.operatorName()), assumido: Boolean(turno.recebido_por),
  });
});

route("passagem_disponibilidade", ["GET"], async (ctx, { turno_id: turnoId }) => {
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("dashboard"));
  // A visualização é livre; só "Assumir" continua restrito.
  const triagens = await ctx.db.all(
    "SELECT malha, cidade, motorista, jornada, status, mostrar FROM triagens WHERE turno_id=? ORDER BY malha, cidade, motorista",
    [turnoId],
  );
  const grouped = {};
  for (const item of triagens.filter((r) => r.mostrar)) {
    const malha = item.malha || "OUTRAS";
    const cidade = item.cidade || "CIDADE NÃO INFORMADA";
    ((grouped[malha] ||= {})[cidade] ||= []).push(item);
  }
  const keyOf = (x) => (x.motorista || "").toUpperCase();
  for (const cidades of Object.values(grouped)) {
    for (const lista of Object.values(cidades)) lista.sort((a, b) => (keyOf(a) < keyOf(b) ? -1 : keyOf(a) > keyOf(b) ? 1 : 0));
  }
  return ctx.render("passagem_disponibilidade.html", {
    turno, triagem_grouped: grouped, data_display: dataDisplay(turno.data), ...assumirFlags(turno, ctx.operatorName()),
  });
});

route("passagem_troca_detalhe", ["GET"], async (ctx, { turno_id: turnoId }) => {
  const db = ctx.db;
  const turno = await db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("dashboard"));
  const q = (sql) => db.all(sql, [turnoId]);
  const context = {
    turno,
    respostas: await q("SELECT secao, pergunta, resposta, criado_em FROM questionarios WHERE turno_id=? ORDER BY id"),
    deslocados: await q("SELECT motorista, origem, destino, criado_em FROM deslocados WHERE turno_id=? ORDER BY id"),
    ocorrencias: await q("SELECT categoria, descricao, regiao, os, criado_em FROM ocorrencias WHERE turno_id=? ORDER BY id"),
    os_rows: await q("SELECT os, cliente, tipo, cidade, resultado, criado_em FROM os_sla WHERE turno_id=? ORDER BY id"),
    observacoes: await q("SELECT texto, criado_em FROM observacoes WHERE turno_id=? ORDER BY id"),
    permanencias: await q("SELECT local, motorista, ate_horas, observacao, criado_em FROM permanencias WHERE turno_id=? ORDER BY id"),
    corridas_agendadas: await q("SELECT os, cliente, regiao, horario, criado_em FROM corridas_agendadas WHERE turno_id=? ORDER BY id"),
  };
  context.avisos_ativos = await avisosAtivos(db);
  context.data_display = dataDisplay(turno.data);
  return ctx.render("passagem_troca.html", context);
});

route("assumir_passagem", ["POST"], async (ctx, { turno_id: turnoId }) => {
  const operator = ctx.operatorName();
  const now = isoSeconds(nowLocal());
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("dashboard"));
  if (turno.turno_status !== "AGUARDANDO_RECEBIMENTO" || turno.recebido_por) return redirect(ctx.urlFor("dashboard"));
  // O autor da passagem nunca pode assumi-la (validado no servidor).
  if (turno.operador === operator) return redirect(ctx.urlFor("passagem_recebimento", { turno_id: turnoId }));
  await ctx.db.run("UPDATE turnos SET recebido_por=?, recebido_em=?, turno_status='RECEBIDA' WHERE id=?", [operator, now, turnoId]);
  await createNotification(ctx.db, "PASSAGENS", "Passagem assumida",
    `${turno.mesa} · ${turno.periodo || "TURNO"} assumida por ${operator}.`,
    { targetType: "USER", targetValue: "Supervisão", link: ctx.urlFor("passagem_recebimento", { turno_id: turnoId }) });
  return redirect(ctx.urlFor("passagem_recebimento", { turno_id: turnoId }));
});

route("painel_central", ["GET"], async (ctx) => {
  const agora = nowLocal();
  const agoraIso = isoSeconds(agora);
  const limite24h = isoSeconds(addHours(agora, -24));
  const inicio7d = isoSeconds(addDays(agora, -7));
  const turnos = await ctx.db.all(
    `SELECT t.*,
            (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
            (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id) AS total_triagem,
            (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
            (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias
       FROM turnos t
      WHERE t.entregue_em IS NOT NULL
        AND t.entregue_em >= ?
        AND t.entregue_em <= ?
        AND (t.turno_status IN ('AGUARDANDO_RECEBIMENTO','RECEBIDA') OR t.triagem_finalizada_em IS NOT NULL)
      ORDER BY CASE t.mesa WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3
                           WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
               t.data DESC, t.id DESC`,
    [limite24h, agoraIso],
  );
  const historico7d = (await ctx.db.get(
    "SELECT COUNT(*) AS n FROM turnos WHERE entregue_em IS NOT NULL AND entregue_em >= ? AND entregue_em <= ?",
    [inicio7d, agoraIso],
  )).n;
  const mesas = Object.fromEntries(MESAS.map((m) => [m, []]));
  for (const t of turnos) (mesas[t.mesa || "SEM MESA"] ||= []).push(t);
  const metricas = {
    mesas: 5,
    disponiveis: turnos.length,
    andamento: turnos.filter((t) => t.turno_status === "AGUARDANDO_RECEBIMENTO").length,
    finalizadas: turnos.filter((t) => t.recebido_por).length,
    historico_7d: historico7d,
  };
  return ctx.render("painel_central.html", {
    mesas, metricas, visibilidade_limite: limite24h, agora: pyDatetime(agora),
    current_shift: getCurrentShift(agora), operator_name: ctx.operatorName(),
  });
});

// Rota legada: links antigos apontam para o Painel Central.
route("turnos_operacao", ["GET"], async (ctx) => redirect(ctx.urlFor("painel_central")));

const TOTAIS_SQL = `(SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
  (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id%TRIAGEM_FILTRO%) AS total_triagem,
  (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
  (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias,
  (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os,
  (SELECT COUNT(*) FROM permanencias p WHERE p.turno_id=t.id) AS total_permanencias,
  (SELECT COUNT(*) FROM corridas_agendadas c WHERE c.turno_id=t.id) AS total_agendadas`;

const ORDER_TURNO_MESA = `ORDER BY CASE t.periodo WHEN '1º TURNO' THEN 1 WHEN '2º TURNO' THEN 2 WHEN '3º TURNO' THEN 3 ELSE 9 END,
  CASE t.mesa WHEN 'MESA 1' THEN 1 WHEN 'MESA 2' THEN 2 WHEN 'MESA 3' THEN 3 WHEN 'MESA 4' THEN 4 WHEN 'MESA 5' THEN 5 ELSE 9 END,
  t.id DESC`;

function filtrosTurno(ctx, { dataObrigatoria }) {
  const data = dataObrigatoria ? ctx.arg("data") || isoDate(nowLocal()) : (ctx.arg("data") || "").trim();
  const periodo = (ctx.arg("periodo") || "TODOS").trim();
  const mesa = (ctx.arg("mesa") || "TODAS").trim().toUpperCase();
  const operador = (ctx.arg("operador") || "TODOS").trim();
  const where = [];
  const params = [];
  if (data) { where.push("t.data=?"); params.push(data); }
  if (periodo !== "TODOS") { where.push("t.periodo=?"); params.push(periodo); }
  if (mesa !== "TODAS") { where.push("t.mesa=?"); params.push(mesa); }
  if (operador !== "TODOS") { where.push("t.operador=?"); params.push(operador); }
  return { data, periodo, mesa, operador, where, params };
}

route("acompanhamento", ["GET"], async (ctx) => {
  if (!ACOMPANHAMENTO_USERS.has(ctx.operatorName())) return redirect(ctx.urlFor("dashboard"));
  const f = filtrosTurno(ctx, { dataObrigatoria: true });
  const turnos = await ctx.db.all(
    `SELECT t.*, ${TOTAIS_SQL.replace("%TRIAGEM_FILTRO%", "")} FROM turnos t WHERE ${f.where.join(" AND ")} ${ORDER_TURNO_MESA}`,
    f.params,
  );
  const metricas = {
    total: turnos.length,
    passagens: turnos.filter((t) => t.passagem_finalizada_em).length,
    triagens: turnos.filter((t) => t.triagem_finalizada_em).length,
    recebidas: turnos.filter((t) => t.recebido_por).length,
    aguardando: turnos.filter((t) => t.turno_status === "AGUARDANDO_RECEBIMENTO").length,
  };
  return ctx.render("acompanhamento.html", {
    turnos, data: f.data, periodo: f.periodo, mesa: f.mesa, operador: f.operador, operadores: OPERATORS, metricas,
  });
});

route("registros", ["GET"], async (ctx) => {
  if (!ctx.isAdminUser()) return redirect(ctx.urlFor("dashboard"));
  const turnos = await ctx.db.all(`
    SELECT t.*,
           (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_passagem,
           (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id) AS total_triagem,
           (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados,
           (SELECT COUNT(*) FROM ocorrencias o WHERE o.turno_id=t.id) AS total_ocorrencias
      FROM turnos t
     WHERE t.turno_status IN ('AGUARDANDO_RECEBIMENTO','RECEBIDA') OR t.triagem_finalizada_em IS NOT NULL
     ORDER BY t.data DESC, t.id DESC`);
  return ctx.render("registros.html", { turnos });
});

route("ocorrencias", ["GET", "POST"], async (ctx) => {
  if (ctx.method === "POST") {
    const categoria = (ctx.form("categoria", "") || "").trim().toUpperCase();
    if (!["ACIDENTE", "REGIAO_SEM_ACESSO", "OUTRO_INCIDENTE"].includes(categoria)) return redirect(ctx.urlFor("ocorrencias"));
    const f = (name) => (ctx.form(name, "") || "").trim();
    await ctx.db.run(
      `INSERT INTO ocorrencias(
         turno_id, operador, categoria, classificacao, os,
         data_ocorrencia, horario_ocorrencia, municipio_local,
         descricao, origem_destino, jornada_uso, quantidade_corridas,
         regiao, tipo_incidente, evidencias, criado_em
       ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
      [
        ctx.session.turno_id ?? null, ctx.operatorName(), categoria, f("classificacao"), f("os"),
        f("data_ocorrencia"), f("horario_ocorrencia"), f("municipio_local"), f("descricao"), f("origem_destino"),
        f("jornada_uso"), f("quantidade_corridas"), f("regiao"), f("tipo_incidente"), f("evidencias"), isoSeconds(nowLocal()),
      ],
    );
    return redirect(ctx.urlFor("ocorrencias", { salvo: 1 }));
  }
  const registros = await ctx.db.all("SELECT * FROM ocorrencias ORDER BY id DESC LIMIT 12");
  return ctx.render("ocorrencias.html", { registros, salvo: ctx.arg("salvo") === "1", data_default: isoDate(nowLocal()) });
});

route("deslocados", ["GET"], async (ctx) => ctx.render("deslocados.html"));

// Histórico permanente (versão do wsgi.py em produção): sem data, mostra tudo.
route("historico", ["GET"], async (ctx) => {
  const db = ctx.db;
  const f = filtrosTurno(ctx, { dataObrigatoria: false });
  const turnos = await db.all(
    `SELECT t.*, ${TOTAIS_SQL.replace("%TRIAGEM_FILTRO%", " AND tr.mostrar=1")} FROM turnos t
     ${f.where.length ? "WHERE " + f.where.join(" AND ") : ""} ${ORDER_TURNO_MESA}`,
    f.params,
  );
  const detalhes = {};
  for (const t of turnos) {
    const q = (sql) => db.all(sql, [t.id]);
    detalhes[t.id] = {
      questionarios: await q("SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id=? ORDER BY id"),
      triagens: await q(
        "SELECT malha, cidade, motorista, jornada, status, mostrar FROM triagens WHERE turno_id=? ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END, malha, cidade, motorista",
      ),
      deslocados: await q("SELECT motorista, origem, destino, criado_em FROM deslocados WHERE turno_id=? ORDER BY id"),
      ocorrencias: await q("SELECT categoria, classificacao, os, municipio_local, descricao, criado_em FROM ocorrencias WHERE turno_id=? ORDER BY id"),
      os_sla: await q("SELECT os, cliente, tipo, cidade, disparo, aceite, agendamento, chegada, resultado FROM os_sla WHERE turno_id=? ORDER BY id"),
      observacoes: await q("SELECT texto, criado_em FROM observacoes WHERE turno_id=? ORDER BY id"),
      permanencias: await q("SELECT local, motorista, ate_horas, observacao, criado_em FROM permanencias WHERE turno_id=? ORDER BY id"),
      corridas_agendadas: await q("SELECT os, cliente, regiao, horario, criado_em FROM corridas_agendadas WHERE turno_id=? ORDER BY id"),
    };
  }
  return ctx.render("historico.html", {
    turnos, detalhes, data: f.data, periodo: f.periodo, mesa: f.mesa, operador: f.operador, operadores: OPERATORS,
  });
});

route("historico_troca", ["GET"], async (ctx) => {
  const data = ctx.arg("data") || isoDate(nowLocal());
  const turnos = await ctx.db.all(
    `SELECT t.*,
            (SELECT COUNT(*) FROM questionarios q WHERE q.turno_id=t.id) AS total_itens,
            (SELECT COUNT(*) FROM triagens tr WHERE tr.turno_id=t.id AND tr.mostrar=1) AS total_triagem,
            (SELECT COUNT(*) FROM os_sla s WHERE s.turno_id=t.id) AS total_os,
            (SELECT COUNT(*) FROM permanencias p WHERE p.turno_id=t.id) AS total_permanencias,
            (SELECT COUNT(*) FROM corridas_agendadas c WHERE c.turno_id=t.id) AS total_agendadas,
            (SELECT COUNT(*) FROM deslocados d WHERE d.turno_id=t.id) AS total_deslocados
       FROM turnos t
      WHERE t.data=? AND t.troca_enviada=1
      ORDER BY t.id DESC`,
    [data],
  );
  return ctx.render("historico_troca.html", { data, turnos });
});

route("historico_triagem", ["GET"], async (ctx) => {
  const data = ctx.arg("data") || isoDate(nowLocal());
  const grupos = await ctx.db.all(
    `SELECT t.id, t.data, t.criado_em, t.operador,
            COUNT(tr.id) AS total_registros,
            COUNT(DISTINCT tr.malha) AS total_malhas,
            COUNT(DISTINCT tr.cidade) AS total_cidades
       FROM turnos t
       JOIN triagens tr ON tr.turno_id=t.id
      WHERE t.data=?
      GROUP BY t.id
      ORDER BY t.id DESC`,
    [data],
  );
  const detalhes = {};
  for (const g of grupos) {
    detalhes[g.id] = await ctx.db.all(
      `SELECT malha, cidade, motorista, jornada, status, mostrar
         FROM triagens
        WHERE turno_id=?
        ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END,
                 malha, cidade, motorista`,
      [g.id],
    );
  }
  return ctx.render("historico_triagem.html", { data, grupos, detalhes });
});

// Compatibilidade com o histórico antigo por data.
route("historico_data", ["GET"], async (ctx, { data }) => redirect(ctx.urlFor("historico_troca", { data })));

route("fechamento", ["GET"], async (ctx) => {
  const db = ctx.db;
  const requestedId = ctx.argInt("turno_id");
  const turno = requestedId
    ? await db.get("SELECT * FROM turnos WHERE id = ?", [requestedId])
    : await db.get("SELECT * FROM turnos ORDER BY id DESC LIMIT 1");
  if (!turno) return redirect(ctx.urlFor("triagem"));
  const rows = await db.all(
    "SELECT malha, cidade, motorista, status, jornada FROM triagens WHERE turno_id = ? AND mostrar = 1 ORDER BY CASE WHEN malha='MRS' THEN 1 WHEN malha='VLI' THEN 2 WHEN malha LIKE 'RUMO - %' THEN 3 ELSE 4 END, malha, cidade, motorista",
    [turno.id],
  );
  const deslocados = (await db.all("SELECT motorista, origem, destino FROM deslocados WHERE turno_id = ? ORDER BY id", [turno.id]))
    .map((d) => `${d.motorista ?? "None"} — ${d.origem ?? "None"} → ${d.destino ?? "None"}`);
  const obs = await db.get("SELECT texto FROM observacoes WHERE turno_id = ? ORDER BY id DESC LIMIT 1", [turno.id]);
  const qrows = await db.all("SELECT secao, pergunta, resposta FROM questionarios WHERE turno_id = ? ORDER BY id", [turno.id]);
  return ctx.render("fechamento.html", {
    turno, rows, deslocados, observacoes: obs ? obs.texto : "",
    questionario_respostas: qrows.filter((r) => r.resposta !== "NÃO SE APLICA"),
    mesa: turno.mesa || "MESA NÃO INFORMADA",
    data_display: dataDisplay(turno.data),
  });
});
