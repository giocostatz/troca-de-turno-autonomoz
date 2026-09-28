// Rotas: SLA, área do focal, troca de turno (questionário), avisos operacionais.

import { redirect, route } from "./core.js";
import { OPERATORS, TURN_CARDS } from "./data.js";
import { avisosAtivos, getCurrentShift, turnoBusinessDate, truthy } from "./logic.js";
import { addHours, formatSeconds, isoDate, isoSeconds, nowLocal, parseTime } from "./time.js";

const FOCAL_AREA_USERS = new Set(["Alisson", "Supervisão"]);

// ---------------------------------------------------------------------------
// SLA
// ---------------------------------------------------------------------------

route("sla", ["GET"], async (ctx) => ctx.render("sla.html"));

function margin(diff) {
  const a = Math.abs(diff);
  return (diff >= 0 ? "+" : "-") + String(Math.floor(a / 60)).padStart(2, "0") + ":" + String(a % 60).padStart(2, "0");
}

route("calcular_sla", ["POST"], async (ctx) => {
  const cliente = (ctx.form("cliente", "") || "").trim().toUpperCase();
  const tipo = (ctx.form("tipo", "Eventual") || "").trim();
  const osNum = (ctx.form("os", "") || "").trim();
  const cidade = (ctx.form("cidade", "") || "").trim();
  const disparo = (ctx.form("disparo", "") || "").trim();
  const aceite = (ctx.form("aceite", "") || "").trim();
  const agendamento = (ctx.form("agendamento", "") || "").trim();
  const chegada = (ctx.form("chegada", "") || "").trim();
  const nc = ctx.form("nc") === "on";
  const slaRaw = (ctx.form("sla_minutos", "") || "").trim();
  const slaMinutos = /^\d+$/.test(slaRaw) ? parseInt(slaRaw, 10) : null;

  let resultado = "N/C";
  let detalhe = "Cidade fora da base / sem motorista da empresa.";
  let deadline = "—";
  let margem = "—";

  const chegadaSec = parseTime(chegada);
  if (!osNum || !cidade) {
    resultado = "PREENCHIMENTO INCOMPLETO";
    detalhe = "Informe a OS e a cidade/origem.";
  } else if (nc) {
    resultado = "N/C";
  } else if (tipo === "Eventual") {
    const inicio = parseTime(disparo);
    if (inicio === null || chegadaSec === null || slaMinutos === null) {
      resultado = "PREENCHIMENTO INCOMPLETO";
      detalhe = "Para eventual, informe disparo, chegada e prazo SLA.";
    } else {
      const limite = inicio + slaMinutos * 60;
      // A chegada "antes" do disparo é do dia seguinte (virada da madrugada).
      let chegadaCmp = chegadaSec;
      if (chegadaCmp < inicio) chegadaCmp += 86400;
      deadline = formatSeconds(limite);
      const diff = limite - chegadaCmp;
      margem = margin(diff);
      if (chegadaCmp <= limite) {
        resultado = "CUMPRIU SLA";
        detalhe = `Chegada dentro do prazo de ${slaMinutos} minutos.`;
      } else {
        resultado = "NÃO CUMPRIU SLA";
        detalhe = `Chegada após o limite de ${slaMinutos} minutos.`;
      }
    }
  } else {
    const limite = parseTime(agendamento);
    if (limite === null || chegadaSec === null) {
      resultado = "PREENCHIMENTO INCOMPLETO";
      detalhe = "Para agendada, informe agendamento e chegada.";
    } else {
      deadline = formatSeconds(limite);
      const diff = limite - chegadaSec;
      margem = margin(diff);
      if (chegadaSec <= limite) {
        resultado = "CUMPRIU SLA";
        detalhe = "Chegada realizada antes ou no horário agendado.";
      } else {
        resultado = "NÃO CUMPRIU SLA";
        detalhe = "Chegada realizada após o horário agendado.";
      }
    }
  }

  const now = nowLocal();
  const turno = await ctx.db.get("SELECT id FROM turnos WHERE data=? ORDER BY id DESC LIMIT 1", [isoDate(now)]);
  await ctx.db.run(
    "INSERT INTO os_sla (turno_id,os,cliente,tipo,cidade,disparo,aceite,agendamento,chegada,resultado,criado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
    [turno ? turno.id : null, osNum, cliente, tipo, cidade, disparo, aceite, agendamento, chegada, resultado, isoSeconds(now)],
  );

  return ctx.render("sla_result.html", {
    cliente, tipo, os_num: osNum, cidade, disparo, aceite, agendamento, chegada,
    sla_minutos: slaMinutos, resultado, detalhe, deadline, margem,
  });
});

// ---------------------------------------------------------------------------
// Focal
// ---------------------------------------------------------------------------

function latestByOperator(rows) {
  const latest = {};
  for (const row of rows) {
    const name = row.operador || "Operador";
    if (!(name in latest)) latest[name] = row;
  }
  return latest;
}

route("focal_historico", ["GET"], async (ctx) => {
  if (!FOCAL_AREA_USERS.has(ctx.operatorName())) return redirect(ctx.urlFor("dashboard"));
  const rows = await ctx.db.all(`
    SELECT t.data,
           COUNT(DISTINCT t.id) AS turnos_registrados,
           COUNT(DISTINCT CASE WHEN t.troca_enviada = 1 THEN t.id END) AS trocas_enviadas,
           COUNT(DISTINCT CASE WHEN t.troca_enviada = 0 THEN t.id END) AS trocas_pendentes,
           COUNT(DISTINCT CASE WHEN tr.malha = 'MRS' THEN t.id END) AS mrs_registradas,
           COUNT(DISTINCT CASE WHEN tr.malha = 'VLI' THEN t.id END) AS vli_registradas
      FROM turnos t
      LEFT JOIN triagens tr ON tr.turno_id = t.id
     GROUP BY t.data
     ORDER BY t.data DESC
     LIMIT 60`);
  const history = [];
  for (const row of rows) {
    const ops = await ctx.db.all("SELECT operador, troca_enviada, id FROM turnos WHERE data = ? ORDER BY id DESC", [row.data]);
    const latest = latestByOperator(ops);
    const total = OPERATORS.length;
    const enviadas = OPERATORS.filter((n) => latest[n] && truthy(latest[n].troca_enviada)).length;
    history.push({ data: row.data, enviadas, pendentes: total - enviadas, total, mrs: row.mrs_registradas, vli: row.vli_registradas });
  }
  return ctx.render("focal_historico.html", { history });
});

route("focal_historico_detalhe", ["GET"], async (ctx, { data }) => {
  if (!FOCAL_AREA_USERS.has(ctx.operatorName())) return redirect(ctx.urlFor("dashboard"));
  const rows = await ctx.db.all("SELECT id, operador, criado_em, troca_enviada FROM turnos WHERE data = ? ORDER BY id DESC", [data]);
  const latest = latestByOperator(rows);
  const detail = OPERATORS.map((nome) => {
    const row = latest[nome];
    return { nome, enviada: Boolean(row && truthy(row.troca_enviada)), criado_em: row ? row.criado_em : null };
  });
  return ctx.render("focal_historico_detalhe.html", { data, detail });
});

route("focal", ["GET"], async (ctx) => {
  if (!FOCAL_AREA_USERS.has(ctx.operatorName())) return redirect(ctx.urlFor("dashboard"));
  const selectedDate = ctx.arg("data") || isoDate(nowLocal());
  const rows = await ctx.db.all(`
    SELECT t.id, t.data, t.operador, t.criado_em, t.troca_enviada,
           COALESCE(SUM(CASE WHEN tr.malha='MRS' THEN 1 ELSE 0 END), 0) AS mrs_rows,
           COALESCE(SUM(CASE WHEN tr.malha='VLI' THEN 1 ELSE 0 END), 0) AS vli_rows
      FROM turnos t
      LEFT JOIN triagens tr ON tr.turno_id = t.id
     WHERE t.data = ?
     GROUP BY t.id
     ORDER BY t.id DESC`, [selectedDate]);
  const byOperator = latestByOperator(rows);
  const monitorados = OPERATORS.map((operator) => {
    const row = byOperator[operator];
    const troca = Boolean(row && truthy(row.troca_enviada));
    const mrs = Boolean(row && row.mrs_rows > 0);
    const vli = Boolean(row && row.vli_rows > 0);
    const triagem = mrs && vli ? "CONCLUÍDA" : mrs || vli ? "PARCIAL" : "PENDENTE";
    return { nome: operator, turno_id: row ? row.id : null, troca, mrs, vli, triagem, criado_em: row ? row.criado_em : null };
  });
  const enviadas = monitorados.filter((r) => r.troca).length;
  return ctx.render("focal.html", {
    monitorados,
    selected_date: selectedDate,
    enviadas,
    pendentes: monitorados.length - enviadas,
    triagens_concluidas: monitorados.filter((r) => r.triagem === "CONCLUÍDA").length,
    triagens_parciais: monitorados.filter((r) => r.triagem === "PARCIAL").length,
  });
});

// ---------------------------------------------------------------------------
// Troca de turno
// ---------------------------------------------------------------------------

const MESAS_TROCA = [
  { id: "MESA 1", titulo: "MESA 1", descricao: "ZTO · CENTRAL · NORTE", clientes: ["ZTO", "CENTRAL", "NORTE"], icon: "01" },
  { id: "MESA 2", titulo: "MESA 2", descricao: "BAIXADA · SUL · OUTRAS OPERAÇÕES", clientes: ["BAIXADA", "SUL", "OUTRAS"], icon: "02" },
  { id: "MESA 3", titulo: "MESA 3", descricao: "MOBILIDADE CONTÍNUA", clientes: ["MOBILIDADE CONTÍNUA"], icon: "03" },
  { id: "MESA 4", titulo: "MESA 4", descricao: "VLI · G4S", clientes: ["VLI", "G4S"], icon: "04" },
  { id: "MESA 5", titulo: "MESA 5", descricao: "MRS · LORAM · RAÍZEN", clientes: ["MRS", "LORAM", "RAÍZEN"], icon: "05" },
];

route("troca_de_turno", ["GET", "POST"], async (ctx) => {
  const operator = ctx.operatorName();
  if (ctx.method === "GET") {
    // Uma troca em andamento não volta para a escolha de mesa.
    const ativo = await ctx.db.get(
      "SELECT id FROM turnos WHERE operador=? AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM') ORDER BY id DESC LIMIT 1",
      [operator],
    );
    if (ativo) return redirect(ctx.urlFor("turno_opcoes", { turno_id: ativo.id }));
  }
  if (ctx.method === "POST") {
    const mesa = (ctx.form("mesa") || "").trim().toUpperCase();
    if (!MESAS_TROCA.some((m) => m.id === mesa)) return redirect(ctx.urlFor("troca_de_turno"));
    const nowDt = nowLocal();
    const shift = getCurrentShift(nowDt);
    if (!shift) return redirect(ctx.urlFor("troca_de_turno"));
    const data = turnoBusinessDate(nowDt);
    const now = isoSeconds(nowDt);
    const turnoId = await ctx.db.tx(async (t) => {
      const existing = await t.get(
        `SELECT id FROM turnos
          WHERE data=? AND periodo=? AND mesa=? AND operador=?
            AND COALESCE(turno_status,'EM_ANDAMENTO') IN ('EM_ANDAMENTO','AGUARDANDO_TRIAGEM')
          ORDER BY id DESC LIMIT 1`,
        [data, shift.code, mesa, operator],
      );
      if (existing) return existing.id;
      const ins = await t.get(
        "INSERT INTO turnos(data, criado_em, operador, troca_enviada, mesa, periodo, turno_status) VALUES (?,?,?,?,?,?,?) RETURNING id",
        [data, now, operator, 0, mesa, shift.code, "EM_ANDAMENTO"],
      );
      return ins.id;
    });
    ctx.session.turno_id = turnoId;
    ctx.session.turno_mesa = mesa;
    return redirect(ctx.urlFor("turno_opcoes", { turno_id: turnoId }));
  }
  return ctx.render("troca_mesas.html", { mesas: MESAS_TROCA, operator_name: operator, data_default: isoDate(nowLocal()) });
});

route("turno_opcoes", ["GET"], async (ctx, { turno_id: turnoId }) => {
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("troca_de_turno"));
  if ((turno.operador || "") !== ctx.operatorName()) return redirect(ctx.urlFor("dashboard"));
  const totalTriagem = (await ctx.db.get("SELECT COUNT(*) AS n FROM triagens WHERE turno_id=?", [turnoId])).n;
  ctx.session.turno_id = turnoId;
  ctx.session.turno_mesa = turno.mesa;
  return ctx.render("turno_opcoes.html", {
    turno, turno_id: turnoId, troca_concluida: truthy(turno.troca_enviada), triagem_iniciada: totalTriagem > 0,
  });
});

// Posição do cartão de deslocamento na lista achatada de TURN_CARDS.
function deslocamentoIndex() {
  let idx = 0;
  for (const group of TURN_CARDS) {
    for (const item of group.items) {
      if (item.tipo === "deslocamento") return idx;
      idx++;
    }
  }
  return 0;
}

async function registrarTroca(ctx, turnoId) {
  const now = isoSeconds(nowLocal());
  const f = (name) => (ctx.form(name) || "").trim();
  const turno = await ctx.db.get("SELECT id FROM turnos WHERE id=?", [turnoId]);
  if (!turno) return redirect(ctx.urlFor("troca_de_turno"));

  // O bloco de deslocamento é obrigatório: registrar um ou marcar que não houve.
  const deslocOk = ctx.form("nao_houve_deslocamento") === "1";
  const dIdx = deslocamentoIndex();
  const deslocPreenchido = ["motorista", "os", "tempo", "regiao"].some((campo) => f(`desloc_${campo}_${dIdx}`));
  if (!(deslocOk || deslocPreenchido)) {
    return redirect(ctx.urlFor("questionario", { turno_id: turnoId }) + "#deslocamento-obrigatorio");
  }

  await ctx.db.tx(async (t) => {
    // Evita duplicação caso o navegador reenvie o formulário.
    for (const table of ["questionarios", "deslocados", "observacoes", "permanencias", "corridas_agendadas"]) {
      await t.run(`DELETE FROM ${table} WHERE turno_id=?`, [turnoId]);
    }
    const observacaoGeral = f("observacao_geral");
    if (observacaoGeral) {
      await t.run("INSERT INTO observacoes(turno_id,texto,criado_em) VALUES(?,?,?)", [turnoId, observacaoGeral, now]);
    }
    for (const local of ["ITU", "APUCARANA"]) {
      const lk = local.toLowerCase();
      const motorista = f(`permanencia_${lk}_motorista`);
      const ate = f(`permanencia_${lk}_ate`);
      const obs = f(`permanencia_${lk}_observacao`);
      if (motorista || ate || obs) {
        await t.run(
          "INSERT INTO permanencias(turno_id,local,motorista,ate_horas,observacao,criado_em) VALUES(?,?,?,?,?,?)",
          [turnoId, local, motorista, ate, obs, now],
        );
      }
    }
    // Corridas agendadas: linhas ag_*_0..N (mesma varredura do original).
    let i = 0;
    for (;;) {
      const osNum = f(`ag_os_${i}`);
      const cliente = f(`ag_cliente_${i}`);
      const regiao = f(`ag_regiao_${i}`);
      const horario = f(`ag_horario_${i}`);
      if (!(osNum || cliente || regiao || horario)) {
        if (i > 30) break;
        i++;
        continue;
      }
      if (osNum) {
        await t.run(
          "INSERT INTO corridas_agendadas(turno_id,os,cliente,regiao,horario,criado_em) VALUES(?,?,?,?,?,?)",
          [turnoId, osNum, cliente, regiao, horario, now],
        );
      }
      i++;
      if (i > 50) break;
    }
    if (deslocOk && !deslocPreenchido) {
      await t.run(
        "INSERT INTO questionarios(turno_id,secao,pergunta,resposta,criado_em) VALUES(?,?,?,?,?)",
        [turnoId, "DESLOCAMENTOS", "Motorista deslocado", "Não houve deslocamento.", now],
      );
    }
    let idx = 0;
    for (const group of TURN_CARDS) {
      for (const item of group.items) {
        const titulo = item.titulo;
        const tipo = item.tipo || "normal";
        if (tipo === "yesno") {
          const detalhe = f(`detail_${idx}`);
          if (ctx.form(`engrenos_${idx}`) === "SIM") {
            await t.run(
              "INSERT INTO questionarios (turno_id, secao, pergunta, resposta, criado_em) VALUES (?,?,?,?,?)",
              [turnoId, group.section, titulo, "SIM" + (detalhe ? ` — ${detalhe}` : ""), now],
            );
          }
        } else if (tipo === "deslocamento") {
          const motorista = f(`desloc_motorista_${idx}`);
          const osNum = f(`desloc_os_${idx}`);
          const tempo = f(`desloc_tempo_${idx}`);
          const regiao = f(`desloc_regiao_${idx}`);
          if (motorista || osNum || tempo || regiao) {
            const partes = [];
            if (motorista) partes.push(`Motorista: ${motorista}`);
            if (osNum) partes.push(`OS: ${osNum}`);
            if (tempo) partes.push(`Tempo no apoio: ${tempo}`);
            if (regiao) partes.push(`Região coberta: ${regiao}`);
            await t.run(
              "INSERT INTO questionarios (turno_id, secao, pergunta, resposta, criado_em) VALUES (?,?,?,?,?)",
              [turnoId, group.section, titulo, partes.join(" | "), now],
            );
            await t.run(
              "INSERT INTO deslocados(turno_id, motorista, origem, destino, criado_em) VALUES (?,?,?,?,?)",
              [turnoId, motorista, "", regiao, now],
            );
          }
        } else {
          const detalhe = f(`detail_${idx}`);
          if (ctx.form(`card_${idx}`) === "1") {
            await t.run(
              "INSERT INTO questionarios (turno_id, secao, pergunta, resposta, criado_em) VALUES (?,?,?,?,?)",
              [turnoId, group.section, titulo, detalhe || "Selecionado para acompanhamento.", now],
            );
          }
        }
        idx++;
      }
    }
    await t.run(
      "UPDATE turnos SET troca_enviada=1, passagem_finalizada_em=?, turno_status='AGUARDANDO_TRIAGEM' WHERE id=?",
      [now, turnoId],
    );
  });
  return redirect(ctx.urlFor("troca_revisao", { turno_id: turnoId }));
}

route("registrar_troca", ["POST"], async (ctx, { turno_id: turnoId }) => registrarTroca(ctx, turnoId));

// Compatibilidade: links antigos para o questionário continuam abrindo a troca.
route("questionario_legacy", ["GET", "POST"], async (ctx) => {
  if (ctx.method === "POST") {
    const turnoId = ctx.session.turno_id;
    if (turnoId) return registrarTroca(ctx, turnoId);
  }
  return redirect(ctx.urlFor("troca_de_turno"));
});

// A mesa fica travada durante a troca; para trocar, cancela-se a troca inteira.
route("alterar_mesa_troca", ["POST"], async (ctx, { turno_id: turnoId }) => redirect(ctx.urlFor("questionario", { turno_id: turnoId })));

route("cancelar_troca", ["POST"], async (ctx, { turno_id: turnoId }) => {
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  if (!turno || (turno.operador || "") !== ctx.operatorName()) return redirect(ctx.urlFor("dashboard"));
  if (!["EM_ANDAMENTO", "AGUARDANDO_TRIAGEM"].includes(turno.turno_status || "EM_ANDAMENTO")) return redirect(ctx.urlFor("dashboard"));
  await ctx.db.tx(async (t) => {
    // Remove tudo o que pertence ao rascunho antes de apagar o turno.
    for (const table of ["questionarios", "triagens", "deslocados", "os_sla", "observacoes", "permanencias", "corridas_agendadas", "rumo_draft_triagens", "rumo_draft_cities"]) {
      await t.run(`DELETE FROM ${table} WHERE turno_id=?`, [turnoId]);
    }
    await t.run("DELETE FROM turnos WHERE id=?", [turnoId]);
  });
  if (ctx.session.turno_id === turnoId) {
    delete ctx.session.turno_id;
    delete ctx.session.turno_mesa;
  }
  return redirect(ctx.urlFor("dashboard"));
});

// ---------------------------------------------------------------------------
// Avisos operacionais
// ---------------------------------------------------------------------------

route("criar_aviso_operacional", ["POST"], async (ctx) => {
  const texto = (ctx.form("texto") || "").trim();
  const duracao = ctx.form("duracao") || "24";
  let horas = /^\s*[-+]?\d+\s*$/.test(duracao) ? parseInt(duracao, 10) : 24;
  horas = Math.max(1, Math.min(horas, 168));
  if (texto) {
    const agora = nowLocal();
    await ctx.db.run(
      "INSERT INTO avisos_operacionais(texto,criado_por,criado_em,expira_em,ativo) VALUES(?,?,?,?,1)",
      [texto, ctx.operatorName(), isoSeconds(agora), isoSeconds(addHours(agora, horas))],
    );
  }
  return redirect(ctx.referrer || ctx.urlFor("dashboard"));
});

route("encerrar_aviso_operacional", ["POST"], async (ctx, { aviso_id: avisoId }) => {
  await ctx.db.run("UPDATE avisos_operacionais SET ativo=0 WHERE id=?", [avisoId]);
  return redirect(ctx.referrer || ctx.urlFor("dashboard"));
});

route("avisos_operacionais", ["GET"], async (ctx) => ({ avisos: await avisosAtivos(ctx.db) }));

route("questionario", ["GET"], async (ctx) => {
  const turnoId = ctx.argInt("turno_id") || ctx.session.turno_id;
  if (!turnoId) return redirect(ctx.urlFor("troca_de_turno"));
  const turno = await ctx.db.get("SELECT * FROM turnos WHERE id=?", [turnoId]);
  const avisos = await avisosAtivos(ctx.db);
  if (!turno) return redirect(ctx.urlFor("troca_de_turno"));
  if ((turno.operador || "") !== ctx.operatorName()) return redirect(ctx.urlFor("dashboard"));
  if (!["EM_ANDAMENTO", "AGUARDANDO_TRIAGEM"].includes(turno.turno_status || "EM_ANDAMENTO")) {
    return redirect(ctx.urlFor("turno_opcoes", { turno_id: turnoId }));
  }
  const turnCards = [...TURN_CARDS];
  if ((turno.mesa || "") === "MESA 3") {
    turnCards.push({ section: "PERMANÊNCIAS", items: [{ titulo: "Permanências", descricao: "Registre atuações prolongadas da Mesa 3 em localidades específicas.", tipo: "permanencias" }] });
  }
  turnCards.push({ section: "CORRIDAS AGENDADAS", items: [{ titulo: "Corridas agendadas", descricao: "Registre as corridas que o próximo turno precisa acompanhar.", tipo: "agendadas" }] });
  return ctx.render("questionario.html", {
    turn_cards: turnCards, operator_name: ctx.operatorName(), turno, turno_id: turnoId,
    mesa: turno.mesa || "MESA NÃO INFORMADA", avisos_ativos: avisos,
  });
});
