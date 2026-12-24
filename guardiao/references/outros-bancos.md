# Outros bancos

Índice: 1 Princípios · 2 Tabela por banco · 3 MySQL/MariaDB · 4 SQL Server/Azure SQL · 5 SQLite/D1/Turso · 6 MongoDB · 7 Redis · 8 DynamoDB, Convex, Appwrite, PocketBase · 9 Elasticsearch, vetoriais · 10 ORMs · 11 Limites

Supabase, Postgres e Firebase estão em `banco.md`. Banco fora desta lista: aplique a seção 1 e confira a documentação oficial.

## 1. O que vale para todos
1. **Quem consegue conectar?** Sem porta na internet; só o app, por rede privada, túnel ou lista de IPs. Não use banco com IP público e senha como única barreira.
2. **Quem é o app lá dentro?** Usuário próprio, só com ler/gravar nas tabelas dele. Migrations usam outro.
3. **TLS com certificado verificado.** "Criptografado sem verificar" aceita impostor.
4. **Onde fica a autorização?** Sem RLS, ela depende de **toda** consulta filtrar pelo dono. Centralize numa camada de repositório que receba o usuário e teste com dois usuários.
5. Parâmetros em toda consulta; tempo máximo; paginação; tamanho máximo.
6. Backup automático, criptografado, fora da mesma conta e com restauração ensaiada.
7. Versão com suporte e correções em dia. Painel (phpMyAdmin, Adminer, mongo-express, Redis Insight) nunca aberto na internet.

## 2. Diferenças
| Banco | Regra por linha no banco | Auditoria | Limites |
|---|---|---|---|
| Postgres, Neon, RDS, CockroachDB* | Sim (RLS) | `assets/auditoria.sql`* | `assets/limites.sql`* |
| MySQL, MariaDB, PlanetScale* | Não; só GRANT e views | `assets/auditoria-mysql.sql` | `assets/limites-mysql.sql`* |
| SQL Server, Azure SQL | Sim (`SECURITY POLICY`) | `assets/auditoria-sqlserver.sql` | `assets/limites-sqlserver.sql` |
| SQLite, D1, Turso | Não | código | `assets/limites-sqlite.sql` |
| MongoDB | Não, no app | seção 6 | `assets/limites-mongo.js` |
| Redis, Valkey, Upstash | ACL por prefixo | seção 7 | `assets/limites-redis.lua` |

\* Teste antes: compatíveis podem não aceitar tudo (por exemplo, procedures no PlanetScale). O `auditoria.sql` procura os papéis `anon` e `authenticated` do Supabase; em outro Postgres, troque-os pelo papel do app. No Neon com Data API, valem as mesmas regras de RLS do Supabase.

## 3. MySQL / MariaDB
```sql
create user 'app'@'10.0.0.%' identified by '<gerada>' require ssl;
grant select, insert, update, delete on loja.* to 'app'@'10.0.0.%';
```
- Sem `'app'@'%'`, sem `FILE`, `SUPER`, `GRANT OPTION`. `local_infile = 0`, `secure_file_priv` definido, `bind-address` interno.
- Drivers: `multipleStatements: false`. No `mysql2`, prefira `execute()`; em `query()`, passar objeto do usuário como valor pode mudar a condição, então valide que é texto/número. PHP: PDO com `ATTR_EMULATE_PREPARES => false`.
- `sql_mode` estrito, senão textos são cortados em silêncio. A comparação padrão ignora maiúsculas/acentos: em token, use coluna binária.
- `max_user_connections`, `max_execution_time` para SELECT.

## 4. SQL Server / Azure SQL
- App sem `sysadmin`/`db_owner`; `sa` desabilitado; `xp_cmdshell` desligado. No Azure, prefira Managed Identity e endpoint privado; a opção "permitir serviços do Azure" abre para clientes de terceiros.
- `Encrypt=True; TrustServerCertificate=False`.
- SQL dinâmico: `sp_executesql` com parâmetros e `QUOTENAME()`.
- RLS: função inline + `create security policy` com predicado **FILTER** (ler) **e BLOCK** (gravar), usando `SESSION_CONTEXT` definido com `@read_only = 1` a cada conexão retirada do pool.

## 5. SQLite, Cloudflare D1, Turso
- Não existe usuário nem senha no arquivo: quem lê o arquivo lê tudo. Fora da pasta pública, permissão 600, fora do git, disco criptografado. Em app mobile/desktop, considere o conteúdo legível pelo dono do aparelho.
- **D1:** só o Worker acessa pelo binding, então a segurança é o código do Worker. Use `prepare().bind()`, nunca `exec()` com texto do usuário. Cobrança por linhas lidas: índice e paginação evitam conta alta. Token de API da Cloudflare com escopo mínimo.
- **Turso:** token só no servidor; se o cliente precisar, somente leitura, por banco e com validade.
- Ative `pragma foreign_keys = on`, `journal_mode = wal`, `busy_timeout`.

## 6. MongoDB
- Autenticação ligada, `bindIp` interno, TLS. Atlas: nada de `0.0.0.0/0` na lista de acesso; use Private Endpoint ou IP fixo. Usuário com `readWrite` só no banco do app.
- **Injeção de operador:** `{ email, senha: { "$ne": null } }` passa se o corpo entrar direto. Valide com esquema que exige string; no Mongoose, `strictQuery` e `sanitizeFilter`. Sem `$where`/`mapReduce`; `$regex` do usuário deve ser escapado.
- Dono sempre no filtro: `findOne({ _id, usuarioId })`. `ObjectId` é parcialmente previsível.
- `$jsonSchema` no banco, `maxTimeMS`, `limit`.
- Versão: a falha MongoBleed (CVE-2025-14847) vaza memória **sem login** e foi explorada; correções a partir de 8.2.3, 8.0.17, 7.0.28, 6.0.27, 5.0.32 e 4.4.30.

## 7. Redis / Valkey / Upstash
- Nunca na internet; `protected-mode yes`, senha e usuário ACL com prefixo e sem comandos administrativos: `ACL SETUSER app on >SENHA ~app:* +@read +@write +@scripting -@dangerous`. Versão corrigida, pois houve execução remota via Lua (CVE-2025-49844).
- Upstash: token REST só no servidor.
- Inclua usuário/empresa na chave do cache; confundir chaves entrega a página de um a outro. Não monte chave nem script Lua com texto livre.
- Defina `maxmemory`. Limites e sessões não devem dividir instância com cache que descarta chaves: descartar um contador zera o limite.

## 8. Outros backends
- **DynamoDB:** IAM mínimo; condição `dynamodb:LeadingKeys` quando o cliente acessa direto; `ConditionExpression` para dono e concorrência; evite `Scan`; teto de capacidade.
- **Convex:** toda `query`/`mutation`/`action` pública é um endpoint. Verifique `ctx.auth.getUserIdentity()`, declare `args`, use funções `internal*` para o que não é público.
- **Appwrite:** permissões por documento, nada de `any` em escrita, chave de API só no servidor.
- **PocketBase:** regra vazia (`""`) libera para todos; bloqueado é `null`. Restrinja o painel `/_/`.

## 9. Busca e vetoriais
Elasticsearch/OpenSearch com segurança ligada e sem porta pública. Elastic, Meilisearch, Typesense, Algolia: no navegador, só chave de busca com **filtro de usuário embutido e assinado** pelo servidor. Pinecone, Qdrant, Weaviate: separe por namespace/tenant definido no servidor.

## 10. ORMs
Escapes perigosos: Prisma `$queryRawUnsafe`; Drizzle `sql.raw`; Sequelize `literal` e `query` sem `replacements`; TypeORM `where("x = " + v)`; Knex `raw` concatenado; SQLAlchemy `text(f"...")`; Django `extra`/`raw` formatado; Laravel `DB::raw`/`whereRaw` concatenado; EF `FromSqlRaw` com interpolação. Também: `synchronize: true` ou migração automática em produção, e `create(req.body)` sem lista de campos (`$fillable`, DTO).

## 11. Limites com qualquer banco
O padrão é o mesmo: **um único comando que soma só se couber** e a verificação de quantas linhas mudou. "Contar e depois inserir" falha com chamadas simultâneas.
```sql
update cotas set usado = usado + :qtd where escopo = :escopo and usado + :qtd <= :maximo;  -- 0 linhas = negado
```
- **Teto de registros:** some 1 na mesma transação do INSERT e devolva no DELETE. Em base existente, inicialize o contador com a contagem atual.
- **IA:** reserve `ia:<usuario>:<dia>` e `ia:global:<dia>`; se a segunda negar, devolva a primeira. São as funções `reservar`/`ajustar` de `assets/guarda-ia.ts`.
- **Transações com desfazimento:** se a reserva fizer parte de uma transação que volta atrás, a reserva some junto. Limite de tentativas (login, IA) deve ser gravado fora dela.
