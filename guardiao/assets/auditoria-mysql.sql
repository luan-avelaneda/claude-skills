-- Auditoria de MySQL 8+/MariaDB. SOMENTE LEITURA. Rode com um usuário administrador.
-- Contas de sistema internas (mysql.sys etc.) são ignoradas.
select 'ALTA' as severidade, 'Usuário aceita conexão de qualquer lugar' as problema, concat(user, '@', host) as objeto
from mysql.user where host in ('%', '::/0', '0.0.0.0/0.0.0.0') and user not like 'mysql.%'
union all
select 'CRITICA', 'Usuário anônimo', concat("''@", host) from mysql.user where user = ''
union all
-- confirme: o usuário do app não pode aparecer aqui
select 'ALTA', concat('Privilégio administrativo: ', group_concat(privilege_type order by privilege_type separator ', ')), grantee
from information_schema.user_privileges
where privilege_type in ('SUPER', 'FILE', 'PROCESS', 'CREATE USER', 'SHUTDOWN', 'GRANT OPTION', 'SYSTEM_USER')
  and grantee not like "'mysql.%" and grantee not like "'mariadb.sys%"
group by grantee
union all
select 'ALTA', 'secure_file_priv vazio: SQL pode ler e gravar arquivos', 'servidor' from dual where @@global.secure_file_priv = ''
union all
select 'ALTA', 'local_infile ligado', 'servidor' from dual where @@global.local_infile = 1
union all
select 'MEDIA', 'Conexões sem TLS são aceitas', 'servidor' from dual where @@global.require_secure_transport = 0
union all
select 'INFO', 'Escuta em todas as interfaces: confirme o firewall', @@global.bind_address from dual
where coalesce(@@global.bind_address, '*') in ('*', '0.0.0.0', '::', '')
order by field(severidade, 'CRITICA', 'ALTA', 'MEDIA', 'INFO'), objeto;
-- Senha vazia (MySQL e MariaDB guardam em lugares diferentes): revise contas sem plugin de socket.
select user, host, plugin from mysql.user where coalesce(authentication_string, '') = '' and user not like 'mysql.%' and user <> 'mariadb.sys';
