-- Limites para SQL Server 2017+ e Azure SQL. MODELO: leia, ajuste e salve como migration.
-- Depois: grant execute on dbo.consumir_limite to papel_do_app; (idem reservar_cota)
if object_id('dbo.seg_limites') is null
  create table dbo.seg_limites (
    chave nvarchar(200) not null, janela bigint not null, total int not null, expira_em bigint not null,
    constraint pk_seg_limites primary key (chave, janela));
go
if object_id('dbo.seg_cotas') is null
  create table dbo.seg_cotas (escopo nvarchar(200) not null constraint pk_seg_cotas primary key, usado bigint not null);
go
-- @permitido = 1 pode prosseguir. HOLDLOCK impede que duas primeiras chamadas colidam.
create or alter procedure dbo.consumir_limite @chave nvarchar(200), @maximo int, @segundos int, @permitido bit output
as
begin
  set nocount on;
  if @chave is null or isnull(@maximo, 0) < 1 or isnull(@segundos, 0) < 1 throw 50001, 'parametros de limite invalidos', 1;
  declare @janela bigint = datediff_big(second, '1970-01-01', sysutcdatetime()) / @segundos * @segundos;
  declare @t table (total int);
  merge dbo.seg_limites with (holdlock) as l
  using (select @chave as chave, @janela as janela) as n on l.chave = n.chave and l.janela = n.janela
  when matched then update set total = l.total + 1
  when not matched then insert (chave, janela, total, expira_em) values (@chave, @janela, 1, @janela + @segundos)
  output inserted.total into @t;
  select @permitido = iif(total <= @maximo, 1, 0) from @t;
end
go
-- Soma @qtd se couber no teto; negativa devolve. Teto de linhas: use na mesma transação do INSERT.
create or alter procedure dbo.reservar_cota @escopo nvarchar(200), @qtd bigint, @maximo bigint, @permitido bit output
as
begin
  set nocount on;
  if @escopo is null or isnull(@qtd, 0) = 0 or @maximo is null throw 50002, 'parametros de cota invalidos', 1;
  insert into dbo.seg_cotas (escopo, usado)
  select @escopo, 0 where not exists (select 1 from dbo.seg_cotas with (updlock, holdlock) where escopo = @escopo);
  update dbo.seg_cotas set usado = iif(usado + @qtd < 0, 0, usado + @qtd)
   where escopo = @escopo and (@qtd < 0 or usado + @qtd <= @maximo);
  set @permitido = iif(@@rowcount = 1, 1, 0);
end
go
