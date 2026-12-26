#!/usr/bin/env bash
# Testa auditoria.sql, limites.sql e pagamentos.sql num Postgres DESCARTÁVEL local (precisa dos binários do servidor).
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

q -f "$D/pagamentos.sql"; q -f "$D/pagamentos.sql" 2>/dev/null   # pode rodar duas vezes
R="$(q -f "$D/auditoria.sql")"
confere "pagamentos não ficam expostos" "$(tem 'pagamento')" nao
confere "anon não confirma pagamento" "$(q -c "set role anon; select confirmar_pagamento('mp','e','1',gen_random_uuid(),1,'BRL')" 2>&1 | grep -c 'permission denied')" 1
confere "usuário logado não estorna direto" "$(q -c "set role authenticated; select registrar_estorno('mp','1',1)" 2>&1 | grep -c 'permission denied')" 1
confere "nenhuma coluna de cartão ou senha" "$(q -c "select count(*) from information_schema.columns where table_schema='pagamentos' and column_name ~ 'cart|card|cvv|cvc|senha'")" 0
q -c "insert into pagamentos.produtos(id,nome,preco_centavos) values ('curso','Curso',10000),('pre','Pré-venda',5000);
update pagamentos.produtos set disponivel_em=now()+interval '20 days' where id='pre';
insert into pagamentos.cupons values ('DEZ',10,3,0,null),('VELHO',10,3,0,now()-interval '1 day');"
novo() { q -c "set role service_role; select criar_pedido('$1','$2',$3)->>'pedido'"; }
paga() { q -c "set role service_role; select confirmar_pagamento('mp','$1','$2','$3',$4,'BRL')"; }
estorna() { q -c "set role service_role; select solicitar_estorno('$1','$2')->>'$3'"; }

for i in $(seq 1 10); do q -c "select criar_pedido('$U','curso','dez')->>'ok'" & done | sort | uniq -c | tr -s ' \n' ' ' >"$D/r"
confere "cupom: 10 cliques da mesma pessoa, vale 1" "$(cat "$D/r")" " 9 false 1 true "
for i in $(seq 1 10); do q -c "select criar_pedido(gen_random_uuid(),'curso','DEZ')->>'ok'" & done | sort | uniq -c | tr -s ' \n' ' ' >"$D/r"
confere "cupom: 10 pessoas, restam 2 usos" "$(cat "$D/r")" " 8 false 2 true "
confere "cupom vencido" "$(q -c "select criar_pedido('$U','curso','VELHO')->>'motivo'")" cupom
confere "desconto calculado no banco" "$(q -c "select distinct valor_centavos from pagamentos.pedidos where cupom='DEZ'")" 9000
q -c "update pagamentos.pedidos set criado_em=now()-interval '5 days'"
confere "abandonados expiram" "$(q -c 'select expirar_pedidos(72)')" 3
confere "cupom devolvido" "$(q -c "select usos from pagamentos.cupons where codigo='DEZ'")" 0

P="$(novo $U curso null)"
confere "sem pagar não acessa" "$(q -c "select tem_acesso('$U','curso')")" f
confere "valor menor não libera" "$(paga e0 100 "$P" 1)" divergente
confere "divergência vira alerta" "$(q -c "select count(*) from pagamentos.alertas where tipo='pagamento_divergente'")" 1
for i in $(seq 1 10); do paga e1 101 "$P" 10000 & done | sort | uniq -c | tr -s ' \n' ' ' >"$D/r"
confere "mesmo webhook 10 vezes ao mesmo tempo" "$(cat "$D/r")" " 1 confirmado 9 repetido "
confere "segundo pagamento do mesmo pedido" "$(paga e2 102 "$P" 10000)" duplicado
P2="$(novo $W curso null)"
confere "pagamento de um pedido não serve para outro" "$(paga e3 101 "$P2" 10000)" divergente
confere "pago acessa" "$(q -c "select tem_acesso('$U','curso')")" t
confere "outro usuário não acessa" "$(q -c "select tem_acesso('$W','curso')")" f

confere "outro usuário não pede estorno" "$(estorna $W "$P" motivo)" pedido
dias() { q -c "update pagamentos.pedidos set liberado_em=now()-interval '$1 days' where id='$P'"; }
dias 8; confere "dia 8: fora do prazo" "$(estorna $U "$P" motivo)" prazo
dias 7; for i in $(seq 1 10); do estorna $U "$P" estorno & done | sort -u | wc -l >"$D/r"
confere "dia 7, 10 cliques: um estorno só" "$(tr -d ' ' <"$D/r")" 1
confere "valor integral" "$(estorna $U "$P" valor_centavos)" 10000
confere "pedir estorno corta o acesso" "$(q -c "select tem_acesso('$U','curso')")" f
confere "webhook de estorno" "$(q -c "select registrar_estorno('mp','101',10000)")" estornado
confere "webhook de estorno repetido" "$(q -c "select registrar_estorno('mp','101',10000); select estornado_centavos from pagamentos.pedidos where id='$P'" | tail -1)" 10000
confere "aprovação atrasada não reabre" "$(paga e9 101 "$P" 10000; q -c "select tem_acesso('$U','curso')")" "repetido
f"

paga f1 201 "$P2" 10000 >/dev/null
confere "estorno parcial mantém acesso" "$(q -c "select registrar_estorno('mp','201',3000)")" pago
confere "resto devolvido no prazo" "$(estorna $W "$P2" valor_centavos)" 7000
confere "contestação encerra" "$(q -c "select registrar_estorno('mp','201',3000,true)")" contestado
confere "estorno antes da confirmação pede reenvio" "$(q -c "select registrar_estorno('mp','999',1)")" desconhecido

P3="$(novo $U pre null)"; paga g1 301 "$P3" 5000 >/dev/null
confere "pré-venda ainda fechada" "$(q -c "select tem_acesso('$U','pre')")" f
confere "pré-venda: prazo não começou" "$(estorna $U "$P3" ok)" true
P4="$(novo $W curso null)"; q -c "update pagamentos.pedidos set status='expirado' where id='$P4'"
confere "pagou boleto depois de expirar: libera" "$(paga h1 401 "$P4" 10000)" confirmado
echo "Tudo certo."
