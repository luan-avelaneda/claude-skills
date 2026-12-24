# Planejar: segurança antes do código

Objetivo: decisões que evitam refazer depois. Entregue uma recomendação com motivo, não um catálogo.

## Descubra
Que dados pessoais ou de pagamento existem? Quem usa e com que papéis? É uma conta por pessoa ou empresas com vários usuários? Tem IA, upload, pagamento? Quanto prejuízo o dono suporta num mês ruim?

## Escolhas

| Decisão | Recomendação padrão | Cuidado |
|---|---|---|
| Banco + login, sem equipe de backend | Supabase | Navegador fala direto com o banco: **RLS é a segurança**, não um extra |
| Banco só acessado pelo servidor | Postgres gerenciado (Neon, Supabase com Data API desligada, RDS) | Autorização fica toda no código; use papel sem superusuário e conexão com TLS |
| Login | Serviço pronto (Supabase Auth, Clerk, Auth.js...) | Não criar criptografia nem tabela de senhas própria |
| Hospedagem | Vercel ou Cloudflare | Serverless escala o ataque junto com a conta: configure limite de gasto |
| Pagamento | Checkout hospedado (Stripe, Mercado Pago) | Cartão nunca passa pelo seu servidor; o webhook assinado libera o produto |
| Arquivos | Bucket privado + URL assinada curta | Bucket público só para o que pode ir ao Google |
| IA | Chamada só no servidor, com orçamento diário | Chave com limite de gasto no provedor, separada por ambiente |

Confira região dos dados, backup do plano escolhido (planos gratuitos podem não ter) e o que acontece ao estourar o limite: pausa ou cobra?

## Base mínima, antes da primeira tela
1. Projetos e chaves separados para desenvolvimento e produção; dados reais nunca em desenvolvimento.
2. `.env*` no `.gitignore` e um `.env.example` sem valores.
3. Tabelas já nascem com RLS, policies e `user_id`/`empresa_id` com índice.
4. Um único helper de servidor para autenticar e outro para autorizar.
5. Validação de entrada (Zod, Pydantic) e limitador prontos para reuso.
6. 2FA nas contas do dono: GitHub, Supabase, Vercel, Cloudflare, registro do domínio, e-mail. Perder uma delas é perder o app inteiro.
7. Alerta e teto de gasto em todos os serviços pagos por uso.

## Modelo de ameaças
1. **Desenhe o fluxo dos dados** em texto ou Mermaid: navegador, servidor, banco, storage, IA, pagamento, e-mail, admin.
2. **Marque as fronteiras de confiança**, onde o dado passa de um lado que você não controla para um que controla. As principais: navegador → servidor; navegador → Supabase direto; internet → webhook; conteúdo externo → IA; preview → produção; empresa A ↔ empresa B.
3. Em cada fronteira, pergunte (STRIDE): dá para se passar por outro? alterar? negar que fez? ver o que não devia? derrubar ou gerar custo? ganhar poder?
4. Refaça quando surgir nova integração, papel ou tipo de dado.

Monte uma tabela curta para as 5 piores situações: **o que protejo → quem atacaria → por onde → o que impede → como eu saberia**. Transforme a coluna "o que impede" em tarefas do projeto.
