#!/usr/bin/env bash
# Testa auditoria.sql e limites.sql num Postgres DESCARTÁVEL local (precisa dos binários do servidor).
# Cria e apaga o próprio cluster temporário; não toca em nenhum outro banco.
set -euo pipefail
A="$(cd "$(dirname "$0")/../assets" && pwd)"
BIN="${PGBIN:-$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | tail -1)}"
D="$(mktemp -d)"; chmod 755 "$D"; cp "$A"/*.sql "$D"; chmod 644 "$D"/*.sql
como() { if [ "$(id -u)" = 0 ]; then runuser -u postgres -- "$@"; else "$@"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$D"
trap 'como "$BIN/pg_ctl" -D "$D/db" -m immediate stop >/dev/null 2>&1 || true; rm -rf "$D"' EXIT
como "$BIN/initdb" -D "$D/db" -U postgres -A trust >/dev/null
como "$BIN/pg_ctl" -D "$D/db" -o "-c listen_addresses='' -k $D" -w -l "$D/log" start >/dev/null
q() { como psql -h "$D" -U postgres -v ON_ERROR_STOP=1 -qAtX "$@"; }
confere() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "ERRO $1: esperado [$3], veio [$2]"; exit 1; fi; }

q <<'SQL'
create role anon; create role authenticated; create role service_role bypassrls;
grant usage on schema public to anon, authenticated, service_role;
create schema storage; create table storage.buckets (id text, public bool, file_size_limit bigint, allowed_mime_types text[]);
create table aberta (id int); grant select on aberta to anon;
create table fechada (id int, user_id uuid); alter table fechada enable row level security;
create table perfis (id uuid, papel text, nome text); alter table perfis enable row level security;
create policy meu on perfis for update to authenticated using (id is not null);
grant update on perfis to authenticated;
create table correta (id uuid, papel text, nome text); alter table correta enable row level security;
create policy meu on correta for update to authenticated using (id is not null);
grant update (nome) on correta to authenticated;
create policy tudo on perfis for insert with check (true);
create policy meta on perfis for select using (current_setting('x', true) = 'user_metadata');
create view v_ruim as select * from perfis; grant select on v_ruim to anon;
create view v_boa with (security_invoker = on) as select * from perfis; grant select on v_boa to anon;
create function perigosa() returns int language sql security definer as 'select 1';
SQL
R="$(q -f "$D/auditoria.sql")"
tem() { grep -qF "$1" <<<"$R" && echo sim || echo nao; }
confere "tabela sem RLS" "$(tem 'Tabela acessível sem RLS|public.aberta')" sim
confere "view sem invoker" "$(tem '|public.v_ruim|')" sim
confere "view correta sem ruído" "$(tem '|public.v_boa|')" nao
confere "escrita livre" "$(tem 'ESCRITA sem condição|public.perfis')" sim
confere "user_metadata" "$(tem 'user_metadata (editável pelo usuário)|public.perfis')" sim
confere "definer exposta" "$(tem 'chamável pela API|public.perigosa()')" sim
confere "autopromoção" "$(tem 'public.perfis.papel')" sim
confere "GRANT por coluna sem ruído" "$(tem 'public.correta.papel')" nao

q -f "$D/limites.sql"; q -f "$D/limites.sql" 2>/dev/null   # pode rodar duas vezes
R="$(q -f "$D/auditoria.sql")"
confere "limites não ficam expostos" "$(tem 'consumir_limite')" nao
confere "anon não chama o limite" "$(q -c 'set role anon; select consumir_limite($$a$$,1,60)' 2>&1 | grep -c 'permission denied')" 1
confere "service_role chama" "$(q -c 'set role service_role; select consumir_limite($$a$$,1,60)')" t

for i in $(seq 1 40); do q -c "select consumir_limite('c', 10, 86400)" & done | sort | uniq -c | tr -s ' \n' ' ' >"$D/r"
confere "40 chamadas simultâneas, limite 10" "$(cat "$D/r")" " 30 f 10 t "

q -c "create table tarefas (id serial, user_id uuid, t text); create index on tarefas(user_id);
create trigger teto before insert or update of user_id on tarefas for each row execute function seguranca.teto_de_linhas('user_id','5');"
U=11111111-1111-1111-1111-111111111111; W=22222222-2222-2222-2222-222222222222
for i in $(seq 1 20); do q -c "insert into tarefas(user_id) values ('$U')" 2>/dev/null & done; wait
confere "20 inserções simultâneas, teto 5" "$(q -c 'select count(*) from tarefas')" 5
confere "inserção em lote" "$(q -c "insert into tarefas(user_id) select '$W' from generate_series(1,6)" 2>&1 | grep -c 'limite de registros')" 1
q -c "insert into tarefas(user_id) values ('$W')"
confere "editar no teto funciona" "$(q -c "update tarefas set t='x', user_id=user_id where user_id='$U' returning 1" | wc -l)" 5
confere "transferir linha não fura o teto" "$(q -c "update tarefas set user_id='$U' where user_id='$W'" 2>&1 | grep -c 'limite de registros')" 1

for i in $(seq 1 20); do q -c "select reservar_ia('$U',100,100,1000,100000)->>'permitido'" & done | sort | uniq -c | tr -s ' \n' ' ' >"$D/r"
confere "IA: 20 reservas de 100, teto 1000" "$(cat "$D/r")" " 10 false 10 true "
confere "IA: teto global" "$(q -c "select reservar_ia('$W',100,100,1000,1050)->>'motivo'")" global
q -c "select ajustar_ia('$U',(now() at time zone 'utc')::date,100,20)" >/dev/null
confere "IA: ajuste" "$(q -c "select tokens from seguranca.uso_ia where escopo='$U'")" 920
echo "Tudo certo."
