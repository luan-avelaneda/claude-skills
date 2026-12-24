-- Auditoria de Postgres/Supabase. SOMENTE LEITURA: consulta apenas o catálogo,
-- não lê dados de usuários. Rode no SQL Editor ou com psql e analise cada linha.
-- Ajuste a lista de schemas expostos se o projeto expõe outros além de public.

with expostos as (select oid, nspname from pg_namespace where nspname in ('public', 'graphql_public')),
papeis as (select rolname from pg_roles where rolname in ('anon', 'authenticated')),
rel as (
  select c.oid, c.relkind, c.relrowsecurity, c.reloptions, format('%I.%I', e.nspname, c.relname) as nome
  from pg_class c join expostos e on e.oid = c.relnamespace
  where c.relkind in ('r', 'p', 'v', 'm', 'f')
    -- objetos de extensões não são do projeto
    and not exists (select 1 from pg_depend d where d.objid = c.oid and d.classid = 'pg_class'::regclass and d.deptype = 'e')
),
acesso as (
  select r.*, p.rolname,
         array_remove(array[
           -- has_any_column_privilege também enxerga GRANT por coluna
           case when has_any_column_privilege(p.rolname, r.oid, 'SELECT') then 'SELECT' end,
           case when has_any_column_privilege(p.rolname, r.oid, 'INSERT') then 'INSERT' end,
           case when has_any_column_privilege(p.rolname, r.oid, 'UPDATE') then 'UPDATE' end,
           case when has_table_privilege(p.rolname, r.oid, 'DELETE') then 'DELETE' end,
           case when has_table_privilege(p.rolname, r.oid, 'TRUNCATE') then 'TRUNCATE' end], null) as privs
  from rel r cross join papeis p
),
pol as (
  select p.*, format('%I.%I', schemaname, tablename) as nome from pg_policies p
  where schemaname in (select nspname from expostos) or schemaname = 'storage'
),
fn as (
  select p.oid, p.prosecdef, p.proconfig, format('%I.%I(%s)', e.nspname, p.proname, pg_get_function_identity_arguments(p.oid)) as nome,
         p.prorettype
  from pg_proc p join expostos e on e.oid = p.pronamespace
  where not exists (select 1 from pg_depend d where d.objid = p.oid and d.classid = 'pg_proc'::regclass and d.deptype = 'e')
),
achados(ordem, severidade, problema, objeto, detalhe) as (
  select 1, 'CRITICA', 'Tabela acessível sem RLS', nome, rolname || ': ' || array_to_string(privs, ', ')
  from acesso where relkind in ('r', 'p') and not relrowsecurity and cardinality(privs) > 0
  union all
  select 3, 'MEDIA', 'Tabela sem RLS (hoje sem GRANT para a API)', r.nome, 'Um GRANT futuro a exporia'
  from rel r where relkind in ('r', 'p') and not relrowsecurity
    and not exists (select 1 from acesso a where a.oid = r.oid and cardinality(a.privs) > 0)
  union all
  select 2, 'ALTA', 'View ignora a RLS das tabelas', nome, rolname || ' pode ler; use security_invoker = on'
  from acesso where relkind = 'v' and 'SELECT' = any (privs)
    and not exists (select 1 from unnest(coalesce(reloptions, '{}')) o where o ~* '^security_invoker=(on|true|1|yes)$')
  union all
  select 2, 'ALTA', 'View materializada/tabela externa exposta (não suporta RLS)', nome, rolname
  from acesso where relkind in ('m', 'f') and 'SELECT' = any (privs)
  union all
  select 1, 'CRITICA', 'Policy permite ESCRITA sem condição', nome, policyname || ' (' || cmd || ') para ' || array_to_string(roles, ', ')
  from pol where permissive = 'PERMISSIVE' and cmd <> 'SELECT' and roles && array['anon', 'authenticated', 'public']::name[]
    and case when cmd = 'INSERT' then with_check = 'true'
             else qual = 'true' or with_check = 'true' end
  union all
  select 4, 'CONFIRMAR', 'Policy permite LEITURA por todos', nome, policyname || ' para ' || array_to_string(roles, ', ')
  from pol where permissive = 'PERMISSIVE' and cmd in ('SELECT') and qual = 'true' and roles && array['anon', 'authenticated', 'public']::name[]
  union all
  select 1, 'CRITICA', 'Policy confia em user_metadata (editável pelo usuário)', nome, policyname
  from pol where coalesce(qual, '') || coalesce(with_check, '') ~* 'user_metadata|user_meta_data'
  union all
  select 2, 'ALTA', 'Função SECURITY DEFINER chamável pela API', f.nome, p.rolname || ': confirme se ela checa auth.uid()'
  from fn f cross join papeis p
  where f.prosecdef and f.prorettype not in ('trigger'::regtype, 'event_trigger'::regtype)
    and has_function_privilege(p.rolname, f.oid, 'EXECUTE')
  union all
  select 3, 'MEDIA', 'Função SECURITY DEFINER sem search_path fixo', nome, 'Acrescente: set search_path = '''''
  from fn where prosecdef and not exists (select 1 from unnest(coalesce(proconfig, '{}')) c where c like 'search_path=%')
  union all
  -- autopromoção: a RLS filtra linhas, não colunas
  select 2, 'ALTA', 'Usuário pode alterar coluna sensível', a.nome || '.' || quote_ident(at.attname),
         a.rolname || ' tem UPDATE; confirme se uma policy alcança a própria linha'
  from acesso a join pg_attribute at on at.attrelid = a.oid and at.attnum > 0 and not at.attisdropped
  where a.relkind in ('r', 'p')
    and at.attname ~* '^(role|roles|papel|perfil|cargo|is_?admin|admin|plan|plano|tier|credits?|creditos?|saldo|balance|preco|price|valor|total|status|pago|paid|verified|verificado|tenant_id|org_id|empresa_id|user_id|usuario_id)$'
    and has_column_privilege(a.rolname, a.oid, at.attnum, 'UPDATE')
    and (not a.relrowsecurity or exists (select 1 from pol where pol.nome = a.nome and pol.cmd in ('UPDATE', 'ALL')))
  union all
  select 5, 'INFO', 'RLS ligada sem policy (ninguém acessa pela API)', r.nome, 'Correto se só o servidor usa'
  from rel r where relkind in ('r', 'p') and relrowsecurity and not exists (select 1 from pol where pol.nome = r.nome)
)
select severidade, problema, objeto, detalhe from achados order by ordem, problema, objeto, detalhe;

-- Buckets públicos: qualquer pessoa com o link lê o arquivo, mesmo com policies.
-- (Só Supabase; em outro Postgres esta consulta dá erro e pode ser ignorada.)
select id as bucket, public as publico, file_size_limit, allowed_mime_types
from storage.buckets order by public desc, id;
