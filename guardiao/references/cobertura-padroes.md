# Cobertura dos padrões abertos (OWASP, MASVS, CERT.br, ESG)

Mapa do que o guardião cobre contra os padrões públicos, para auditar a própria auditoria: achou-se tudo? Use como checklist final. Cada linha liga o item ao arquivo de referência e às regras do `scripts/varredura.py` (entre parênteses). "FALHA" = ponto fraco a melhorar, listado no fim.

## OWASP Top 10 Web (2021 — base estável)

| Item | Onde o guardião trata |
|---|---|
| A01 Quebra de controle de acesso | `autenticacao.md`, `banco.md` (RLS), `testes-praticos.md` + `scripts/testar_acesso.py` (rota-sem-login, policy-true, grant-anon, rls-desligada, tabela-sem-rls, papel-user-metadata, redirect-aberto) |
| A02 Falhas criptográficas | `autenticacao.md` (hash, JWT, cookies) (hash-fraco, aleatorio-fraco, tls-desligado) |
| A03 Injeção | `codigo.md` (sql-concatenado, filtro-postgrest, comando-shell, eval, nosql, entrada-php, xss-html) |
| A04 Design inseguro | `planejamento.md`, `modelo-ameacas.md` (STRIDE leve + fluxo de dados, por probabilidade) |
| A05 Configuração incorreta | `plataformas.md`, `servidores.md` (cors-aberto, debug-ligado, hosts-abertos, sem-cabecalhos, csrf-desligado, docker-privilegiado, banco-exposto) |
| A06 Componentes desatualizados | `cadeia-suprimentos.md`, `plataformas.md` (sem-lockfile, action-sem-sha) + `npm audit`/`pip-audit` no roteiro |
| A07 Falhas de identificação/autenticação | `autenticacao.md`, `abuso-limites.md` |
| A08 Integridade de software e dados (cadeia de suprimentos) | `cadeia-suprimentos.md` (SRI, lockfile, origem/typosquatting, CI endurecido) (action-sem-sha, actions-prt, orm-synchronize) |
| A09 Falhas de registro e monitoramento | `incidentes-monitoramento.md` + `scripts/analisar_logs.py` (força bruta, conta invadida, enumeração de IDs, sondagem, picos) |
| A10 SSRF | `codigo.md`, `integracoes-externas.md`, `testes-praticos.md` (regra `ssrf` no scanner) |

**Ênfases do OWASP Top 10 2025 (alvo móvel — confirme no texto oficial antes de citar números):** "falhas na cadeia de suprimentos de software" sobe e se amplia; configuração incorreta sobe; SSRF tende a ser absorvida por controle de acesso; surge tratamento inadequado de condições excepcionais (erros que vazam estado/stack). Prática: reforce cadeia de suprimentos (A06/A08) e configuração (A05), e trate mensagens de erro ao usuário como superfície (`testes-praticos.md`).

## OWASP API Security Top 10 (2023)

| Item | Onde o guardião trata |
|---|---|
| API1 BOLA (objeto de outro) | `testes-praticos.md` + `testar_acesso.py`; `codigo.md` |
| API2 Autenticação quebrada | `autenticacao.md` |
| API3 BOPLA (campo a mais / expor demais) | `banco.md` (mass assignment, retornar só o necessário) |
| API4 Consumo de recursos sem limite | `abuso-limites.md` |
| API5 BFLA (função de admin) | `autenticacao.md`, `testes-praticos.md` |
| API6 Abuso de fluxo de negócio sensível | `apis.md` 7 (compra em massa, cadastro em escala, resgate — além do limite por IP), `abuso-limites.md` |
| API7 SSRF | `codigo.md`, `integracoes-externas.md` (regra `ssrf` no scanner) |
| API8 Configuração incorreta | `plataformas.md` |
| API9 Inventário impróprio (versões, ambientes) | `apis.md` 1 |
| API10 Consumo inseguro de APIs de terceiros | `apis.md` 6, `integracoes-externas.md` |

## OWASP MASVS/MASTG (mobile)

Só se aplica quando houver app **mobile de verdade** (React Native, Flutter, nativo) ou empacotamento (Tauri, Capacitor, Electron, PWA instalável que guarda segredo). Referência completa em `mobile.md`; resumo das categorias MASVS v2 (seguir o MASTG para testar):

- **STORAGE** — nada sensível em texto no aparelho (Keychain/Keystore; não logar token).
- **CRYPTO** — chaves no cofre da plataforma; nada de chave fixa no binário.
- **AUTH** — autenticação no servidor; biometria só como desbloqueio local, nunca como a prova.
- **NETWORK** — TLS, e **certificate pinning** em app crítico.
- **PLATFORM** — WebView sem `javascript`/`file` abertos; deep link e IPC validados.
- **CODE** — dependências e ofuscação; sem segredo no bundle (a chave `supabase.co` é pública por padrão, ver `banco.md`).
- **RESILIENCE** — anti-tamper/root-jailbreak só como camada extra, nunca a única.


## CERT.br — Cartilha de Segurança (foco no usuário e em golpes)

Complementa o lado humano, que o código não vê:

- **Phishing e páginas falsas** — por isso o login deve mostrar **o seu domínio**, não o subdomínio do provedor (`autenticacao.md`, "Domínio na tela de consentimento"). Oriente o usuário a conferir o endereço.
- **Conta e 2FA** — mensagens do app devem ensinar senha forte, 2FA e desconfiança de links; recuperação de conta sem abrir brecha (`autenticacao.md`).
- **Resposta a golpe/vazamento** — roteiro simples para o usuário e para você (`incidentes-monitoramento.md`).

## ESG — Cibersegurança, IA e novas tecnologias (visão estratégica)

Reforça o enquadramento de **defesa em camadas** e de IA como arma e alvo:

- **Defesa em profundidade** — nenhuma camada é a única: borda (WAF/limite), app (validação/authz), banco (RLS), monitoramento e resposta (`plataformas.md`, `abuso-limites.md`, `incidentes-monitoramento.md`, `governanca.md`).
- **IA como risco** — injeção de prompt, vazamento por ferramenta, cadeia de suprimentos de modelo (`ia.md`); RAG, MCP e integrações externas usados para acesso indevido, sobrecarga ou uso malicioso (`integracoes-externas.md`); some o OWASP Top 10 para LLM ao revisar recurso de IA.
- **Governança** — dono, registro e revisão periódica, não auditoria de uma vez só (`governanca.md`).

## Lacunas já fechadas (dez/2026)

As cinco falhas que este mapa apontava foram resolvidas:

1. ✅ **A04 Design inseguro:** `modelo-ameacas.md` (STRIDE leve + fluxo de dados, por probabilidade). Ligado no passo 3 da SKILL.
2. ✅ **A06/A08 Cadeia de suprimentos:** `cadeia-suprimentos.md` (SRI, lockfile, origem/typosquatting, Actions por SHA, CI endurecido, procedência).
3. ✅ **A10/API7 SSRF:** regra estática `ssrf` no `varredura.py` (+ `redirect-aberto` para open redirect), ambas severidade "confirmar" para não gerar ruído no CI.
4. ✅ **API6 Abuso de fluxo:** `apis.md` 7 (compra/cadastro/resgate em massa, com teste de corrida).
5. ✅ **Mobile:** `mobile.md` (categorias MASVS v2 + como testar pelo MASTG).

Fora da lista original, também entraram: `integracoes-externas.md` (RAG, MCP, APIs, automações — acesso indevido, sobrecarga, uso malicioso), modo `--diff` e `--baseline` no scanner, hooks de CI/pre-commit (`integracoes.md`), postura do banco repetida a cada deploy (`banco.md` 9) e a convenção de teste de regressão (`governanca.md` 8).

## Como se mede
`testes/test_scripts.py` tem um gabarito: cada regra de padrão precisa acusar um exemplo ruim e ficar quieta num parecido e seguro; regra nova sem os dois casos não passa. Isso prova que a regra funciona no exemplo, **não** quantas falhas ela acha em apps reais.

## Buracos conhecidos que permanecem (honestidade)

- O scanner é estático e por regex: acha indícios, não prova. A regra `ssrf` só vê a URL usada direto ou por variável próxima, no mesmo arquivo. SSRF/redirect ficam em "confirmar" porque host dinâmico nem sempre é falha — confirme lendo.
- Mobile tem referência, mas não ferramenta própria (descompilar/interceptar é manual).
- Postura do banco e autenticação de e-mail (SPF/DMARC) dependem de acesso ao banco e a DNS; sem eles, ficam como "não verificado".
