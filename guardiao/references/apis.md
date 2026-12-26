# APIs

Índice: 1 Inventário · 2 Base de toda rota · 3 Chaves de API · 4 GraphQL · 5 tRPC, gRPC, WebSocket · 6 Consumir APIs · 7 Abuso de fluxo de negócio · 8 Frameworks · 9 Gateways e automação

Referência: OWASP API Security Top 10 (2023). Acesso a dado alheio, SSRF, webhook e CORS estão em `codigo.md`.

## 1. Inventário
Liste rota, método, quem pode, dado devolvido, custo e limite. Procure o que foi esquecido: versão antiga (`/v1`), rota de teste, `/debug`, `/metrics`, `/actuator`, Swagger público, ambiente de homologação com dados reais. Rota sem dono é removida.

## 2. Base de toda rota
Nesta ordem, em middleware comum com **negação por padrão** (rota nova nasce fechada; pública é marcada): tamanho do corpo → limite → autenticação → autorização sobre o objeto → validação → lógica → resposta com campos escolhidos.
- Não devolva o objeto do banco inteiro: `senha_hash`, e-mail e telefone vão junto mesmo que a tela não mostre.
- Só os métodos necessários. `Content-Type` conferido.
- Paginação com máximo; lote com máximo de itens (100 tentativas de login numa só chamada furam o limite).
- `Idempotency-Key` em cobrança e criação.

## 3. Chaves de API que você entrega a clientes
Aleatória de 32 bytes, com prefixo (`meuapp_live_`), mostrada uma vez, guardada como hash SHA-256 (serve aqui por ser aleatória; para senha, não). Com escopo, validade, último uso, revogação e limite próprio. Em cabeçalho, nunca na URL. Máquina a máquina: OAuth client credentials ou mTLS quando houver exigência.

## 4. GraphQL
- Autorização em cada resolver ou na camada de dados; proteger só `/graphql` não basta, porque relações dão caminhos alternativos ao mesmo dado.
- Limite de profundidade, complexidade, aliases e lotes. Em app próprio, lista de consultas persistidas é o controle mais forte.
- Desligar introspecção e sugestões reduz pistas, mas não protege.
- Hasura/PostGraphile/pg_graphql: permissões por papel; admin secret só no servidor.

## 5. tRPC, gRPC, WebSocket, SSE
- **tRPC:** `protectedProcedure` por padrão, `.input()` com esquema em todas.
- **gRPC:** TLS/mTLS, autenticação por interceptor, tamanho máximo, deadline, reflexão desligada em produção.
- **WebSocket:** autenticar na conexão **e** autorizar cada mensagem e cada sala; conferir `Origin`; limite de conexões por usuário, de mensagens e de tamanho; encerrar quando a sessão terminar. Token em query string aparece em log: use token curto de uso único.

## 6. Consumir APIs de terceiros
Chave só no servidor, por ambiente, menor escopo. Resposta de fora também é entrada: valide. Tempo limite, tentativas limitadas, tamanho máximo. Um proxy `/api/proxy?url=` ou `/api/openai/*` sem login é a sua chave aberta ao público.

## 7. Abuso de fluxo de negócio (API6:2023)
Diferente de limite por IP (`abuso-limites.md`): aqui o atacante usa a função **como ela foi feita**, só rápido demais ou em escala, e causa dano de negócio. Pense no fluxo, não só na rota.
- Exemplos: comprar todo o estoque de um lançamento para revender, criar contas em massa para pegar bônus de boas-vindas, resgatar o mesmo cupom em corrida, inflar avaliações/votos, reservar e não pagar.
- Defesas: limite por **ação de negócio** (não só por IP) e por conta; exigir confirmação/CAPTCHA no ponto sensível; atraso ou fila; detecção de padrão (muitas compras iguais, contas novas idênticas); regra do lado do servidor (um cupom por pessoa, de verdade, no banco); revisão manual acima de um volume.
- Teste: 10 chamadas paralelas ao mesmo resgate de teste e conte os sucessos (`testes-praticos.md`, corrida); crie N contas e veja se o bônus sai N vezes.

## 8. Frameworks
| Framework | Conferir |
|---|---|
| Express/Fastify/Hono/Nest | `helmet`, `express.json({ limit })`, `trust proxy` exato (errado = IP forjável), tratador de erro sem stack; Nest: `ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })` e guard global |
| FastAPI/Flask | `Depends` de login no router, `response_model`, `/docs` restrito se interno, sem `debug=True` |
| Django | `check --deploy`, `DEBUG=False`, `ALLOWED_HOSTS`, DRF com `IsAuthenticated` padrão e `get_queryset` por dono |
| Laravel/PHP | `APP_DEBUG=false`, raiz web em `/public`, `$fillable`, Policies, `{{ }}` e não `{!! !!}`, `APP_KEY` secreta |
| Rails | strong parameters, `force_ssl`, `config.hosts`, brakeman |
| Spring | negar por padrão, Actuator só `health` público, CSRF ligado com cookie |
| ASP.NET | política de fallback exigindo login, `[Authorize]`, antiforgery, página de exceção só em desenvolvimento |
| Go | `ReadHeaderTimeout` e demais tempos, `http.MaxBytesReader`, `html/template` |

## 9. Gateways e automação
- API Gateway (AWS, Azure APIM, Kong, Cloudflare API Shield): autenticação, cota e esquema na entrada, mas o serviço atrás continua autorizando e não pode ser alcançado por fora.
- **n8n, Make, Zapier:** webhook com autenticação, credenciais com menor escopo. n8n próprio: teve falhas críticas de invasão sem login em 2026; mantenha na última versão, painel atrás de VPN/Access e só webhooks expostos.
- **MCP e ferramentas de agente:** autenticar, menor escopo, tratar retorno como dado não confiável (`ia.md`).
