-- Limites para SQLite, Cloudflare D1 e Turso/libSQL. Execute as consultas com parâmetros, no servidor.
create table if not exists seg_limites (
  chave text not null, janela integer not null, total integer not null, primary key (chave, janela)) without rowid;
create table if not exists seg_cotas (escopo text primary key, usado integer not null default 0) without rowid;

-- LIMITE: ?1 chave, ?2 segundos, ?3 máximo. Voltou linha = permitido; não voltou = negado.
-- insert into seg_limites (chave, janela, total) values (?1, unixepoch() / ?2 * ?2, 1)
-- on conflict (chave, janela) do update set total = total + 1 where total < ?3 returning total;

-- COTA: ?1 escopo, ?2 quantidade, ?3 máximo (recuse antes, no código, se quantidade > máximo).
-- insert into seg_cotas (escopo, usado) values (?1, ?2)
-- on conflict (escopo) do update set usado = usado + ?2 where usado + ?2 <= ?3 returning usado;

-- LIMPEZA: delete from seg_limites where janela < unixepoch() - 86400;
