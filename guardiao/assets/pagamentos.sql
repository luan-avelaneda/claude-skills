-- Pagamento e reembolso: pedido, cupom, confirmação por webhook, 7 dias e estorno.
-- É um MODELO: leia, ajuste nomes e salve como migration do projeto.
-- Feito para Supabase; em outro Postgres, troque service_role pelo papel do backend.
--
-- NÃO existe coluna de cartão, CVV, validade ou senha, e não deve existir. O cartão é digitado
-- na página do provedor; aqui fica só o identificador da transação, que não serve para cobrar ninguém.
--
-- Ordem: criar_pedido -> checkout do provedor -> webhook ASSINADO -> confirmar_pagamento -> tem_acesso
--        solicitar_estorno -> API do provedor (chave de idempotência = id do estorno) -> webhook -> registrar_estorno
-- Só o servidor chama estas funções. p_usuario vem da sessão conferida no servidor, nunca do corpo da requisição.

create schema if not exists pagamentos;
revoke all on schema pagamentos from public;

create table if not exists pagamentos.produtos (
  id text primary key,
  nome text not null,
  preco_centavos integer not null check (preco_centavos > 0),
  moeda text not null default 'BRL' check (moeda ~ '^[A-Z]{3}$'),
  garantia_dias integer not null default 7 check (garantia_dias >= 7), -- 7 é o mínimo do CDC art. 49
  disponivel_em timestamptz,              -- pré-venda: o prazo só corre quando o acesso abre
  ativo boolean not null default true
);

create table if not exists pagamentos.cupons (
  codigo text primary key check (codigo = upper(codigo)),
  percentual integer not null check (percentual between 1 and 99),
  max_usos integer not null check (max_usos > 0),
  usos integer not null default 0 check (usos between 0 and max_usos),
  expira_em timestamptz
);

-- Sem "on delete cascade" de propósito: excluir a conta não pode apagar o registro fiscal.
create table if not exists pagamentos.pedidos (
  id uuid primary key default gen_random_uuid(),
  usuario uuid not null,
  produto text not null references pagamentos.produtos (id),
  valor_centavos integer not null check (valor_centavos > 0),
  moeda text not null,
  garantia_dias integer not null,         -- copiado na compra: mudar o produto não muda o combinado
  cupom text references pagamentos.cupons (codigo),
  status text not null default 'criado'
    check (status in ('criado', 'expirado', 'pago', 'estorno_solicitado', 'estornado', 'contestado')),
  provedor text,
  provedor_id text,
  estornado_centavos integer not null default 0 check (estornado_centavos between 0 and valor_centavos),
  criado_em timestamptz not null default now(),
  pago_em timestamptz,
  liberado_em timestamptz,
  unique (provedor, provedor_id)
);
create index if not exists pedidos_usuario_idx on pagamentos.pedidos (usuario, produto);
create index if not exists pedidos_status_idx on pagamentos.pedidos (status, criado_em);

-- Um cupom por pessoa, garantido pelo banco e não pela tela.
create table if not exists pagamentos.cupom_usos (
  cupom text not null references pagamentos.cupons (codigo),
  usuario uuid not null,
  pedido uuid not null references pagamentos.pedidos (id),
  primary key (cupom, usuario)
);

create table if not exists pagamentos.eventos (
  provedor text not null,
  evento_id text not null,
  pedido uuid not null references pagamentos.pedidos (id),
  recebido_em timestamptz not null default now(),
  primary key (provedor, evento_id)
);

create table if not exists pagamentos.estornos (
  id uuid primary key default gen_random_uuid(),
  pedido uuid not null unique references pagamentos.pedidos (id), -- clique duplo não gera dois
  valor_centavos integer not null check (valor_centavos > 0),
  solicitado_em timestamptz not null default now(),
  concluido_em timestamptz
);

-- Alguém precisa olhar esta tabela: aqui aparecem dinheiro recebido errado e fraude.
create table if not exists pagamentos.alertas (
  id bigint generated always as identity primary key,
  pedido uuid not null,
  tipo text not null,
  detalhe jsonb not null,
  criado_em timestamptz not null default now(),
  resolvido_em timestamptz
);

do $$ declare t text; begin
  foreach t in array array['produtos', 'cupons', 'pedidos', 'cupom_usos', 'eventos', 'estornos', 'alertas'] loop
    execute format('alter table pagamentos.%I enable row level security', t);
  end loop;
end $$;

-- 1) CRIAR PEDIDO: o preço sai do banco. Não há parâmetro de valor de propósito.
create or replace function public.criar_pedido(p_usuario uuid, p_produto text, p_cupom text default null)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_prod pagamentos.produtos; v_cupom pagamentos.cupons; v_ped pagamentos.pedidos;
  v_codigo text := nullif(upper(trim(p_cupom)), ''); v_valor integer;
begin
  if p_usuario is null then raise exception 'usuario obrigatorio'; end if;
  select * into v_prod from pagamentos.produtos where id = p_produto and ativo;
  if not found then return jsonb_build_object('ok', false, 'motivo', 'produto'); end if;
  v_valor := v_prod.preco_centavos;
  if v_codigo is not null then
    -- a trava na linha do cupom faz compras simultâneas entrarem em fila
    select * into v_cupom from pagamentos.cupons where codigo = v_codigo for update;
    if not found or v_cupom.usos >= v_cupom.max_usos or v_cupom.expira_em <= now()
       or exists (select 1 from pagamentos.cupom_usos where cupom = v_codigo and usuario = p_usuario) then
      return jsonb_build_object('ok', false, 'motivo', 'cupom');
    end if;
    v_valor := greatest(1, v_valor - (v_valor::bigint * v_cupom.percentual / 100)::integer);
  end if;
  insert into pagamentos.pedidos (usuario, produto, valor_centavos, moeda, garantia_dias, cupom)
  values (p_usuario, v_prod.id, v_valor, v_prod.moeda, v_prod.garantia_dias, v_codigo) returning * into v_ped;
  if v_codigo is not null then
    insert into pagamentos.cupom_usos (cupom, usuario, pedido) values (v_codigo, p_usuario, v_ped.id);
    update pagamentos.cupons set usos = usos + 1 where codigo = v_codigo;
  end if;
  return jsonb_build_object('ok', true, 'pedido', v_ped.id, 'valor_centavos', v_ped.valor_centavos, 'moeda', v_ped.moeda);
end $$;

-- 2) CONFIRMAR: chame só depois de verificar a assinatura E consultar o pagamento na API do provedor.
-- Passe o que a API respondeu, não o corpo do webhook. Só para pagamento aprovado/capturado.
create or replace function public.confirmar_pagamento(
  p_provedor text, p_evento text, p_provedor_id text, p_pedido uuid, p_valor integer, p_moeda text)
returns text language plpgsql security definer set search_path = '' as $$
declare v pagamentos.pedidos; v_abre timestamptz;
begin
  if p_provedor is null or p_evento is null or p_provedor_id is null or p_valor is null or p_moeda is null then
    raise exception 'parametros de pagamento invalidos';
  end if;
  select * into v from pagamentos.pedidos where id = p_pedido for update;
  if not found then return 'desconhecido'; end if;
  insert into pagamentos.eventos (provedor, evento_id, pedido) values (p_provedor, p_evento, p_pedido) on conflict do nothing;
  if not found then return 'repetido'; end if;

  if v.provedor_id is not null then
    if v.provedor = p_provedor and v.provedor_id = p_provedor_id then return 'repetido'; end if;
    -- pagou duas vezes o mesmo pedido: o segundo valor precisa ser devolvido
    insert into pagamentos.alertas (pedido, tipo, detalhe) values (p_pedido, 'pagamento_duplicado',
      jsonb_build_object('provedor', p_provedor, 'provedor_id', p_provedor_id, 'valor', p_valor));
    return 'duplicado';
  end if;
  if p_valor <> v.valor_centavos or upper(p_moeda) <> v.moeda
     or exists (select 1 from pagamentos.pedidos where provedor = p_provedor and provedor_id = p_provedor_id) then
    insert into pagamentos.alertas (pedido, tipo, detalhe) values (p_pedido, 'pagamento_divergente',
      jsonb_build_object('provedor', p_provedor, 'provedor_id', p_provedor_id, 'esperado', v.valor_centavos, 'recebido', p_valor, 'moeda', p_moeda));
    return 'divergente';
  end if;
  select disponivel_em into v_abre from pagamentos.produtos where id = v.produto;
  update pagamentos.pedidos set status = 'pago', provedor = p_provedor, provedor_id = p_provedor_id,
         pago_em = now(), liberado_em = greatest(now(), v_abre) where id = p_pedido;
  return 'confirmado';
end $$;

-- 3) ACESSO: consulte a cada abertura de conteúdo. Estorno e contestação cortam na hora.
create or replace function public.tem_acesso(p_usuario uuid, p_produto text)
returns boolean language sql stable security definer set search_path = '' as $$
  select exists (select 1 from pagamentos.pedidos
    where usuario = p_usuario and produto = p_produto and status = 'pago' and liberado_em <= now());
$$;

-- 4) PEDIR ESTORNO: integral, só o dono, até o fim do último dia no horário de Brasília.
-- O acesso termina aqui. Repetir devolve o mesmo estorno, então o servidor pode tentar de novo.
create or replace function public.solicitar_estorno(p_usuario uuid, p_pedido uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v pagamentos.pedidos; e pagamentos.estornos; v_limite date;
begin
  select * into v from pagamentos.pedidos where id = p_pedido and usuario = p_usuario for update;
  if not found then return jsonb_build_object('ok', false, 'motivo', 'pedido'); end if;
  if v.status = 'pago' then
    v_limite := (v.liberado_em at time zone 'America/Sao_Paulo')::date + v.garantia_dias;
    if (now() at time zone 'America/Sao_Paulo')::date > v_limite then
      return jsonb_build_object('ok', false, 'motivo', 'prazo', 'limite', v_limite);
    end if;
    insert into pagamentos.estornos (pedido, valor_centavos) values (p_pedido, v.valor_centavos - v.estornado_centavos);
    update pagamentos.pedidos set status = 'estorno_solicitado' where id = p_pedido;
  elsif v.status not in ('estorno_solicitado', 'estornado') then
    return jsonb_build_object('ok', false, 'motivo', 'status');
  end if;
  select * into e from pagamentos.estornos where pedido = p_pedido;
  if not found then return jsonb_build_object('ok', false, 'motivo', 'status'); end if; -- estornado direto no painel
  return jsonb_build_object('ok', true, 'estorno', e.id, 'valor_centavos', e.valor_centavos, 'protocolo_em', e.solicitado_em,
                            'provedor', v.provedor, 'provedor_id', v.provedor_id, 'concluido', e.concluido_em is not null);
end $$;

-- 5) REGISTRAR ESTORNO OU CONTESTAÇÃO avisados pelo provedor (inclusive os feitos no painel dele).
-- p_total_estornado é o ACUMULADO que a API informa, por isso evento repetido ou fora de ordem não soma duas vezes.
create or replace function public.registrar_estorno(
  p_provedor text, p_provedor_id text, p_total_estornado integer, p_contestacao boolean default false)
returns text language plpgsql security definer set search_path = '' as $$
declare v pagamentos.pedidos; v_total integer;
begin
  if p_total_estornado is null or p_total_estornado < 0 then raise exception 'valor de estorno invalido'; end if;
  select * into v from pagamentos.pedidos where provedor = p_provedor and provedor_id = p_provedor_id for update;
  -- chegou antes da confirmação: responda erro ao provedor para ele reenviar
  if not found then return 'desconhecido'; end if;
  if p_total_estornado > v.valor_centavos then
    insert into pagamentos.alertas (pedido, tipo, detalhe) values (v.id, 'estorno_maior_que_pago',
      jsonb_build_object('pago', v.valor_centavos, 'estornado', p_total_estornado));
  end if;
  v_total := least(v.valor_centavos, greatest(v.estornado_centavos, p_total_estornado));
  update pagamentos.pedidos set estornado_centavos = v_total,
         status = case when v_total = valor_centavos then 'estornado'
                       when p_contestacao then 'contestado' else status end
   where id = v.id returning * into v;
  if v.status = 'estornado' then
    update pagamentos.estornos set concluido_em = coalesce(concluido_em, now()) where pedido = v.id;
  end if;
  return v.status;
end $$;

-- 6) EXPIRAR pedido abandonado e devolver o cupom. Use prazo maior que a validade do boleto/Pix.
-- Se o pagamento chegar mesmo assim, confirmar_pagamento ainda libera: a pessoa pagou.
create or replace function public.expirar_pedidos(p_horas integer)
returns integer language plpgsql security definer set search_path = '' as $$
declare r record; n integer := 0;
begin
  if p_horas is null or p_horas < 1 then raise exception 'prazo invalido'; end if;
  for r in update pagamentos.pedidos set status = 'expirado'
            where status = 'criado' and criado_em < now() - make_interval(hours => p_horas) returning id, cupom loop
    n := n + 1;
    delete from pagamentos.cupom_usos where pedido = r.id;
    if found then update pagamentos.cupons set usos = usos - 1 where codigo = r.cupom; end if;
  end loop;
  return n;
end $$;

-- 7) PERMISSÕES: sem isto, qualquer visitante confirmaria o próprio pagamento.
do $$ declare f text; begin
  foreach f in array array[
    'criar_pedido(uuid, text, text)', 'confirmar_pagamento(text, text, text, uuid, integer, text)', 'tem_acesso(uuid, text)',
    'solicitar_estorno(uuid, uuid)', 'registrar_estorno(text, text, integer, boolean)', 'expirar_pedidos(integer)'] loop
    execute 'revoke all on function public.' || f || ' from public, anon, authenticated';
    execute 'grant execute on function public.' || f || ' to service_role';
  end loop;
end $$;

-- 8) CONFERIR TODO DIA (o ideal é avisar alguém se voltar linha):
-- select * from pagamentos.alertas where resolvido_em is null;
-- select * from pagamentos.estornos where concluido_em is null and solicitado_em < now() - interval '1 day';
