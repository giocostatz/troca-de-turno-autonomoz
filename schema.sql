CREATE TABLE IF NOT EXISTS turnos (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  data text NOT NULL,
  criado_em text NOT NULL,
  operador text,
  troca_enviada integer DEFAULT 0,
  mesa text,
  passagem_finalizada_em text,
  triagem_finalizada_em text,
  turno_finalizado_em text,
  entregue_em text,
  recebido_por text,
  recebido_em text,
  turno_status text DEFAULT 'EM_ANDAMENTO',
  periodo text
);

CREATE TABLE IF NOT EXISTS triagens (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint,
  cidade text,
  motorista text,
  malha text DEFAULT 'MRS',
  jornada text,
  status text,
  mostrar integer DEFAULT 1,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS deslocados (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint,
  motorista text,
  origem text,
  destino text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS os_sla (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint,
  os text,
  cliente text,
  tipo text,
  cidade text,
  disparo text,
  aceite text,
  agendamento text,
  chegada text,
  resultado text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS observacoes (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint,
  texto text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS permanencias (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint NOT NULL,
  local text NOT NULL,
  motorista text,
  ate_horas text,
  observacao text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS corridas_agendadas (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint NOT NULL,
  os text NOT NULL,
  cliente text,
  regiao text,
  horario text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS avisos_operacionais (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  texto text NOT NULL,
  criado_por text NOT NULL,
  criado_em text NOT NULL,
  expira_em text NOT NULL,
  ativo integer DEFAULT 1
);

CREATE TABLE IF NOT EXISTS ocorrencias (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint,
  operador text,
  categoria text NOT NULL,
  classificacao text,
  os text,
  data_ocorrencia text,
  horario_ocorrencia text,
  municipio_local text,
  descricao text,
  origem_destino text,
  jornada_uso text,
  quantidade_corridas text,
  regiao text,
  tipo_incidente text,
  evidencias text,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS questionarios (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint NOT NULL,
  secao text NOT NULL,
  pergunta text NOT NULL,
  resposta text NOT NULL,
  criado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS motoristas (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cliente text NOT NULL,
  mesa text,
  bloco text,
  cidade text NOT NULL,
  nome text NOT NULL,
  telefone text,
  carro text,
  placa text,
  ativo integer DEFAULT 1
);

CREATE TABLE IF NOT EXISTS rumo_draft_cities (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint NOT NULL,
  mesa text NOT NULL,
  bloco text NOT NULL,
  cidade text NOT NULL,
  concluida integer DEFAULT 0,
  atualizado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS rumo_draft_triagens (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  turno_id bigint NOT NULL,
  mesa text NOT NULL,
  bloco text NOT NULL,
  cidade text NOT NULL,
  motorista text NOT NULL,
  jornada text,
  status text,
  mostrar integer DEFAULT 1,
  atualizado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sender text NOT NULL,
  recipient text,
  channel_type text NOT NULL,
  channel_key text NOT NULL,
  message text NOT NULL,
  turn_id bigint,
  is_system integer DEFAULT 0,
  created_at text NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_reads (
  message_id bigint NOT NULL,
  username text NOT NULL,
  read_at text NOT NULL,
  PRIMARY KEY (message_id, username)
);

CREATE TABLE IF NOT EXISTS user_mesas (
  username text PRIMARY KEY,
  mesa text,
  ativo integer DEFAULT 1
);

CREATE TABLE IF NOT EXISTS user_mesa_access (
  username text NOT NULL,
  mesa text NOT NULL,
  ativo integer DEFAULT 1,
  PRIMARY KEY (username, mesa)
);

CREATE TABLE IF NOT EXISTS mesa_dinamica_ciclos (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  data text NOT NULL,
  periodo text NOT NULL,
  inicio_em text NOT NULL,
  fim_em text NOT NULL,
  atualizado_em text NOT NULL,
  atualizado_por text,
  salvo integer DEFAULT 0,
  status text DEFAULT 'ATIVA'
);

CREATE TABLE IF NOT EXISTS mesa_dinamica_historico (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ciclo_id bigint NOT NULL UNIQUE,
  data text NOT NULL,
  periodo text NOT NULL,
  salvo_em text NOT NULL,
  salvo_por text NOT NULL,
  arquivado_em text NOT NULL
);

CREATE TABLE IF NOT EXISTS mesa_dinamica_historico_itens (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  historico_id bigint NOT NULL,
  mesa text NOT NULL,
  username text NOT NULL
);

CREATE TABLE IF NOT EXISTS mesa_dinamica (
  data text NOT NULL,
  username text NOT NULL,
  mesa text NOT NULL,
  atualizado_por text NOT NULL,
  atualizado_em text NOT NULL,
  PRIMARY KEY (data, username, mesa)
);

CREATE TABLE IF NOT EXISTS notifications (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  created_at text NOT NULL,
  kind text NOT NULL DEFAULT 'INFO',
  title text NOT NULL,
  message text NOT NULL,
  target_type text NOT NULL DEFAULT 'ALL',
  target_value text,
  link text,
  read_by text
);
