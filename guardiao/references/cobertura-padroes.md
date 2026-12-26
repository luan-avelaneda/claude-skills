# Cobertura dos padrões abertos (OWASP, MASVS, CERT.br, ESG)

Mapa do que o guardião cobre contra os padrões públicos, para auditar a própria auditoria: achou-se tudo? Use como checklist final. Cada linha liga o item ao arquivo de referência e às regras do `scripts/varredura.py` (entre parênteses). "FALHA" = ponto fraco a melhorar, listado no fim.

## OWASP Top 10 Web (2021 — base estável)

| Item | Onde o guardião trata |
|---|---|
| A01 Quebra de controle de acesso | `autenticacao.md`, `banco.md` (RLS), `testes-praticos.md` + `scripts/testar_acesso.py` (rota-sem-login, policy-true, grant-anon, rls-desligada, tabela-sem-rls, papel-user-metadata) |
| A02 Falhas criptográficas | `autenticacao.md` (hash, JWT, cookies) (hash-fraco, aleatorio-fraco, tls-desligado) |
| A03 Injeção | `codigo.md` (sql-concatenado, filtro-postgrest, comando-shell, eval, nosql, entrada-php, xss-html) |
| A04 Design inseguro | `planejamento.md` — **parcial**: falta modelo de ameaças por componente (ver FALHAS) |
| A05 Configuração incorreta | `plataformas.md`, `servidores.md` (cors-aberto, debug-ligado, hosts-abertos, sem-cabecalhos, csrf-desligado, docker-privilegiado, banco-exposto) |
| A06 Componentes desatualizados | `plataformas.md` (sem-lockfile, action-sem-sha) + `npm audit`/`pip-audit` no roteiro — **parcial** (ver FALHAS) |
| A07 Falhas de identificação/autenticação | `autenticacao.md`, `abuso-limites.md` |
| A08 Integridade de software e dados (cadeia de suprimentos) | (action-sem-sha, actions-prt, orm-synchronize) — **parcial** (ver FALHAS) |
| A09 Falhas de registro e monitoramento | `incidentes-monitoramento.md` + `scripts/analisar_logs.py` |
| A10 SSRF | `codigo.md`, `testes-praticos.md` — **parcial**: sem regra estática própria (ver FALHAS) |

**Ênfases do OWASP Top 10 2025 (alvo móvel — confirme no texto oficial antes de citar números):** "falhas na cadeia de suprimentos de software" sobe e se amplia; configuração incorreta sobe; SSRF tende a ser absorvida por controle de acesso; surge tratamento inadequado de condições excepcionais (erros que vazam estado/stack). Prática: reforce cadeia de suprimentos (A06/A08) e configuração (A05), e trate mensagens de erro ao usuário como superfície (`testes-praticos.md`).

## OWASP API Security Top 10 (2023)

| Item | Onde o guardião trata |
|---|---|
| API1 BOLA (objeto de outro) | `testes-praticos.md` + `testar_acesso.py`; `codigo.md` |
| API2 Autenticação quebrada | `autenticacao.md` |
| API3 BOPLA (campo a mais / expor demais) | `banco.md` (mass assignment, retornar só o necessário) |
| API4 Consumo de recursos sem limite | `abuso-limites.md` |
| API5 BFLA (função de admin) | `autenticacao.md`, `testes-praticos.md` |
| API6 Abuso de fluxo de negócio sensível | `abuso-limites.md` — **parcial**: fluxo (compra em massa, cadastro em escala, resgate) é diferente de limite por IP (ver FALHAS) |
| API7 SSRF | `codigo.md` |
| API8 Configuração incorreta | `plataformas.md` |
| API9 Inventário impróprio (versões, ambientes) | `apis.md` 1 |
| API10 Consumo inseguro de APIs de terceiros | `apis.md` 6 |

## OWASP MASVS/MASTG (mobile)

Os apps auditados são **web**, então o MASVS ainda não se aplica. Vira obrigatório quando houver app **mobile de verdade** (React Native, Flutter, nativo) ou empacotamento (Tauri, Capacitor, PWA instalável que guarda segredo). Nesse caso, cobrir as categorias do MASVS v2 e seguir o MASTG:

- **STORAGE** — nada sensível em texto no aparelho (Keychain/Keystore; não logar token).
- **CRYPTO** — chaves no cofre da plataforma; nada de chave fixa no binário.
- **AUTH** — autenticação no servidor; biometria só como desbloqueio local, nunca como a prova.
- **NETWORK** — TLS, e **certificate pinning** em app crítico.
- **PLATFORM** — WebView sem `javascript`/`file` abertos; deep link e IPC validados.
- **CODE** — dependências e ofuscação; sem segredo no bundle (a chave `supabase.co` é pública por padrão, ver `banco.md`).
- **RESILIENCE** — anti-tamper/root-jailbreak só como camada extra, nunca a única.

(Ainda não há uma referência mobile própria na skill — ver FALHAS.)

## CERT.br — Cartilha de Segurança (foco no usuário e em golpes)

Complementa o lado humano, que o código não vê:

- **Phishing e páginas falsas** — por isso o login deve mostrar **o seu domínio**, não o subdomínio do provedor (`autenticacao.md`, "Domínio na tela de consentimento"). Oriente o usuário a conferir o endereço.
- **Conta e 2FA** — mensagens do app devem ensinar senha forte, 2FA e desconfiança de links; recuperação de conta sem abrir brecha (`autenticacao.md`).
- **Resposta a golpe/vazamento** — roteiro simples para o usuário e para você (`incidentes-monitoramento.md`).

## ESG — Cibersegurança, IA e novas tecnologias (visão estratégica)

Reforça o enquadramento de **defesa em camadas** e de IA como arma e alvo:

- **Defesa em profundidade** — nenhuma camada é a única: borda (WAF/limite), app (validação/authz), banco (RLS), monitoramento e resposta (`plataformas.md`, `abuso-limites.md`, `incidentes-monitoramento.md`, `governanca.md`).
- **IA como risco** — injeção de prompt, vazamento por ferramenta, cadeia de suprimentos de modelo (`ia.md`); some o OWASP Top 10 para LLM ao revisar recurso de IA.
- **Governança** — dono, registro e revisão periódica, não auditoria de uma vez só (`governanca.md`).

## FALHAS a melhorar (buracos reais do guardião hoje)

1. **A04 Design inseguro:** falta um modelo de ameaças leve por componente (STRIDE/fluxo de dados) para cobrir "probabilidades", não só padrões conhecidos.
2. **A06/A08 Cadeia de suprimentos:** falta referência própria (SRI em CDN, integridade de lockfile, origem de dependência/typosquatting, CI endurecido) — hoje só há regras soltas.
3. **A10/API7 SSRF:** sem regra estática própria no scanner (buscar `fetch`/`axios`/`requests` com URL vinda do usuário).
4. **API6 Abuso de fluxo:** tratar fluxo de negócio (compra/cadastro/resgate em massa) além do limite por IP.
5. **Mobile:** sem uma referência mobile própria (MASVS/MASTG) para quando surgir app mobile.
