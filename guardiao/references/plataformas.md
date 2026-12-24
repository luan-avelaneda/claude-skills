# Plataformas

Primeiro leia a configuração no repositório (`vercel.json`, `wrangler.toml/jsonc`, `next.config.*`, `netlify.toml`, `supabase/config.toml`, Dockerfile, workflows). Use CLI ou MCP já autenticados para **ler**; alterações em produção só com autorização. O que não der para ver, peça ao usuário para conferir no painel.

## Vercel
- Variáveis separadas em Production, Preview e Development; segredos marcados como sensíveis. Preview não usa banco de produção e fica com Deployment Protection.
- Firewall: regra de limite nas rotas caras. No Hobby há **uma** regra de rate limit; aponte para `/api/` ou para a rota de IA e faça o resto no banco. `@vercel/firewall` (`checkRateLimit`) permite limitar por usuário.
- Ataque em curso: Attack Challenge Mode. BotID para rotas caras chamadas pelo navegador. Modos de desafio quebram webhooks e apps mobile: crie exceções.
- Configure o Spend Management (em planos pagos) com notificação e, se o usuário aceitar a queda do site, pausa automática. Limite `maxDuration` das funções.
- Cron: valide `CRON_SECRET`. IP do cliente: `x-real-ip`/`x-vercel-forwarded-for`, que a plataforma define; não use cabeçalho que o cliente possa forjar.

## Cloudflare
- DNS com proxy, SSL **Full (strict)**, sempre HTTPS, DNSSEC. WAF gerenciado, modo contra bots. Plano gratuito: **uma** regra de rate limit; dê prioridade a login ou API cara. "Under Attack" só durante ataque.
- **Origem escondida de verdade**: se `meuapp.vercel.app` ou o IP da VPS respondem direto, o atacante contorna o WAF. VPS: aceite só Cloudflare (Tunnel ou lista de IPs). Vercel: redirecione/bloqueie o domínio padrão. Ao usar proxy à frente da Vercel, o IP visto muda: use `cf-connecting-ip` só se a requisição comprovadamente veio do Cloudflare.
- Nada disso cobre `*.supabase.co`: ver `banco.md`.
- Turnstile: valide o token no servidor com `siteverify`; o widget sozinho não protege. Token é de uso único.
- Workers: segredos com `wrangler secret put`, nunca em `vars`; binding de rate limit; `.dev.vars` no `.gitignore`. O binding é aproximado e por localidade: para dinheiro, use contador exato (banco ou Durable Object). R2: sem `r2.dev` público para dados privados.
- AI Gateway: limites de gasto em dólar (desde junho de 2026), além de rate limit e cache. Não faça cache compartilhado de resposta com dado pessoal.

## Next.js / React
- Houve falhas graves de execução remota e de bypass em React Server Components e Next.js em 2025 e 2026. Em dezembro de 2026, as correções conhecidas estavam em **16.5.2+** e **15.5.31+**; 13 e 14 não recebem correção de várias delas. Confira a versão instalada e os avisos atuais em nextjs.org/blog: isto costuma ser o item mais urgente da auditoria.
- Autorização junto do acesso a dados, não só em `middleware.ts`/`proxy.ts`.
- Dado de usuário não pode cair em cache compartilhado (`use cache`, `unstable_cache`, ISR, CDN): respostas pessoais com `private, no-store`.
- `images.remotePatterns` com domínios exatos.

## Cabeçalhos
```
Strict-Transport-Security: max-age=31536000
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Content-Security-Policy: default-src 'self'; connect-src 'self' https://<projeto>.supabase.co wss://<projeto>.supabase.co; img-src 'self' data: https:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
```
Adapte: libere em Permissions-Policy o que o app usa. CSP mal ajustada quebra o site: comece com `Content-Security-Policy-Report-Only`, teste login, pagamento e analytics, depois ative. Prefira nonce a `'unsafe-inline'` em scripts. `includeSubDomains`/`preload` no HSTS são difíceis de desfazer: só com confirmação.

## GitHub e deploy
Repositório privado por padrão, 2FA, proteção da branch principal, secret scanning e Dependabot. Em Actions: `permissions: contents: read`, ações de terceiros travadas por SHA completo (em março de 2026 as tags do `trivy-action` foram trocadas por código malicioso), nada de `pull_request_target` executando código do PR, e OIDC no lugar de chave fixa de nuvem.

## Lovable, Bolt, v0, Replit
O código gerado costuma falar com o Supabase direto do navegador: comece por RLS, GRANTs e `user_metadata`. Confira chaves em arquivos do cliente, projeto/preview público e funções de borda com `verify_jwt = false` (aceitável só em webhook que verifica assinatura).

## VPS e Docker
SSH só com chave, sem root; firewall liberando 80/443; atualizações automáticas; banco e Redis sem porta pública (atenção: portas publicadas pelo Docker podem contornar o `ufw`, use `127.0.0.1:5432:5432`). Contêiner sem root, imagem por versão, sem segredo em `ARG`/`ENV`, `.dockerignore` com `.env` e `.git`. Nginx nega arquivos iniciados por ponto.

Varra imagem e infraestrutura como código com `trivy` ou similar, em versão conferida.

## AWS, Azure, GCP
- **IAM/RBAC:** conta raiz/dono sem uso diário e com MFA; papéis por função, sem `*` em ação e recurso; sem papéis básicos Owner/Editor (GCP) ou Contributor na assinatura toda (Azure) para o app. Identidade da carga (IAM Role, Managed Identity, Workload Identity) no lugar de chave em arquivo. Revise acessos sem uso.
- **Exposição:** armazenamento com bloqueio de acesso público; banco e SSH sem `0.0.0.0/0`; IMDSv2 obrigatório na AWS.
- **Rastro:** CloudTrail, Activity Log ou Cloud Audit Logs ligados e fora do alcance de quem opera o app. Orçamento com alerta.
- Para varredura ampla: `prowler`, com credencial somente leitura.

## Criptografia
- **Em trânsito:** TLS 1.2+ em tudo, inclusive app → banco com verificação de certificado (`sslmode=verify-full`; no Supabase, ative também "Enforce SSL").
- **Em repouso:** provedores já cifram o disco; isso protege contra roubo do disco, **não** contra consulta indevida. Para o que é muito sensível (tokens de terceiros, saúde, documento), cifre o campo no servidor com AES-256-GCM, nonce único e chave em cofre/variável fora do banco, com versão para rotação. Para buscar por igualdade, guarde HMAC, pois hash simples de CPF é quebrado em minutos.
- Não crie algoritmo próprio.

## Correções (patches)
Dependabot/Renovate ligado. Prazos sugeridos: já explorado (CISA KEV) ou crítico exposto, até 48 h; alto, 7 dias; médio, 30. Sem correção disponível: mitigue na borda, desligue o recurso ou troque a biblioteca.

## Mobile e desktop
Token em Keychain/Keystore (`expo-secure-store`), não em AsyncStorage. Nenhum segredo no pacote. Deep links validados. Electron: `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`.
