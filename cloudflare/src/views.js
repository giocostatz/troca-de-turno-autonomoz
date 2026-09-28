// Renderização das telas (templates Jinja originais) + url_for no estilo Flask.

import { Environment, splitArgs, toStr } from "./jinja.js";
import TEMPLATE_SOURCES from "./templates.generated.js";

// Endpoints com os mesmos nomes das funções do app Flask original.
export const ENDPOINTS = {
  dashboard: "/",
  login: "/login",
  logout: "/logout",
  notificacoes: "/notificacoes",
  notificacoes_ler: "/notificacoes/<int:notification_id>/ler",
  notificacoes_ler_todas: "/notificacoes/ler-todas",
  mesas: "/mesas",
  mesas_historico_detalhe: "/mesas/historico/<int:hid>",
  chat: "/chat",
  chat_dinamica: "/chat/dinamica",
  chat_dinamica_salvar: "/chat/dinamica/salvar",
  chat_messages: "/chat/messages",
  chat_send: "/chat/send",
  chat_read: "/chat/read",
  chat_unread_sources: "/chat/unread_sources",
  chat_unread: "/chat/unread",
  sla: "/sla",
  calcular_sla: "/sla/calcular",
  focal_historico: "/focal/historico",
  focal_historico_detalhe: "/focal/historico/<data>",
  focal: "/focal",
  troca_de_turno: "/troca-de-turno",
  turno_opcoes: "/turno/<int:turno_id>/opcoes",
  registrar_troca: "/troca-de-turno/registrar/<int:turno_id>",
  questionario_legacy: "/questionario-legado",
  alterar_mesa_troca: "/troca-de-turno/<int:turno_id>/alterar-mesa",
  cancelar_troca: "/troca-de-turno/<int:turno_id>/cancelar",
  criar_aviso_operacional: "/avisos-operacionais/criar",
  encerrar_aviso_operacional: "/avisos-operacionais/<int:aviso_id>/encerrar",
  avisos_operacionais: "/avisos-operacionais",
  questionario: "/questionario",
  triagem: "/triagem",
  triagem_rumo: "/triagem/RUMO",
  triagem_rumo_revisao: "/triagem/RUMO/revisao",
  finalizar_triagem_rumo: "/triagem/RUMO/finalizar",
  triagem_rumo_mesa: "/triagem/RUMO/<mesa>",
  triagem_rumo_cidade: "/triagem/RUMO/<mesa>/<path:cidade>",
  salvar_triagem: "/triagem/salvar",
  triagem_conclusao: "/triagem/conclusao",
  finalizar_triagem: "/triagem/finalizar",
  triagem_malha: "/triagem/<malha>",
  troca_revisao: "/troca-de-turno/revisao",
  registros_confirmacao: "/registros/confirmacao/<int:turno_id>",
  passagem_recebimento: "/passagem/<int:turno_id>",
  passagem_disponibilidade: "/passagem/<int:turno_id>/disponibilidade",
  passagem_troca_detalhe: "/passagem/<int:turno_id>/troca",
  assumir_passagem: "/passagem/<int:turno_id>/assumir",
  painel_central: "/painel-central",
  turnos_operacao: "/turnos",
  acompanhamento: "/acompanhamento",
  registros: "/registros",
  ocorrencias: "/ocorrencias",
  deslocados: "/deslocados",
  historico: "/historico",
  historico_troca: "/historico/troca",
  historico_triagem: "/historico/triagem",
  historico_data: "/historico/<data>",
  fechamento: "/fechamento",
  static: "/static/<path:filename>",
};

const PARAM_RE = /<(?:(int|path|string):)?([A-Za-z_]+)>/g;

// Codifica como o Werkzeug: mantém letras, números e alguns símbolos seguros.
function quotePath(value, keepSlash) {
  return encodeURIComponent(toStr(value))
    .replace(/%2F/gi, keepSlash ? "/" : "%2F")
    .replace(/%40/g, "@").replace(/%3A/gi, ":").replace(/%2C/gi, ",");
}

export function urlFor(endpoint, params = {}) {
  const pattern = ENDPOINTS[endpoint];
  if (!pattern) throw new Error(`url_for: endpoint desconhecido "${endpoint}"`);
  const used = new Set();
  const path = pattern.replace(PARAM_RE, (m, conv, name) => {
    if (params[name] === undefined || params[name] === null) throw new Error(`url_for("${endpoint}"): falta o parâmetro ${name}`);
    used.add(name);
    return quotePath(params[name], conv === "path");
  });
  const query = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (used.has(k) || v === undefined || v === null) continue;
    query.append(k, toStr(v));
  }
  const qs = query.toString();
  return qs ? `${path}?${qs}` : path;
}

// url_for chamado de dentro dos templates: url_for('x', turno_id=1)
function templateUrlFor(...raw) {
  const { args, kwargs } = splitArgs(raw);
  return urlFor(args[0], kwargs);
}

let env = null;
export function templateEnv() {
  if (!env) {
    env = new Environment({ sources: TEMPLATE_SOURCES, globals: { url_for: templateUrlFor } });
    // Interpreta todos os templates uma única vez por instância.
    for (const name of Object.keys(TEMPLATE_SOURCES)) env.getTemplate(name);
  }
  return env;
}

export function renderTemplate(name, context) {
  return templateEnv().render(name, context);
}
