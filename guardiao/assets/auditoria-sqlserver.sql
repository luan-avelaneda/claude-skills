-- Auditoria de SQL Server. SOMENTE LEITURA. Rode no banco do app, com login administrador.
-- No Azure SQL Database, partes de nível de servidor podem não existir: rode bloco a bloco.
select 'ALTA' as severidade, 'Login no papel sysadmin (o do app não pode estar aqui)' as problema, m.name collate database_default as objeto
from sys.server_role_members r join sys.server_principals p on p.principal_id = r.role_principal_id
join sys.server_principals m on m.principal_id = r.member_principal_id
where p.name = 'sysadmin' and m.name not like 'NT %' and m.name not like '##%'
union all
select 'MEDIA', 'Login sa habilitado: desabilite ou renomeie', name collate database_default from sys.sql_logins where sid = 0x01 and is_disabled = 0
union all
select 'ALTA', 'Login SQL sem política de senha', name collate database_default from sys.sql_logins where is_policy_checked = 0 and is_disabled = 0 and name not like '##%'
union all
select 'ALTA', 'Recurso perigoso ligado', name collate database_default from sys.configurations
where name in ('xp_cmdshell', 'Ole Automation Procedures', 'Ad Hoc Distributed Queries', 'clr enabled') and value_in_use = 1
union all
select 'ALTA', 'Banco TRUSTWORTHY: facilita virar sysadmin', name collate database_default from sys.databases where is_trustworthy_on = 1 and name <> 'msdb';

select 'ALTA' as severidade, 'Usuário dono do banco (o do app não deveria)' as problema, m.name collate database_default as objeto
from sys.database_role_members r join sys.database_principals p on p.principal_id = r.role_principal_id
join sys.database_principals m on m.principal_id = r.member_principal_id
where p.name = 'db_owner' and m.name <> 'dbo'
union all
select 'ALTA', 'Permissão para public/guest: ' + d.permission_name collate database_default,
       coalesce(object_name(d.major_id) collate database_default, d.class_desc collate database_default)
from sys.database_permissions d join sys.database_principals p on p.principal_id = d.grantee_principal_id
where p.name in ('public', 'guest') and d.state in ('G', 'W') and d.major_id >= 0
  and not (d.class = 0 and d.permission_name like 'VIEW ANY COLUMN%')
  and (d.class <> 1 or exists (select 1 from sys.objects o where o.object_id = d.major_id and o.is_ms_shipped = 0));
