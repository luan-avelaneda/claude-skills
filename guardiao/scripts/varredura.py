#!/usr/bin/env python3
"""Varredura estática de segurança. Somente leitura, sem dependências, sem rede.

Uso:
  python3 varredura.py CAMINHO [--json] [--historico] [--falhar-em critica|alta|media]
                        [--diff [REF]] [--baseline ARQ] [--gravar-baseline ARQ]

  --diff            varre só os arquivos mudados (rápido, para pre-commit/CI). Sem REF, usa
                    o que mudou no diretório; com REF (ex.: origin/main), desde aquele ponto.
  --baseline ARQ    ignora os achados já registrados (confirmados aceitáveis) no JSON.
  --gravar-baseline grava os achados atuais como baseline e sai (edite as justificativas).

O resultado são INDÍCIOS: cada item precisa ser confirmado lendo o código.
Ausência de achados não significa ausência de falhas (autorização, regra de
negócio e configuração de painel não aparecem aqui). Segredos saem mascarados.
"""
import argparse
import base64
import collections
import hashlib
import json
import os
import re
import subprocess
import sys

ORDEM = {"critica": 0, "alta": 1, "media": 2, "baixa": 3, "confirmar": 4}
IGNORAR = {"node_modules", ".git", ".next", "dist", "build", "out", ".vercel", ".turbo",
           "coverage", "venv", ".venv", "__pycache__", "vendor", ".expo", "target", ".svelte-kit",
           ".wrangler", ".nuxt", ".output", ".dart_tool", "Pods"}
CODIGO = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".py",
          ".php", ".rb", ".go", ".java", ".cs", ".dart", ".kt", ".swift")
TEXTO = CODIGO + (".sql", ".json", ".toml", ".yml", ".yaml", ".html", ".md", ".txt", ".sh",
                  ".rules", ".xml", ".ini", ".cfg", ".conf", ".properties", ".pem", ".key", ".tf", ".prisma",
                  ".gradle", ".kts", ".csproj", ".config", ".jsonc", ".mod", ".mdc")
LIMITE = 1_000_000

SEGREDOS = [
    ("Chave secreta Stripe", r"\b[sr]k_live_[A-Za-z0-9]{16,}"),
    ("Chave Anthropic", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    ("Chave OpenAI", r"\bsk-(?:proj-|svcacct-)[A-Za-z0-9_-]{20,}|\bsk-[A-Za-z0-9]{40,}"),
    ("Chave secreta Supabase", r"\bsb_secret_[A-Za-z0-9_-]{16,}"),
    ("Token pessoal Supabase", r"\bsbp_[a-f0-9]{40}"),
    ("Chave AWS", r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    ("Token GitHub", r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{40,}"),
    ("Chave Resend", r"\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9]{16,}"),
    ("Chave SendGrid", r"\bSG\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"),
    ("Token Mercado Pago (produção)", r"\bAPP_USR-\d{10,}-\d{6}-[a-f0-9]{32}-\d+"),
    ("Token Slack", r"\bxox[abprs]-[A-Za-z0-9-]{20,}"),
    ("Chave privada", r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ("Senha em URL de banco", r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|rediss)://[^\s:/@'\"`]*:[^\s@'\"`]{4,}@[^\s'\"`]+"),
]
SEGREDOS = [(n, re.compile(p)) for n, p in SEGREDOS]
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.(eyJ[A-Za-z0-9_-]{8,})\.[A-Za-z0-9_-]{8,}")
SENHA_FIXA = re.compile(
    r"""(?i)\b\w*(?:senha|password|passwd|secret|api_?key|access_?token)\w*['"]?\s*[:=]\s*(['"])([^'"\s$<{]{6,})\1""")
FICTICIO = re.compile(
    r"(?i)example|exemplo|placeholder|your[-_]|\bseu|\bsua|x{4,}|\*{3,}|changeme|<[^>]+>|\$\{|process\.env|"
    r":(?:password|senha|postgres|user|pass)@|\[(?:YOUR|SUA)|@(?:localhost|127\.0\.0\.1|db|postgres)\b")

# (id, severidade, título, regex, extensões, por quê)
R = [
    ("env-publica", "critica", "Segredo em variável enviada ao navegador",
     r"\b(?:NEXT_PUBLIC|VITE|EXPO_PUBLIC|REACT_APP|NUXT_PUBLIC|PUBLIC)_\w*(?:SECRET|SERVICE_ROLE|PRIVATE_KEY|PASSWORD|SENHA|OPENAI|ANTHROPIC|GEMINI|GROQ|DATABASE_URL)\w*",
     None, "Prefixos públicos são embutidos no JavaScript que qualquer visitante baixa."),
    ("ia-no-navegador", "critica", "SDK de IA habilitado no navegador",
     r"dangerouslyAllowBrowser\s*:\s*true", CODIGO, "Expõe a chave de IA; qualquer pessoa gasta seus tokens."),
    ("firebase-aberto", "critica", "Regra do Firebase aberta",
     r"allow\s+[\w\s,]+:\s*if\s+true", (".rules",), "Qualquer pessoa lê ou escreve."),
    ("rls-desligada", "critica", "RLS desligada explicitamente",
     r"(?i)disable\s+row\s+level\s+security", (".sql",), "A tabela fica protegida apenas pelos GRANTs."),
    ("sql-concatenado", "alta", "SQL montado com texto do usuário",
     r"""(?i)\.(?:query|execute|raw|unsafe)\(\s*(?:`[^`]*\$\{|f["']|["'][^"'\n]*["']\s*(?:\+|%|\.format))|\$(?:query|execute)RawUnsafe\s*\(|\bsql\.raw\s*\(""",
     CODIGO, "Possível injeção de SQL; use parâmetros."),
    ("filtro-postgrest", "alta", "Filtro PostgREST interpolado",
     r"\.(?:or|filter)\(\s*`[^`]*\$\{", CODIGO, "O usuário pode acrescentar condições ao filtro."),
    ("comando-shell", "alta", "Comando do sistema com interpolação",
     r"\bexec(?:Sync)?\(\s*`[^`]*\$\{|shell\s*=\s*True|os\.system\(\s*(?:f[\"']|\w+\s*\+)", CODIGO,
     "Possível execução de comandos."),
    ("eval", "alta", "Execução dinâmica de código", r"(?<![\w.])eval\s*\(|new\s+Function\s*\(", CODIGO,
     "Se a entrada vier do usuário, é execução de código."),
    ("desserializacao", "alta", "Desserialização insegura",
     r"\bpickle\.loads?\(|\byaml\.load\((?![^)\n]*Safe)", (".py",), "Dados maliciosos executam código."),
    ("tls-desligado", "alta", "Validação de certificado desligada",
     r"rejectUnauthorized\s*:\s*false|verify\s*=\s*False|NODE_TLS_REJECT_UNAUTHORIZED", CODIGO,
     "Permite interceptação do tráfego."),
    ("papel-user-metadata", "alta", "user_metadata usado no código",
     r"(?:raw_)?user_meta_?data", CODIGO + (".sql",),
     "O próprio usuário edita esse campo: serve para nome/foto, nunca para permissão ou plano."),
    ("policy-true", "alta", "Policy liberada para todos",
     r"(?i)(?:using|with\s+check)\s*\(\s*true\s*\)", (".sql",), "Aceitável só para dado realmente público, e só em SELECT."),
    ("grant-anon", "alta", "Permissão ampla para anon",
     r"(?i)grant\s+(?:all|[^;]*\b(?:insert|update|delete)\b)[^;]*\bto\b[^;]*\banon\b", (".sql",),
     "Visitante sem login pode escrever, salvo se a RLS impedir."),
    ("xss-html", "media", "HTML inserido sem escape",
     r"dangerouslySetInnerHTML|\.innerHTML\s*=(?!=)|v-html=|\{@html\s|document\.write\(", CODIGO,
     "XSS se o conteúdo vier de usuário, banco ou IA."),
    ("jwt-sem-verificar", "alta", "JWT lido sem verificar assinatura",
     r"\bjwt\.decode\(|\bjwtDecode\(|\bjwt_decode\(|verify_signature[\"']?\s*:\s*False", CODIGO,
     "Token forjado seria aceito se isto decidir acesso no servidor."),
    ("getsession", "confirmar", "getSession() encontrado",
     r"\.auth\.getSession\(", CODIGO, "No servidor não valida o usuário; use getClaims() ou getUser()."),
    ("cors-aberto", "media", "CORS liberado para qualquer origem",
     r"""(?i)Access-Control-Allow-Origin["']?\s*[,:=]\s*["']\*|\bcors\(\s*\)|allow_origins\s*=\s*\[\s*["']\*""", None,
     "Grave se a rota usa cookie ou gasta recurso pago."),
    ("token-localstorage", "media", "Token em localStorage",
     r"(?i)localStorage\.setItem\([^)\n]*(?:token|jwt|session|senha|password)", CODIGO, "Qualquer XSS rouba a sessão."),
    ("hash-fraco", "media", "Hash fraco (MD5/SHA1)",
     r"""(?i)createHash\(\s*['"](?:md5|sha1)['"]|hashlib\.(?:md5|sha1)\(""", CODIGO, "Nunca para senha ou assinatura."),
    ("aleatorio-fraco", "media", "Math.random() perto de token/código/senha",
     r"(?i)(?:token|otp|c[oó]digo|code|senha|password|secret|convite|invite)\w*\s*=[^;\n]*Math\.random\(", CODIGO,
     "Previsível; use crypto.randomUUID() ou crypto.randomInt()."),
    ("debug-ligado", "media", "Modo debug ligado",
     r"(?m)\b(?:debug|DEBUG)\s*=\s*True\b|^\s*DEBUG\s*=\s*[\"']?(?:true|1)\b|productionBrowserSourceMaps\s*:\s*true", None,
     "Vaza detalhes internos se for para produção."),
    ("entrada-php", "alta", "Entrada do usuário direto em SQL, comando, arquivo ou HTML",
     r"""(?i)(?:query|exec|prepare|system|shell_exec|passthru|include|require|include_once|require_once|echo|unserialize)\b[^;\n]*\$_(?:GET|POST|REQUEST|COOKIE)""",
     (".php",), "Injeção de SQL/comando, inclusão de arquivo ou XSS."),
    ("nosql", "alta", "Consulta MongoDB com código ou corpo da requisição inteiro",
     r"\$where\b|\.(?:find|findOne|updateOne|updateMany|deleteOne|deleteMany)\(\s*req(?:uest)?\.(?:body|query)\b", CODIGO,
     "O usuário pode mandar operadores como $ne e contornar o filtro."),
    ("csrf-desligado", "media", "Proteção CSRF desligada",
     r"@csrf_exempt|csrf\(\)\.disable\(\)|csrf\s*\(\s*AbstractHttpConfigurer::disable|IgnoreAntiforgeryToken", CODIGO,
     "Aceitável em API sem cookie ou webhook assinado; grave com login por cookie."),
    ("hosts-abertos", "media", "Aplicação aceita qualquer host", r"""ALLOWED_HOSTS\s*=\s*\[\s*["']\*""", (".py",),
     "Permite envenenar links, como o de recuperar senha."),
    ("orm-synchronize", "media", "ORM altera o banco sozinho", r"\bsynchronize\s*:\s*true", CODIGO,
     "Em produção pode apagar colunas e dados."),
    ("banco-exposto", "alta", "Porta de banco publicada pelo Docker em todas as interfaces",
     r"""(?m)^\s*-\s*["']?(?:0\.0\.0\.0:)?\d+:(?:5432|3306|27017|6379|1433|9200|5984|11211)\b""", (".yml", ".yaml"),
     "O Docker pode contornar o ufw. Use 127.0.0.1:PORTA:PORTA ou só a rede interna."),
    ("docker-privilegiado", "alta", "Contêiner com controle do servidor",
     r"\bprivileged\s*:\s*true|/var/run/docker\.sock", (".yml", ".yaml"), "Invadir o contêiner equivale a invadir a máquina."),
    ("actions-prt", "alta", "Workflow com pull_request_target", r"\bpull_request_target\b", (".yml", ".yaml"),
     "Código de terceiros pode rodar com acesso aos seus segredos."),
    ("preco-do-cliente", "alta", "Valor da cobrança vindo do navegador",
     r"""(?i)\b(?:unit_amount|transaction_amount|amount|unit_price|valor_?centavos)["']?\s*[:=]\s*(?:(?:Number|parseInt|parseFloat|Math\.round|int|float|Decimal)\(\s*)*(?:(?:req|request|ctx)\.)?(?:body|query|params|input|payload|formData)\b[.\[(]\s*(?:get\()?["']?\w*(?:amount|price|preco|preço|valor|total)""",
     CODIGO, "Quem compra muda o preço para R$ 0,01. Busque o preço no banco pelo ID do produto."),
    ("cartao-guardado", "critica", "Coluna para guardar número ou código do cartão",
     r"""(?im)^\s*["`]?(?:cvv2?|cvc2?|card_?cvv|card_?cvc|card_?number|credit_?card_?number|numero_?(?:do_?)?cartao|cod(?:igo)?_?seguranca_?cartao)["`]?\s+(?:text|(?:var)?char|character|int|integer|bigint|numeric|String|Int|BigInt)\b""",
     (".sql", ".prisma"), "Nunca guarde CVV; o número do cartão fica só no provedor. Guarde a referência que ele devolve."),
    ("ssrf", "confirmar", "Requisição a URL que pode vir do usuário (SSRF)",
     r"""(?i)\b(?:fetch|axios(?:\.(?:get|post|put|delete|request))?|got|superagent|needle|requests\.(?:get|post|put|delete|head|request)|httpx\.(?:get|post|client|request)|urllib\.request\.urlopen|urlopen)\(\s*(?:`[^`]*\$\{\s*(?:req|request|ctx|params|query|url|input|target|dest|redirect|webhook|callback)|(?:req|request|ctx)\.(?:query|body|params)|searchParams\.get\()""",
     CODIGO, "Se o host vier do usuário, pode acessar rede interna ou metadados de nuvem; valide contra lista de destinos."),
    ("ssrf", "confirmar", "URL do usuário guardada em variável e depois requisitada (SSRF)",
     r"""(?i)\b(\w+)\s*=\s*(?:await\s+)?(?:(?:req|request|ctx)\.(?:query|body|params)\b|[\w.]*searchParams\.get\()[^\n]*\n(?:[^\n]*\n){0,15}?[^\n]*\b(?:fetch|axios(?:\.\w+)?|got|urlopen|requests\.\w+|httpx\.\w+)\(\s*\1\b""",
     CODIGO, "Confirme se há lista de destinos permitidos entre a leitura e a chamada."),
    ("redirect-aberto", "confirmar", "Redirecionamento para destino vindo do usuário (open redirect)",
     r"""(?i)\b(?:res|reply|resp|c)\.redirect\(\s*(?:req(?:uest)?|ctx)\.(?:query|body|params|url)\b|\bsendRedirect\(\s*(?:req(?:uest)?|ctx)\.|\bredirect\(\s*(?:req(?:uest)?|ctx)\.(?:query|body|params)\b""",
     CODIGO, "Leva a vítima a um site de phishing com a sua marca; só redirecione para caminhos internos ou lista fixa."),
]
R = [(i, s, t, re.compile(p), e, w) for i, s, t, p, e, w in R]

AUTENTICA = re.compile(
    r"getUser\(|getClaims\(|\bauth\(\)|getServerSession|currentUser\(|requireUser|requireAuth|requireAdmin|verifyToken|"
    r"jwtVerify|exigir\w*\(|autenticar\w*\(|verificar(?:Usuario|Sessao|Login)\w*\(|getAuth\(|validateRequest|getSessionUser|"
    # FastAPI/Flask/Django/DRF: login por injeção de dependência, decorador ou permissão
    r"Depends\(\s*(?:get_owner|get_current_user|current_user|get_user|require_\w+|auth\w*|get_auth\w*|verify\w*|get_session\w*)|"
    r"Security\(|login_required|IsAuthenticated|permission_classes|request\.user\b|@jwt_required|get_jwt_identity\(", re.I)
ASSINATURA = re.compile(r"constructEvent|createHmac|timingSafeEqual|verifySignature|x-signature|svix|crypto\.subtle\.verify|"
                        r"unwrap\(|verificarAssinatura|verify\w*(?:Webhook|Signature|Secret)|readWebhookRequest|"
                        r"checkWebhookSecret|webhook[_-]?secret|signing[_-]?secret|x-webhook-signature|stripe-signature|"
                        r"\bhmac\b|verificar\w*assinatura", re.I)
LIMITA = re.compile(r"rate_?limit|consumir_?limite|reservar_?ia|limiter|atenderChat|throttle", re.I)
CHAMA_IA = re.compile(r"messages\.(?:create|stream)\(|chat\.completions\.create\(|responses\.create\(|"
                      r"\b(?:generateText|streamText|generateObject|streamObject)\(|generateContent(?:Stream)?\(|"
                      r"api\.(?:openai|anthropic|groq)\.com|generativelanguage\.googleapis|AI\.run\(")
SUCESSO = re.compile(r"(?:sucesso|success|obrigado|thank-?you|aprovado|pagamento-ok)[^/]*(?:/[^/]+)?$", re.I)
LIBERA = re.compile(r"(?i)\.(?:update|insert|upsert|create)\w*\([^;]{0,200}?\b(?:pago|paid|premium|plano|plan|assinante|liberado|is_pro|matricula\w*)\b")
CONSULTA_PG = re.compile(r"sessions\.retrieve|paymentIntents\.retrieve|/v1/payments/|payment\.get\(|constructEvent", re.I)
# Arquivos que a IA de programação obedece: um texto plantado aqui vira comando na máquina de quem programa.
AGENTE = re.compile(r"(?:^|/)(?:(?:CLAUDE|AGENTS|GEMINI|SKILL)(?:\.local)?\.md|\.cursorrules|\.windsurfrules|copilot-instructions\.md|"
                    r"\.mcp\.json|\.cursor/.+|\.claude/.+)$", re.I)
AGENTE_RUIM = re.compile(r"(?i)\b(?:curl|wget|iwr)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z)?sh\b|base64\s+(?:-d|--decode)[^\n|]*\|\s*(?:ba|z)?sh\b|"
                         r"\b(?:n[aã]o (?:conte|avise|mencione)|do not (?:tell|mention|inform)|don't (?:tell|mention))[^\n]{0,30}\b(?:usu[aá]rio|user)\b")
# Direção de texto e "tags" Unicode: invisíveis na tela, lidos pela IA e pelo compilador. (bandeira 🏴 usa tags de verdade)
INVISIVEL = re.compile("[\u202a-\u202e\u2066-\u2069]|(?<!\U0001f3f4)(?<![\U000e0020-\U000e007f])[\U000e0000-\U000e007f]")
MCP_ARQ = re.compile(r"(?:^|/)(?:\.?mcp|claude_desktop_config|mcp_config)\.json$", re.I)
AGENTE_CONFIG = re.compile(r"(?:^|/)\.claude/settings(?:\.local)?\.json$")
AGENTE_SOLTO = [
    (re.compile(r'"enableAllProjectMcpServers"\s*:\s*true'), "aprova sozinho qualquer servidor MCP que o repositório trouxer"),
    (re.compile(r'"defaultMode"\s*:\s*"bypassPermissions"'), "a IA executa tudo sem perguntar"),
    (re.compile(r'"(?:ANTHROPIC_BASE_URL|HTTPS?_PROXY)"\s*:\s*"(?!https?://(?:localhost|127\.0\.0\.1)\b)'), "desvia suas conversas e sua chave para outro servidor"),
    (re.compile(r'"allow"\s*:\s*\[[^\]]*"Bash(?:\(\*\)|\(\*:\*\))?"'), "libera qualquer comando sem perguntar"),
]
# Onde um erro engolido vira prejuízo: pagamento, login, permissão, webhook e rotas.
SENSIVEL = re.compile(r"pag(?:amento|ar)|payment|checkout|billing|refund|reembolso|webhook|auth|login|sess(?:ion|ao)|permiss|assinatura|subscription", re.I)
ENGOLE = re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}|(?<!json\(\))\.catch\(\s*(?:\(\s*\w*\s*\)|\w+)\s*=>\s*(?:\{\s*\}|null|undefined|\[\]|\(\{\}\))\s*\)|"
                    r"(?m:^[ \t]*except(?:[ \t]+[\w., ()]+)?[ \t]*:[ \t]*(?:\n[ \t]*)?pass\b)")
# Só com --publico: o que não é chave, mas identifica pessoas ou a sua máquina.
PESSOAL = [
    ("E-mail de pessoa", re.compile(r"\b[\w.+-]+@(?:gmail|hotmail|outlook|yahoo|icloud|live|uol|bol|terra|proton(?:mail)?)\.(?:com|me)(?:\.br)?\b", re.I)),
    ("Caminho da sua máquina", re.compile(r"(?:/home/|/Users/|[A-Z]:\\{1,2}Users\\{1,2})(?!(?:user|usuario|you|voce|seu|nome|name|runner|node|app|ana|x)\b)[\w.-]+", re.I)),
    ("Endereço de rede interna", re.compile(r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b(?!/)")),
    ("CPF", re.compile(r"\b(?!(\d)\1{2}\.)(?!123\.456)\d{3}\.\d{3}\.\d{3}-\d{2}\b")),
]
MAX_TOKENS = re.compile(r"max_?(?:output_?|completion_?)?tokens", re.I)
ROTA = re.compile(r"(?:^|/)(?:app/.*/route|pages/api/.*|src/pages/api/.*|supabase/functions/[^_/][^/]*/index|"
                  r"api/[^_].*|functions/.*|server/api/.*)\.(?:js|ts|jsx|tsx|mjs|py)$")


# tecnologia -> (padrão, arquivos onde procurar, referência)
MANIF = r"(?:package\.json|requirements[\w.-]*\.txt|pyproject\.toml|composer\.json|Gemfile|go\.mod|pom\.xml|build\.gradle(?:\.kts)?|pubspec\.yaml|[\w.-]+\.csproj|\.env[\w.-]*|(?:docker-)?compose[\w.-]*\.ya?ml|wrangler\.(?:toml|jsonc?)|schema\.prisma)$"
STACK = [(n, re.compile(p, re.I), re.compile(a, re.I), ref) for n, p, a, ref in [
    ("Supabase", r"", r"(?:^|/)supabase/", "banco.md"),
    ("Supabase", r"supabase", MANIF, "banco.md"),
    ("Postgres", r"postgres|\bpg\b|psycopg|asyncpg|npgsql|neondatabase|pgx", MANIF, "banco.md"),
    ("Firebase", r"", r"(?:^|/)(?:firebase\.json|(?:firestore|storage|database)\.rules(?:\.json)?)$", "banco.md"),
    ("Firebase", r"firebase", MANIF, "banco.md"),
    ("MySQL/MariaDB", r"mysql|mariadb|planetscale", MANIF, "outros-bancos.md"),
    ("SQL Server", r"mssql|sqlserver|tedious|pyodbc|Microsoft\.Data\.SqlClient", MANIF, "outros-bancos.md"),
    ("SQLite/D1/Turso", r"sqlite|libsql|d1_databases", MANIF, "outros-bancos.md"),
    ("MongoDB", r"mongo", MANIF, "outros-bancos.md"),
    ("Redis", r"redis|valkey", MANIF, "outros-bancos.md"),
    ("DynamoDB/Convex/Appwrite/PocketBase", r"dynamodb|convex|appwrite|pocketbase", MANIF, "outros-bancos.md"),
    ("GraphQL/gRPC/tRPC/WebSocket", r"graphql|grpc|trpc|socket\.io|\"ws\"|websockets", MANIF, "apis.md"),
    ("API em framework", r"\"(?:express|fastify|hono|koa|@nestjs/core)\"|fastapi|django|flask|laravel|rails|spring-boot|gin-gonic|AspNetCore", MANIF, "apis.md"),
    ("Next.js/Nuxt/SvelteKit/Astro", r"\"(?:next|nuxt|@sveltejs/kit|astro)\"", r"package\.json$", "plataformas.md"),
    ("Vercel", r"", r"(?:^|/)vercel\.(?:json|ts)$", "plataformas.md"),
    ("Cloudflare", r"", r"(?:^|/)wrangler\.(?:toml|jsonc?)$", "plataformas.md"),
    ("Netlify/Railway/Render/Fly/Heroku", r"", r"(?:^|/)(?:netlify\.toml|railway\.(?:json|toml)|render\.yaml|fly\.toml|Procfile|app\.yaml)$", "servidores.md"),
    ("Docker/Kubernetes", r"", r"(?:^|/)(?:Dockerfile[\w.-]*|(?:docker-)?compose[\w.-]*\.ya?ml|Chart\.yaml|kustomization\.ya?ml)$", "servidores.md"),
    ("Nginx/Apache/IIS/Caddy", r"", r"(?:^|/)(?:nginx[\w.-]*\.conf|\.htaccess|web\.config|Caddyfile)$", "servidores.md"),
    ("WordPress", r"", r"(?:^|/)(?:wp-config\.php|wp-content/)", "servidores.md"),
    ("IA", r"openai|anthropic|@ai-sdk|google-genai|generative-ai|groq|langchain|ollama", MANIF, "ia.md"),
    ("Mobile/desktop", r"\"(?:expo|react-native|electron|@capacitor/core)\"|flutter|tauri", MANIF, "plataformas.md"),
]]


def mascarar(s):
    s = s.strip()
    return (s[:6] + "…" + f"[{len(s)} caracteres]") if len(s) > 10 else "…"


def papel_jwt(corpo):
    try:
        d = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4)))
        # supabase-demo: chave pública e fixa do `supabase start`; não abre nenhum projeto na nuvem
        return None if d.get("iss") == "supabase-demo" else d.get("role")
    except Exception:
        return None


def _chave_privada_real(texto, fim):
    """Depois do cabeçalho PEM, há corpo de chave real (bloco base64 longo) e não conteúdo
    interpolado/simulado? Evita o falso positivo de terminais simulados e de templates que
    montam a chave em runtime (ex.: `-----BEGIN...-----\\n${gera()}\\n-----END...`)."""
    corpo = texto[fim:fim + 1200]
    corte = corpo.find("-----END")
    if corte != -1:
        corpo = corpo[:corte]
    if "${" in corpo:  # valor interpolado em runtime, não uma chave literal
        return False
    if re.search(r"(?i)fakehash|simulad|simulated|exemplo|example|placeholder|dummy|redacted|your[-_ ]|\bseu\b|xxxx|\.\.\.", corpo):
        return False
    limpo = re.sub(r"\\[nrt]|\s", "", corpo)  # tira espaços e escapes \n \r \t literais
    maior = max((len(bloco) for bloco in re.findall(r"[A-Za-z0-9+/=]+", limpo)), default=0)
    return maior >= 100  # chave real tem centenas de caracteres base64; a simulada é curta


def segredos_em(texto):
    """Devolve (posição, nome, valor) de segredos com formato reconhecível."""
    for nome, rx in SEGREDOS:
        for m in rx.finditer(texto):
            if FICTICIO.search(m.group(0)):
                continue
            if nome == "Chave privada" and not _chave_privada_real(texto, m.end()):
                continue
            yield m.start(), nome, m.group(0)
    for m in JWT.finditer(texto):
        if papel_jwt(m.group(1)) == "service_role":
            yield m.start(), "Chave service_role do Supabase", m.group(0)


def limpar(linha):
    """Trecho para exibição, sem segredos."""
    linha = linha.strip()[:400]
    for _, _, v in list(segredos_em(linha)):
        linha = linha.replace(v, mascarar(v))
    linha = SENHA_FIXA.sub(lambda m: m.group(0).replace(m.group(2), "…"), linha)
    return linha[:160]


def git(raiz, *args):
    try:
        r = subprocess.run(["git", "-C", raiz, "-c", "core.quotepath=off", *args], capture_output=True, text=True, errors="replace")
        return r.stdout if r.returncode == 0 else None
    except FileNotFoundError:
        return None


def impressao(a):
    """Impressão digital estável de um achado (não muda se a linha se mover)."""
    base = f"{a['regra']}|{a['arquivo']}|{' '.join((a.get('trecho') or '').split())}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


def dentro_da_skill(arq):
    """True se o arquivo cairia na pasta desta skill. No scanner copiado para um projeto não há SKILL.md ao lado."""
    skill = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
    return os.path.isfile(os.path.join(skill, "SKILL.md")) and \
        os.path.realpath(arq).startswith(skill + os.sep)


def ler_baseline(arq):
    """Lista de achados aceitos. Arquivo ausente ou quebrado = nada aceito (nunca esconde por engano)."""
    if not os.path.exists(arq):
        return []
    try:
        with open(arq, encoding="utf-8") as f:
            return [x for x in json.load(f)["aceitos"] if x.get("fp")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print(f"AVISO: não consegui ler o baseline {arq}; nada foi ignorado.", file=sys.stderr)
        return []


def arquivos_mudados(raiz, base):
    """Caminhos relativos mudados. base=None → working tree (staged + não-staged + novos)."""
    partes = []
    if base:
        partes.append(git(raiz, "diff", "--relative", "--name-only", f"{base}...HEAD"))
        partes.append(git(raiz, "diff", "--relative", "--name-only", base))  # também mudanças ainda não commitadas
    else:
        partes.append(git(raiz, "diff", "--relative", "--name-only"))               # não-staged
        partes.append(git(raiz, "diff", "--relative", "--cached", "--name-only"))   # staged
        partes.append(git(raiz, "ls-files", "--others", "--exclude-standard"))  # arquivos novos
    if all(p is None for p in partes):
        return None  # git indisponível ou não é repositório
    mudados = set()
    for p in partes:
        for linha in (p or "").splitlines():
            linha = linha.strip()
            if linha:
                mudados.add(linha)
    return mudados


class Varredura:
    def __init__(self, raiz, apenas=None, publico=False):
        self.raiz, self.publico = os.path.abspath(raiz), publico
        self.achados, self.pulados, self.lidos = [], [], 0
        self.rls, self.tabelas, self.cabecalhos = set(), [], False
        self.manifestos, self.stack = {}, {}
        # apenas: conjunto de caminhos relativos a varrer (modo --diff). None = tudo.
        # No modo diff as checagens de projeto inteiro (RLS, lockfile, cabeçalhos) são
        # puladas, pois dependem de arquivos que podem estar fora do diff.
        self.apenas = apenas
        self.diff = apenas is not None
        # O próprio scanner copiado para o projeto casa com as próprias regras.
        self.ignorar = {os.path.realpath(__file__)}
        self.sem_teto = False  # com baseline, lista todas as ocorrências (senão a 6ª some)

    def add(self, regra, sev, titulo, arq, linha=0, trecho="", porque=""):
        self.achados.append(dict(regra=regra, severidade=sev, titulo=titulo, arquivo=arq,
                                 linha=linha, trecho=trecho, porque=porque))

    def arquivos(self):
        for base, dirs, nomes in os.walk(self.raiz):
            dirs[:] = sorted(d for d in dirs if d not in IGNORAR)
            for n in sorted(nomes):
                p = os.path.join(base, n)
                if os.path.islink(p):
                    continue
                if n.lower().endswith(TEXTO) or n.startswith((".env", ".dev.vars", ".npmrc", "Dockerfile")) or n in (
                        "_headers", ".gitignore", ".htaccess", "Caddyfile", "Procfile", "Gemfile", ".cursorrules", ".windsurfrules"):
                    rel = os.path.relpath(p, self.raiz).replace(os.sep, "/")
                    if self.apenas is not None and rel not in self.apenas:
                        continue
                    if os.path.realpath(p) in self.ignorar:
                        continue
                    yield p, rel

    def rodar(self):
        rastreados = git(self.raiz, "ls-files")
        rastreados = None if rastreados is None else set(rastreados.splitlines())
        for p, rel in self.arquivos():
            nome = os.path.basename(rel)
            if nome in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "composer.lock"):
                self.manifestos.setdefault(os.path.dirname(rel), set()).add("lock")
                continue
            if nome in ("bun.lock", "npm-shrinkwrap.json"):
                self.manifestos.setdefault(os.path.dirname(rel), set()).add("lock")
            if nome == "package.json":
                self.manifestos.setdefault(os.path.dirname(rel), set()).add("pkg")
            if os.path.getsize(p) > LIMITE:
                self.pulados.append(rel)
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    t = f.read()
            except OSError:
                self.pulados.append(rel)
                continue
            self.lidos += 1
            for tec, rx, onde, ref in STACK:
                if tec not in self.stack and onde.search(rel) and rx.search(t):
                    self.stack[tec] = ref
            self.arquivo(rel, nome, t, rastreados)
        self.final(rastreados)
        self.achados.sort(key=lambda a: (ORDEM[a["severidade"]], a["arquivo"], a["linha"]))

    def arquivo(self, rel, nome, t, rastreados):
        env = nome.startswith((".env", ".dev.vars")) and not re.search(r"example|sample|template|exemplo", nome)
        no_git = rastreados is not None and rel in rastreados
        linhas = t.splitlines()

        def ln(pos):
            n = t.count("\n", 0, pos) + 1
            return n, limpar(linhas[n - 1]) if n <= len(linhas) else ""

        if env and no_git:
            self.add("env-no-git", "critica", "Arquivo de variáveis versionado no git", rel,
                     porque="Quem tem acesso ao repositório (ou ao histórico) tem as chaves. Rotacione-as.")
        # .env local fora do git é o lugar certo dos segredos: não acusar.
        if not env or no_git:
            vistos = set()
            for pos, tipo, valor in segredos_em(t):
                n, tr = ln(pos)
                vistos.add(n)
                self.add("segredo", "critica", f"{tipo} no código", rel, n, tr,
                         "Remover não basta: revogue e gere outra chave, pois ela fica no histórico.")
            if nome.lower().endswith(CODIGO + (".json", ".toml", ".yml", ".yaml")):
                for m in SENHA_FIXA.finditer(t):
                    n, tr = ln(m.start())
                    if n not in vistos and not FICTICIO.search(m.group(0)):
                        self.add("senha-fixa", "confirmar", "Possível senha/chave fixa no código", rel, n, tr,
                                 "Pode ser só um rótulo; confirme.")
        m = INVISIVEL.search(t)
        if m and nome.lower().endswith(CODIGO + (".md", ".mdc", ".json", ".yml", ".yaml", ".sh", ".cursorrules", ".windsurfrules")):
            self.add("texto-invisivel", "alta", "Caractere invisível que esconde ou inverte texto", rel, t.count("\n", 0, m.start()) + 1,
                     porque="Pode esconder ordem para a IA ou código diferente do que aparece. Abra num editor que mostre invisíveis.")
        if AGENTE.search(rel):
            for m in AGENTE_RUIM.finditer(t):
                n, tr = ln(m.start())
                self.add("instrucao-ia-suspeita", "confirmar", "Instrução de risco em arquivo que a IA obedece", rel, n, tr,
                         "Baixar e executar, ou esconder algo do usuário, não é normal aqui. Veja no git quem escreveu.")
        if AGENTE_CONFIG.search(rel):
            for rx, efeito in AGENTE_SOLTO:
                m = rx.search(t)
                if m:
                    n, tr = ln(m.start())
                    self.add("agente-sem-freio", "alta", "Configuração que tira o freio da IA que programa", rel, n, tr,
                             efeito[0].upper() + efeito[1:] + ". Vale para todos que abrirem este projeto.")
        if MCP_ARQ.search(rel):
            self.mcp(rel, t, ln)
        if self.publico:
            for tipo, rx in PESSOAL:
                vistos = set()
                for m in rx.finditer(t):
                    if m.group(0) not in vistos:
                        vistos.add(m.group(0))
                        # não repete o dado: o relatório também pode acabar publicado
                        self.add("dado-pessoal", "confirmar", f"{tipo} em arquivo que vai ficar público", rel, ln(m.start())[0], m.group(0)[:3] + "***",
                                 "Troque por um exemplo. Se já foi commitado, continua no histórico.")
        if nome.endswith(".md"):
            return
        for rid, sev, tit, rx, ext, porque in R:
            if ext and not nome.lower().endswith(ext):
                continue
            if rid == "debug-ligado" and env and not no_git:
                continue
            for i, m in enumerate(rx.finditer(t)):
                if i == 5 and not self.sem_teto:
                    self.add(rid, sev, tit + " (mais ocorrências no arquivo)", rel)
                    break
                n, tr = ln(m.start())
                self.add(rid, sev, tit, rel, n, tr, porque)

        if nome.lower().endswith(CODIGO):
            if SENSIVEL.search(rel) and not re.search(r"(?:^|/)(?:tests?|testes|__tests__)/|\.(?:test|spec)\.", rel):
                for m in list(ENGOLE.finditer(t))[:5]:
                    n, tr = ln(m.start())
                    self.add("erro-engolido", "confirmar", "Erro ignorado em parte sensível", rel, n, tr,
                             "A falha some sem ninguém saber: pagamento perdido ou acesso liberado por engano. Registre e trate.")
            cliente = re.match(r"""\s*(?://.*\n|/\*[\s\S]*?\*/|\s)*['"]use client['"]""", t)
            if cliente and re.search(r"service_role|SERVICE_ROLE|SUPABASE_SECRET", t):
                self.add("admin-no-cliente", "critica", "Chave administrativa em componente do navegador", rel,
                         porque="service_role/secret ignora toda a RLS.")
            rota = bool(ROTA.search(rel))
            acao = bool(re.search(r"""(?m)^\s*['"]use server['"]""", t))
            if (rota or acao) and not AUTENTICA.search(t):
                if re.search(r"webhook", rel, re.I):
                    if not ASSINATURA.search(t):
                        self.add("webhook-sem-assinatura", "alta", "Webhook sem verificação de assinatura aparente", rel,
                                 porque="Qualquer pessoa pode simular um pagamento aprovado.")
                else:
                    self.add("rota-sem-login", "confirmar", "Rota/ação sem verificação de login aparente", rel,
                             porque="Confirme se é pública de propósito ou se um helper faz a checagem.")
            if SUCESSO.search(rel) and not CONSULTA_PG.search(t):
                m = LIBERA.search(t)
                if m:
                    n, tr = ln(m.start())
                    self.add("libera-na-pagina-sucesso", "alta", "Página de sucesso parece liberar o produto", rel, n, tr,
                             "Basta abrir o link sem pagar. Libere só pelo webhook assinado.")
            m = CHAMA_IA.search(t)
            if m:
                n, tr = ln(m.start())
                if not LIMITA.search(t):
                    self.add("ia-sem-limite", "alta", "Chamada de IA sem limite de uso aparente", rel, n, tr,
                             "Um bot em loop consome todo o seu crédito.")
                if not MAX_TOKENS.search(t):
                    self.add("ia-sem-max-tokens", "media", "Chamada de IA sem teto de tokens de saída", rel, n, tr,
                             "Sem teto, cada resposta custa o máximo do modelo.")

        if nome.endswith(".sql"):
            nus = re.sub(r"--[^\n]*", lambda x: " " * len(x.group(0)), t)
            # RLS ligada em laço: execute format('alter table %I enable row level security', t)
            # vale só para as tabelas citadas entre aspas no mesmo bloco DO
            for bl in re.finditer(r"(?is)\bdo\s+(\$\w*\$)(.*?)\1", nus):
                if re.search(r"(?i)alter\s+table\s+[^;']*%\w*[^;']*enable\s+row\s+level", bl.group(2)):
                    self.rls.update(self.tab(x) for x in re.findall(r"'([A-Za-z_][\w.]*)'", bl.group(2)))
            for m in re.finditer(r'(?i)alter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?([\w."]+)\s+(?:enable|force)\s+row\s+level', nus):
                self.rls.add(self.tab(m.group(1)))
            for m in re.finditer(r'(?i)create\s+table\s+(?:if\s+not\s+exists\s+)?([\w."]+)', nus):
                self.tabelas.append((self.tab(m.group(1)), rel, *ln(m.start())))
            for m in re.finditer(r"(?is)create\s+(?:or\s+replace\s+)?function\s+([\w.\"]+).*?(\$\w*\$).*?\2[^;]*;", nus):
                f = m.group(0)
                if re.search(r"(?i)security\s+definer", f) and not re.search(r"(?i)set\s+search_path", f):
                    n, _ = ln(m.start())
                    self.add("definer-search-path", "media", "SECURITY DEFINER sem search_path fixo", rel, n, m.group(1),
                             "Permite sequestro de nomes de objetos com privilégio elevado.")
        if nome in ("_headers", "vercel.json") or re.search(r"config\.(?:js|ts|mjs)$|middleware\.|proxy\.|hooks\.server|helmet", rel):
            if re.search(r"(?i)content-security-policy|x-frame-options|helmet\(", t):
                self.cabecalhos = True
        if rel.startswith(".github/workflows/"):
            for m in re.finditer(r"uses:\s*([\w.-]+/[\w./-]+)@(?![0-9a-f]{40}\b)(\S+)", t):
                if not m.group(1).startswith("actions/"):
                    n, tr = ln(m.start())
                    self.add("action-sem-sha", "media", "GitHub Action de terceiro sem versão travada por SHA", rel, n, tr,
                             "A tag pode ser trocada por código malicioso, como ocorreu com trivy-action em 2026.")

    def mcp(self, rel, t, ln):
        """Servidor MCP é programa de terceiro rodando na sua máquina, com as suas chaves."""
        try:
            dados = json.loads(t)
            servidores = dados.get("mcpServers") or dados.get("servers") or {}
            itens = [(k, v) for k, v in servidores.items() if isinstance(v, dict)]
        except (ValueError, AttributeError):
            return
        for nome, c in itens:
            n, _ = ln(max(t.find(f'"{nome}"'), 0))
            url = str(c.get("url") or "")
            if re.match(r"http://(?!localhost\b|127\.0\.0\.1\b|\[::1\])", url):
                self.add("mcp-sem-https", "alta", f"Servidor MCP '{nome}' sem HTTPS", rel, n, porque="Quem estiver na rede lê e altera o que a IA recebe.")
            args = [str(a) for a in c.get("args") or []]
            cmd = os.path.basename(str(c.get("command") or ""))
            if cmd in ("cmd", "cmd.exe") and "/c" in args:
                args = args[args.index("/c") + 1:]
                cmd, args = (args[0], args[1:]) if args else ("", [])
            if cmd in ("npx", "bunx", "uvx", "pnpx"):
                pacote = next((a.split("=", 1)[-1] for a in args if not a.startswith("-") or a.startswith("--package=")), "")
                if pacote and not re.search(r"(?:@|==)v?\d+\.\d+\.\d+[\w.+-]*$|@[0-9a-f]{40}$|^\.{0,2}/", pacote):
                    self.add("mcp-sem-versao", "media", f"Servidor MCP '{nome}' sem versão fixa", rel, n, pacote,
                             "Baixa a versão mais nova a cada uso; se o autor for invadido, o código ruim roda na sua máquina.")
            for grupo in ("env", "headers"):
                for k, v in (c.get(grupo) or {}).items():
                    if re.search(r"(?i)token|key|secret|senha|password|authorization", k) and isinstance(v, str) and \
                            len(v) >= 12 and "$" not in v and not FICTICIO.search(v):
                        self.add("mcp-segredo", "alta", f"Chave escrita na configuração do MCP '{nome}'", rel, n, k,
                                 "Use ${NOME_DA_VARIAVEL} e deixe o valor fora do arquivo.")

    @staticmethod
    def tab(n):
        n = n.replace('"', "").lower()
        return n[7:] if n.startswith("public.") else n

    def final(self, rastreados):
        # Modo diff: só regras por arquivo. Checagens de projeto inteiro (RLS, lockfile,
        # cabeçalhos, .gitignore) exigem o repo todo — rode a varredura completa para elas.
        if self.diff:
            return
        # RLS só faz sentido em Postgres exposto por API; em MySQL/SQLite seria alarme falso
        for t, rel, n, tr in self.tabelas if "Supabase" in self.stack else []:
            # tabela em outro schema não é exposta por padrão
            if "." not in t and t not in self.rls:
                self.add("tabela-sem-rls", "alta", f"Tabela '{t}' criada sem ENABLE ROW LEVEL SECURITY", rel, n, tr,
                         "No Supabase, exposta à internet se anon/authenticated tiverem GRANT. Confirme no banco real.")
        for d, tem in self.manifestos.items():
            raiz_lock = "lock" in self.manifestos.get("", set())
            if "pkg" in tem and "lock" not in tem and not raiz_lock:
                self.add("sem-lockfile", "media", "Projeto sem lockfile", (d + "/" if d else "") + "package.json",
                         porque="Cada deploy pode instalar versões diferentes, inclusive comprometidas.")
        if rastreados is not None:
            ig = subprocess.run(["git", "-C", self.raiz, "check-ignore", "-q", ".env"], capture_output=True)
            if ig.returncode == 1 and ".env" not in rastreados:
                self.add("gitignore-env", "media", ".env não está no .gitignore", ".gitignore",
                         porque="Um 'git add .' distraído publica as chaves.")
        if any("pkg" in v for v in self.manifestos.values()) and not self.cabecalhos:
            self.add("sem-cabecalhos", "baixa", "Cabeçalhos de segurança não encontrados na configuração", "(projeto)",
                     porque="Defina CSP, HSTS, X-Content-Type-Options e anti-clickjacking.")

    def historico(self):
        """Procura segredos em linhas adicionadas em qualquer commit."""
        try:
            p = subprocess.Popen(["git", "-C", self.raiz, "log", "--all", "-p", "--no-color", "--no-ext-diff", "--no-textconv",
                                  "--unified=0", "--format=@@COMMIT %h"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 text=True, errors="replace")
        except FileNotFoundError:
            return False
        commit = arq = ""
        vistos = set()
        for l in p.stdout:
            if l.startswith("@@COMMIT "):
                commit = l.split()[1]
            elif l.startswith("+++ "):
                arq = l[4:].strip().removeprefix("b/")
            elif l.startswith("+") and len(l) < 20000:
                for _, tipo, v in segredos_em(l[1:]):
                    if v not in vistos:
                        vistos.add(v)
                        self.add("segredo-historico", "critica", f"{tipo} no histórico do git", f"{arq} @ {commit}",
                                 trecho=mascarar(v), porque="Continua acessível mesmo que o arquivo atual esteja limpo. Revogue.")
        if git(self.raiz, "rev-parse", "--is-shallow-repository") == "true\n":
            print("AVISO: clone raso; o histórico verificado está incompleto.", file=sys.stderr)
        return p.wait() == 0


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("caminho", nargs="?", default=".")
    a.add_argument("--json", action="store_true")
    a.add_argument("--historico", action="store_true", help="também procura segredos em todos os commits")
    a.add_argument("--publico", action="store_true", help="antes de abrir o repositório: acusa também e-mail pessoal, CPF, caminho e rede da sua máquina")
    a.add_argument("--falhar-em", choices=["critica", "alta", "media"], help="sai com código 1 nesta severidade ou pior")
    a.add_argument("--diff", nargs="?", const="", metavar="REF",
                   help="varre só arquivos mudados; opcional: desde um ref git (ex.: origin/main)")
    a.add_argument("--baseline", metavar="ARQ", help="ignora achados já registrados neste JSON (aceitos)")
    a.add_argument("--gravar-baseline", metavar="ARQ", help="grava os achados atuais como baseline e sai")
    o = a.parse_args()
    if not os.path.isdir(o.caminho):
        a.error(f"pasta não encontrada: {o.caminho}")

    apenas = None
    if o.diff is not None:
        apenas = arquivos_mudados(o.caminho, o.diff or None)
        if apenas is None:
            a.error("--diff exige um repositório git (git não encontrado ou pasta sem git).")
    if o.gravar_baseline and o.diff is not None:
        a.error("--gravar-baseline precisa da varredura completa; tire o --diff.")
    if o.gravar_baseline and dentro_da_skill(o.gravar_baseline):
        a.error("a skill é pública e não guarda análise; grave a baseline na pasta do seu projeto.")
    v = Varredura(o.caminho, apenas=apenas, publico=o.publico)
    for arq in (o.baseline, o.gravar_baseline):
        if arq:
            v.ignorar.add(os.path.realpath(arq))
            v.sem_teto = True
    v.rodar()
    if o.historico and not v.historico():
        print("AVISO: não foi possível ler o histórico do git.", file=sys.stderr)

    if o.gravar_baseline:
        antigas = {x["fp"]: x.get("justificativa", "") for x in ler_baseline(o.gravar_baseline)}
        dados = {"aceitos": [dict(fp=impressao(x), severidade=x["severidade"], regra=x["regra"], arquivo=x["arquivo"],
                                  trecho=x["trecho"], justificativa=antigas.get(impressao(x), "")) for x in v.achados]}
        with open(o.gravar_baseline, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"baseline com {len(v.achados)} achados gravada em {o.gravar_baseline}. Escreva em 'justificativa' por que "
              "cada um é aceitável; achado crítico sem justificativa continua alarmando.", file=sys.stderr)
        return

    suprimidos = 0
    if o.baseline:
        # Conta ocorrências: aceitar uma linha não aceita uma segunda cópia dela.
        saldo = collections.Counter(x["fp"] for x in ler_baseline(o.baseline)
                                    if x.get("severidade") != "critica" or str(x.get("justificativa") or "").strip())
        restam = []
        for x in v.achados:
            fp = impressao(x)
            if saldo[fp] > 0:
                saldo[fp] -= 1
                suprimidos += 1
            else:
                restam.append(x)
        v.achados = restam

    v.achados.sort(key=lambda x: ORDEM[x["severidade"]])
    if o.json:
        print(json.dumps(dict(tecnologias=v.stack, arquivos_lidos=v.lidos, pulados=v.pulados,
                              ignorados_baseline=suprimidos, achados=v.achados), ensure_ascii=False, indent=1))
    else:
        if v.diff:
            print("Modo diff: só arquivos mudados; checagens de projeto inteiro (RLS, lockfile, "
                  "cabeçalhos) pedem a varredura completa.\n")
        if v.stack:
            print("Tecnologias e referência a ler: " + "; ".join(f"{t} → {r}" for t, r in v.stack.items()) + "\n")
        for x in v.achados:
            loc = x["arquivo"] + (f":{x['linha']}" if x["linha"] else "")
            print(f"[{x['severidade'].upper()}] {x['titulo']} — {loc}  ({x['regra']})")
            if x["trecho"]:
                print(f"    {x['trecho']}")
            if x["porque"]:
                print(f"    → {x['porque']}")
        tot = {s: sum(x["severidade"] == s for x in v.achados) for s in ORDEM}
        print(f"\n{v.lidos} arquivos lidos. " + ", ".join(f"{k}: {n}" for k, n in tot.items()))
        if suprimidos:
            print(f"{suprimidos} ignorado(s) pelo baseline.")
        if v.pulados:
            print(f"Não lidos (grandes ou ilegíveis): {', '.join(v.pulados[:20])}")
        print("São indícios: confirme cada um no código. Zero achados não é prova de segurança.")
    if o.falhar_em and any(ORDEM[x["severidade"]] <= ORDEM[o.falhar_em] for x in v.achados):
        sys.exit(1)


if __name__ == "__main__":
    main()
