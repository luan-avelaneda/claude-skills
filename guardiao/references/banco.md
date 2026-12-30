# Banco: Supabase, Postgres, Firebase

Índice: 1 Por que o banco é a fronteira · 2 GRANT e RLS · 3 Policies · 4 Colunas · 5 Funções e views · 6 Storage e Realtime · 7 Limites · 8 Chaves · 9 Testar · 10 Postgres sem Supabase · 11 Firebase

## 1. O banco é a fronteira
No Supabase, a URL e a chave publicável estão no navegador, e isso é normal. Com elas qualquer pessoa chama `https://<projeto>.supabase.co` direto, **sem passar pelo site, pela Vercel, pelo Cloudflare ou pelas validações do formulário**. O que não estiver garantido no banco não está garantido.

## 2. GRANT e RLS são duas travas
GRANT decide se o papel pode tocar a tabela; RLS decide quais linhas. Desde 30/05/2026 projetos novos não expõem tabelas novas automaticamente, então o erro comum passou a ser a IA "consertar" o `permission denied` com `grant all ... to anon`. Conceda só o necessário:

```sql
alter table public.pedidos enable row level security;
revoke all on public.pedidos from anon, authenticated;
grant select, insert, delete on public.pedidos to authenticated;
grant update (observacao, endereco) on public.pedidos to authenticated;
```
Tabela só do servidor: RLS ligada, sem policy e sem GRANT.

## 3. Policies
```sql
create policy "le os proprios" on public.pedidos for select to authenticated
  using ((select auth.uid()) = user_id);
create policy "cria para si" on public.pedidos for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy "edita os proprios" on public.pedidos for update to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
```
- `using` filtra a linha existente; `with check` valida a nova. Informe os dois no UPDATE: a intenção fica explícita e ninguém transfere a linha a outro dono.
- `using (true)` só em SELECT de conteúdo público. `auth.uid() is not null` ou `auth.role() = 'authenticated'` significa "qualquer cadastrado vê tudo": raramente é o desejado.
- Policies permissivas se somam com OU. Uma ampla anula todas as restritas. Para exigir algo sempre, use `as restrictive`.
- Papel e plano: tabela sem escrita do usuário ou `app_metadata`. **Nunca `user_metadata`**, que o próprio usuário edita.
- Multiempresa: verifique vínculo na tabela de membros, via função `security definer` em schema privado (evita recursão da policy). Não confie em `empresa_id` vindo do cliente.
- `(select auth.uid())` e índice na coluna evitam lentidão, que também é um vetor de queda.

## 4. Colunas
RLS não restringe colunas. Se o usuário edita a própria linha em `perfis`, edita também `papel`, `plano`, `creditos`. Use `grant update (colunas)` como acima, ou separe o que é sensível em outra tabela. Leitura idem: não deixe CPF ou telefone numa tabela de perfis públicos. No GRANT de INSERT, cuide das mesmas colunas.

Preço, total e status de pagamento são calculados pelo servidor ou por função no banco, nunca aceitos do cliente.

## 5. Funções e views
- `security definer` ignora RLS e, por padrão, todos podem executar. Só use quando precisar; então `set search_path = ''`, nomes com schema, checagem de `auth.uid()` dentro dela, `revoke execute ... from public, anon, authenticated` e grant só para quem precisa.
- View: `with (security_invoker = on)`; sem isso ela ignora a RLS. View materializada não tem RLS: não exponha.
- SQL dinâmico: `format('%I', coluna)` e `using`; nunca concatenação.

## 6. Storage e Realtime
- Bucket público ignora as policies na leitura. Documentos, notas, fotos de pessoas: privado + `createSignedUrl` de poucos minutos, gerada **após** checar o dono.
- Policies em `storage.objects` por `bucket_id` e pasta do dono: `(storage.foldername(name))[1] = (select auth.uid())::text`. Limite tamanho e tipos MIME no bucket.
- Realtime Postgres Changes respeita RLS; Broadcast e Presence só são restritos com canais privados e policies em `realtime.messages`.

## 7. Limites contra enchente
Aplique `assets/limites.sql`: teto de linhas por usuário por trigger, limite de chamadas e orçamento de IA. Complete com:
```sql
alter table public.tarefas add constraint titulo_tam check (char_length(titulo) between 1 and 200);
alter role authenticated set statement_timeout = '8s';   -- confira o valor atual antes
```
Defina também `Max rows` da Data API, paginação obrigatória, `unique` contra duplicatas (inclusive ID de evento de webhook) e tamanho de JSON. Se já houver linhas que violam o CHECK, crie com `not valid` e valide depois.
Escrita anônima (formulário de contato) não deve ir direto ao banco: passe por rota com captcha e limite.

### Mudar o banco sem derrubar o app
Por alguns minutos o código velho e o novo rodam juntos. Renomear ou apagar coluna de uma vez quebra um deles. Faça em três publicações:
1. **Expandir:** crie a coluna nova, opcional. O código velho continua funcionando.
2. **Migrar:** o código grava nas duas e lê da nova; copie os dados antigos em lotes, em migration separada da que muda a estrutura.
3. **Contrair:** dias depois, sem ninguém usando a antiga e com backup, apague.

- Comece com `set lock_timeout = '5s';`: sem isso, um `alter table` esperando a vez trava todas as consultas atrás dele. Se falhar, repita fora do pico.
- Índice em tabela grande: `create index concurrently` (não roda dentro de transação).
- Regra em tabela cheia: `add constraint ... not valid` e depois `validate constraint`.
- Ensaie numa cópia com volume parecido. Migration que levou 1 segundo em 100 linhas pode levar uma hora em 10 milhões.

## 8. Chaves
| Chave | Onde |
|---|---|
| `sb_publishable_...` ou `anon` | Navegador, ok **se** a RLS estiver certa |
| `sb_secret_...` ou `service_role` | Só servidor. Ignora toda a RLS |

As chaves legadas `anon`/`service_role` estão em descontinuação (as páginas oficiais citam fim de 2026 e começo de 2027): recomende migrar, o que também permite revogar uma chave sem trocar o segredo JWT. Rota de servidor que usa a chave secreta precisa filtrar pelo usuário no código, porque a RLS não ajuda ali. Prefira o cliente com a sessão do usuário.

## 9. Testar de verdade
Em banco local ou de teste, simule os papéis:
```sql
begin;
set local role authenticated;
select set_config('request.jwt.claims', '{"sub":"<uuid do usuario B>","role":"authenticated"}', true);
select count(*) from public.pedidos where user_id = '<uuid do usuario A>';  -- 0
update public.pedidos set observacao = 'x' where user_id = '<uuid do usuario A>';  -- UPDATE 0
rollback;
```
Repita com `anon`. Rodar como `postgres` ou no SQL Editor não testa nada, porque ignora a RLS.

**Postura do banco no ar:** rode `assets/auditoria.sql` (só leitura) a cada deploy que mexe em banco, não só na primeira auditoria. Ela mostra o que o scanner não vê: tabela aberta sem RLS (ler **ou gravar**), policy liberada, função privilegiada e bucket público. Cada linha pede conserto ou justificativa.

## 10. Postgres sem Supabase
Papel do app sem superusuário e diferente do papel de migrations; banco sem IP público ou com lista de IPs; TLS com verificação; pool e `statement_timeout`; backup com restauração já testada. Papel dono da tabela ignora RLS, salvo `force row level security`.

## 11. Firebase
Rules negam por padrão; `request.auth.uid == resource.data.uid` para ler e `request.resource.data` para validar campos na escrita. Regras de lista precisam casar com a consulta. Papéis em custom claims. App Check ajuda contra bots, mas não substitui as Rules. A `apiKey` web é pública por projeto, mas restrinja-a por domínio e API.
