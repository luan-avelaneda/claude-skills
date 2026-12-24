-- Limites no banco: chamadas, linhas por usuário e gasto de IA.
-- É um MODELO: leia, ajuste os números e salve como migration do projeto.
-- Feito para Supabase; em outro Postgres, troque service_role pelo papel do backend.
-- Funciona junto (não no lugar) do firewall: cada chamada negada ainda toca o banco.

create schema if not exists seguranca;
revoke all on schema seguranca from public;

-- 1) LIMITE DE CHAMADAS (janela fixa) ---------------------------------------
create table if not exists seguranca.limites (
  chave text not null,
  janela timestamptz not null,
  total integer not null default 0,
  expira_em timestamptz not null,
  primary key (chave, janela)
);
create index if not exists limites_expira_idx on seguranca.limites (expira_em);
alter table seguranca.limites enable row level security;

-- true = pode prosseguir. A chave deve ser montada no servidor: 'login:ip:1.2.3.4', 'ia:usuario:<uuid>'.
create or replace function public.consumir_limite(p_chave text, p_maximo integer, p_segundos integer)
returns boolean language plpgsql security definer set search_path = '' as $$
declare
  v_janela timestamptz;
  v_total integer;
begin
  if p_chave is null or length(p_chave) > 200 or p_maximo is null or p_maximo < 1
     or p_segundos is null or p_segundos < 1 then
    raise exception 'parametros de limite invalidos';
  end if;
  v_janela := to_timestamp(floor(extract(epoch from now()) / p_segundos) * p_segundos);
  -- incremento atômico: chamadas simultâneas não furam o limite
  insert into seguranca.limites as l (chave, janela, total, expira_em)
  values (p_chave, v_janela, 1, v_janela + make_interval(secs => p_segundos))
  on conflict (chave, janela) do update set total = l.total + 1
    where l.total <= p_maximo
  returning l.total into v_total;
  return coalesce(v_total <= p_maximo, false);
end $$;

-- 2) TETO DE LINHAS POR USUÁRIO ---------------------------------------------
-- Uso: create trigger teto_tarefas before insert or update of user_id on public.tarefas
--      for each row execute function seguranca.teto_de_linhas('user_id', '1000');
-- Crie índice na coluna do dono. Combine com CHECK de tamanho nos textos.
create or replace function seguranca.teto_de_linhas()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  v_coluna text := tg_argv[0];
  v_maximo integer := tg_argv[1]::integer;
  v_dono text := to_jsonb(new) ->> v_coluna;
  v_total integer;
begin
  if v_dono is null then
    raise exception 'coluna % obrigatoria', v_coluna using errcode = '23502';
  end if;
  if tg_op = 'UPDATE' and (to_jsonb(old) ->> v_coluna) is not distinct from v_dono then
    return new;
  end if;
  -- trava por dono: inserções simultâneas não furam o teto
  perform pg_advisory_xact_lock(hashtextextended(tg_relid::text || ':' || v_dono, 0));
  -- %L sem cast deixa o Postgres usar o tipo da coluna e, portanto, o índice
  execute format('select count(*) from (select 1 from %I.%I where %I = %L limit %s) t',
                 tg_table_schema, tg_table_name, v_coluna, v_dono, v_maximo) into v_total;
  if v_total >= v_maximo then
    raise exception 'limite de registros atingido' using errcode = 'P0001';
  end if;
  return new;
end $$;

-- 3) ORÇAMENTO DE IA --------------------------------------------------------
create table if not exists seguranca.uso_ia (
  escopo text not null,               -- 'global' ou o id do usuário
  dia date not null,
  mensagens integer not null default 0,
  tokens bigint not null default 0,
  primary key (escopo, dia)
);
alter table seguranca.uso_ia enable row level security;

-- Reserva ANTES de chamar o modelo (p_tokens = entrada estimada + máximo de saída).
create or replace function public.reservar_ia(
  p_usuario uuid, p_tokens integer, p_max_mensagens integer, p_max_tokens bigint, p_max_global bigint)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_dia date := (now() at time zone 'utc')::date;
  g seguranca.uso_ia; u seguranca.uso_ia;
begin
  if p_usuario is null or p_tokens is null or p_tokens < 1 or p_max_mensagens is null
     or p_max_tokens is null or p_max_global is null then
    raise exception 'parametros de reserva invalidos';
  end if;
  -- ordem fixa (global, depois usuário) evita deadlock
  insert into seguranca.uso_ia (escopo, dia) values ('global', v_dia) on conflict do nothing;
  insert into seguranca.uso_ia (escopo, dia) values (p_usuario::text, v_dia) on conflict do nothing;
  select * into g from seguranca.uso_ia where escopo = 'global' and dia = v_dia for update;
  select * into u from seguranca.uso_ia where escopo = p_usuario::text and dia = v_dia for update;
  if u.mensagens >= p_max_mensagens then return jsonb_build_object('permitido', false, 'motivo', 'mensagens'); end if;
  if u.tokens + p_tokens > p_max_tokens then return jsonb_build_object('permitido', false, 'motivo', 'tokens'); end if;
  if g.tokens + p_tokens > p_max_global then return jsonb_build_object('permitido', false, 'motivo', 'global'); end if;
  update seguranca.uso_ia set mensagens = mensagens + 1, tokens = tokens + p_tokens
   where dia = v_dia and escopo in ('global', p_usuario::text);
  return jsonb_build_object('permitido', true, 'dia', v_dia);
end $$;

-- Depois da resposta, troca a reserva pelo gasto real. Se nunca rodar, sobra a reserva (lado seguro).
create or replace function public.ajustar_ia(p_usuario uuid, p_dia date, p_reservado integer, p_real integer)
returns void language plpgsql security definer set search_path = '' as $$
begin
  if p_usuario is null or p_dia is null or p_reservado is null or p_real is null or p_reservado < 0 or p_real < 0 then
    raise exception 'parametros de ajuste invalidos';
  end if;
  perform 1 from seguranca.uso_ia where escopo = 'global' and dia = p_dia for update;
  update seguranca.uso_ia set tokens = greatest(0, tokens - p_reservado + p_real)
   where dia = p_dia and escopo in ('global', p_usuario::text);
end $$;

-- 4) PERMISSÕES: só o servidor chama. Sem isto, um usuário poderia gastar o
-- limite de outro ou escolher o próprio teto.
revoke all on function public.consumir_limite(text, integer, integer) from public, anon, authenticated;
revoke all on function public.reservar_ia(uuid, integer, integer, bigint, bigint) from public, anon, authenticated;
revoke all on function public.ajustar_ia(uuid, date, integer, integer) from public, anon, authenticated;
revoke all on function seguranca.teto_de_linhas() from public, anon, authenticated;
grant execute on function public.consumir_limite(text, integer, integer) to service_role;
grant execute on function public.reservar_ia(uuid, integer, integer, bigint, bigint) to service_role;
grant execute on function public.ajustar_ia(uuid, date, integer, integer) to service_role;

-- 5) LIMPEZA: agende (no Supabase, pg_cron: ative a extensão antes).
-- select cron.schedule('limpar-limites', '17 * * * *', $c$
--   delete from seguranca.limites where expira_em < now() - interval '1 hour'; $c$);
