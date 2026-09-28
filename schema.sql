-- Schema para Supabase PostgreSQL
-- Execute este script no SQL Editor do Supabase

CREATE TABLE IF NOT EXISTS public.turnos (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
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
  turno_status text DEFAULT 'EM_ANDAMENTO'::text,
  periodo text,
  CONSTRAINT turnos_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.triagens (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint,
  cidade text,
  motorista text,
  malha text DEFAULT 'MRS'::text,
  jornada text,
  status text,
  mostrar integer DEFAULT 1,
  criado_em text NOT NULL,
  CONSTRAINT triagens_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.deslocados (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint,
  motorista text,
  origem text,
  destino text,
  criado_em text NOT NULL,
  CONSTRAINT deslocados_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.os_sla (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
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
  criado_em text NOT NULL,
  CONSTRAINT os_sla_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.observacoes (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint,
  texto text,
  criado_em text NOT NULL,
  CONSTRAINT observacoes_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.permanencias (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint NOT NULL,
  local text NOT NULL,
  motorista text,
  ate_horas text,
  observacao text,
  criado_em text NOT NULL,
  CONSTRAINT permanencias_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.corridas_agendadas (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint NOT NULL,
  os text NOT NULL,
  cliente text,
  regiao text,
  horario text,
  criado_em text NOT NULL,
  CONSTRAINT corridas_agendadas_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.avisos_operacionais (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  texto text NOT NULL,
  criado_por text NOT NULL,
  criado_em text NOT NULL,
  expira_em text NOT NULL,
  ativo integer DEFAULT 1,
  CONSTRAINT avisos_operacionais_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.ocorrencias (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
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
  criado_em text NOT NULL,
  CONSTRAINT ocorrencias_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.questionarios (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint NOT NULL,
  secao text NOT NULL,
  pergunta text NOT NULL,
  resposta text NOT NULL,
  criado_em text NOT NULL,
  CONSTRAINT questionarios_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.motoristas (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  cliente text NOT NULL,
  mesa text,
  bloco text,
  cidade text NOT NULL,
  nome text NOT NULL,
  telefone text,
  carro text,
  placa text,
  ativo integer DEFAULT 1,
  CONSTRAINT motoristas_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.rumo_draft_cities (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint NOT NULL,
  mesa text NOT NULL,
  bloco text NOT NULL,
  cidade text NOT NULL,
  concluida integer DEFAULT 0,
  atualizado_em text NOT NULL,
  CONSTRAINT rumo_draft_cities_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.rumo_draft_triagens (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  turno_id bigint NOT NULL,
  mesa text NOT NULL,
  bloco text NOT NULL,
  cidade text NOT NULL,
  motorista text NOT NULL,
  jornada text,
  status text,
  mostrar integer DEFAULT 1,
  atualizado_em text NOT NULL,
  CONSTRAINT rumo_draft_triagens_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.chat_messages (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  sender text NOT NULL,
  recipient text,
  channel_type text NOT NULL,
  channel_key text NOT NULL,
  message text NOT NULL,
  turn_id bigint,
  is_system integer DEFAULT 0,
  created_at text NOT NULL,
  CONSTRAINT chat_messages_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.chat_reads (
  message_id bigint NOT NULL,
  username text NOT NULL,
  read_at text NOT NULL,
  CONSTRAINT chat_reads_pkey PRIMARY KEY (message_id, username)
);

CREATE TABLE IF NOT EXISTS public.user_mesas (
  username text NOT NULL,
  mesa text,
  ativo integer DEFAULT 1,
  CONSTRAINT user_mesas_pkey PRIMARY KEY (username)
);

CREATE TABLE IF NOT EXISTS public.user_mesa_access (
  username text NOT NULL,
  mesa text NOT NULL,
  ativo integer DEFAULT 1,
  CONSTRAINT user_mesa_access_pkey PRIMARY KEY (username, mesa)
);

CREATE TABLE IF NOT EXISTS public.mesa_dinamica_ciclos (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  data text NOT NULL,
  periodo text NOT NULL,
  inicio_em text NOT NULL,
  fim_em text NOT NULL,
  atualizado_em text NOT NULL,
  atualizado_por text,
  salvo integer DEFAULT 0,
  status text DEFAULT 'ATIVA'::text,
  CONSTRAINT mesa_dinamica_ciclos_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.mesa_dinamica_historico (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  ciclo_id bigint NOT NULL UNIQUE,
  data text NOT NULL,
  periodo text NOT NULL,
  salvo_em text NOT NULL,
  salvo_por text NOT NULL,
  arquivado_em text NOT NULL,
  CONSTRAINT mesa_dinamica_historico_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.mesa_dinamica_historico_itens (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  historico_id bigint NOT NULL,
  mesa text NOT NULL,
  username text NOT NULL,
  CONSTRAINT mesa_dinamica_historico_itens_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.mesa_dinamica (
  data text NOT NULL,
  username text NOT NULL,
  mesa text NOT NULL,
  atualizado_por text NOT NULL,
  atualizado_em text NOT NULL,
  CONSTRAINT mesa_dinamica_pkey PRIMARY KEY (data, username, mesa)
);

CREATE TABLE IF NOT EXISTS public.notifications (
  id bigint GENERATED ALWAYS AS IDENTITY NOT NULL,
  created_at text NOT NULL,
  kind text NOT NULL DEFAULT 'INFO'::text,
  title text NOT NULL,
  message text NOT NULL,
  target_type text NOT NULL DEFAULT 'ALL'::text,
  target_value text,
  link text,
  read_by text,
  CONSTRAINT notifications_pkey PRIMARY KEY (id)
);
