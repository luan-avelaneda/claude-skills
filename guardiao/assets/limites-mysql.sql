-- Limites para MySQL 8+ e MariaDB 10.6+. MODELO: leia, ajuste e salve como migration.
-- Rode com o usuário de migrations (cliente mysql ou ferramenta que aceite DELIMITER).
-- Depois: grant execute on procedure SEU_BANCO.consumir_limite to 'app'@'...'; (idem reservar_cota)
-- O usuário do app não precisa de acesso às tabelas: as procedures rodam como quem as criou.

create table if not exists seg_limites (
  chave varchar(200) character set utf8mb4 collate utf8mb4_bin not null,
  janela bigint not null,
  total int not null,
  expira_em bigint not null,
  primary key (chave, janela),
  key seg_limites_expira (expira_em)
) engine = InnoDB;

create table if not exists seg_cotas (
  escopo varchar(200) character set utf8mb4 collate utf8mb4_bin not null,  -- 'ia:<usuario>:2026-01-31', 'tarefas:<usuario>'
  usado bigint not null default 0,
  primary key (escopo)
) engine = InnoDB;

drop procedure if exists consumir_limite;
drop procedure if exists reservar_cota;
delimiter //
-- p_permitido = 1 pode prosseguir. Um único comando atômico: chamadas simultâneas não furam.
create procedure consumir_limite(in p_chave varchar(200), in p_maximo int, in p_segundos int, out p_permitido tinyint)
sql security definer
begin
  declare v_janela bigint;
  declare v_total int;
  if p_chave is null or coalesce(p_maximo, 0) < 1 or coalesce(p_segundos, 0) < 1 then
    signal sqlstate '45000' set message_text = 'parametros de limite invalidos';
  end if;
  set v_janela = floor(unix_timestamp() / p_segundos) * p_segundos;
  insert into seg_limites (chave, janela, total, expira_em) values (p_chave, v_janela, 1, v_janela + p_segundos)
  on duplicate key update total = last_insert_id(total + 1);
  -- 1 linha afetada = inseriu; senão last_insert_id() traz o novo total desta conexão
  if row_count() = 1 then set v_total = 1; else set v_total = last_insert_id(); end if;
  set p_permitido = v_total <= p_maximo;
end//

-- Soma p_qtd se couber no teto; use p_qtd negativa para devolver.
-- Teto de linhas: chame na MESMA transação do INSERT e desfaça se vier 0.
create procedure reservar_cota(in p_escopo varchar(200), in p_qtd bigint, in p_maximo bigint, out p_permitido tinyint)
sql security definer
begin
  if p_escopo is null or p_qtd is null or p_qtd = 0 or p_maximo is null then
    signal sqlstate '45000' set message_text = 'parametros de cota invalidos';
  end if;
  insert into seg_cotas (escopo, usado) values (p_escopo, 0) on duplicate key update usado = usado;
  update seg_cotas set usado = greatest(0, usado + p_qtd) where escopo = p_escopo and (p_qtd < 0 or usado + p_qtd <= p_maximo);
  set p_permitido = row_count() = 1 or p_qtd < 0;
end//
delimiter ;
-- Limpeza agendada: delete from seg_limites where expira_em < unix_timestamp() - 3600 limit 10000;
