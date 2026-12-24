# Prevenir quedas e sobrecarga

Queda vem de três lugares: ataque, sucesso (muita gente ao mesmo tempo) e erro próprio (deploy, consulta lenta, fornecedor fora). Quase tudo aqui ajuda nos três. Limites por usuário estão em `abuso-limites.md`.

## Encontre o ponto que quebra primeiro
Percorra a ação mais usada: borda → função → banco → serviço externo. Em apps com Supabase/Vercel, costuma ser o banco (conexões ou consulta sem índice), depois o fornecedor de IA ou e-mail.

## Banco
- Serverless usa conexão com **pooler** (no Supabase, modo transação, porta 6543, sem prepared statements se o driver exigir) e pool pequeno por instância; senão um pico esgota as conexões.
- Índice em colunas de filtro, dono e chaves estrangeiras. Veja `pg_stat_statements` e `explain` em ambiente de teste (`explain analyze` executa a consulta).
- `statement_timeout`, `idle_in_transaction_session_timeout`, paginação por cursor, nada de `select *` sem limite.
- Contagem e relatório pesado: pré-calcule ou rode em horário calmo.
- Migration em tabela grande: `create index concurrently`, `lock_timeout` curto, mudança em etapas.

## Aplicação
- **Cache na borda** para tudo que é igual para todos; é o que mais absorve pico e DDoS. Nunca para resposta pessoal.
- **Tempo limite** em toda chamada externa. Repetição só para operação idempotente, poucas vezes, com espera crescente e aleatória; repetição sem limite transforma lentidão em queda.
- **Disjuntor:** após várias falhas do fornecedor, pare de chamar por um tempo e mostre alternativa. O app deve funcionar sem a IA.
- **Fila** para e-mail, PDF, imagem, importação e IA longa, com concorrência máxima, limite de tentativas e lista de falhas.
- Limite de concorrência por usuário em trabalho pesado; botão desabilitado e chave de idempotência contra clique duplo.
- Cuidado com loop no front: `useEffect` que busca sem parar ou polling curto faz seus próprios usuários atacarem o app.
- Webhook: valide, grave, responda rápido e processe depois.

## Rede e borda
CDN/proxy na frente, origem escondida, regra de limite, cache, modo de ataque conhecido **antes** da crise (`plataformas.md`). Limite tamanho de corpo e cabeçalho. Em VPS, tempo limite de conexão lenta no Nginx e limite de CPU/memória por contêiner.

## Quando algo cai
- Interruptores por variável/flag: IA, cadastro, upload, modo somente leitura.
- Página de status ou aviso fora do app principal.
- Voltar o deploy em um clique, testado. Migration que permite a versão anterior continuar funcionando.
- Backup automático **e restauração ensaiada**. Combine com o dono: quanto dado pode perder (RPO) e quanto tempo pode ficar fora (RTO). Storage normalmente não entra no backup do banco.
- Cópia fora da mesma conta, para o caso de a conta ser invadida.

## Medir
Teste de carga só com autorização, em homologação, volume combinado, subida gradual e serviços pagos simulados (k6, por exemplo). Alvo inicial: 3 a 5 vezes o pico real. Acompanhe latência p95, taxa de erro, conexões do banco, custo. Pare ao primeiro sinal de degradação. Nunca use teste de carga para "ver se aguenta DDoS" em produção.

## Resposta honesta
Dá para tornar o app muito mais difícil de derrubar, não impossível. Diga qual é o próximo gargalo e a partir de que volume vale pagar por mais capacidade.
