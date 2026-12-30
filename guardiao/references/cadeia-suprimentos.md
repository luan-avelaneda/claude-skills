# Cadeia de suprimentos (dependências, build e CI)

OWASP A06 (componentes desatualizados) e A08 (integridade de software) — e tende a subir no Top 10 2025. O ataque não entra pela sua porta, entra pela de quem você confia: uma dependência, uma Action, um CDN, o próprio pipeline.

## Dependências
- **Lockfile sempre** (`package-lock.json`, `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`…) versionado. Sem ele, cada build pode puxar versão diferente, inclusive comprometida. O scanner acusa `sem-lockfile`.
- **Instale travado:** `npm ci` (não `npm install`) no CI; `pip install -r` com hashes (`--require-hashes`).
- **Auditoria contínua:** `npm audit`/`pnpm audit`, `pip-audit`, `osv-scanner`, `cargo audit` a cada push. Trate "alta/crítica" como quebra de build.
- **Atualização automática:** Dependabot ou Renovate, com agrupamento e revisão.
- **Typosquatting:** confira o nome exato do pacote (ex.: `react-dom` vs `reactdom`), o autor e o número de downloads antes de adicionar. Desconfie de pacote novo, sem repositório, que pede rede ou roda script na instalação.
- **Scripts de pós-instalação:** `npm install --ignore-scripts` quando puder; muitos ataques rodam no `postinstall`.

## Integridade do que é carregado
- **CDN com SRI:** todo `<script>`/`<link>` de CDN com `integrity="sha384-…"` e `crossorigin`. Sem isso, se o CDN for comprometido, roda o que o atacante quiser na sua página.
- **Fixe versões de imagens Docker por digest** (`imagem@sha256:…`), não por `latest`.

## Pipeline (CI/CD)
- **Actions de terceiro travadas por SHA de commit**, não por tag (a tag pode ser movida — caso `tj-actions`/`trivy-action`). O scanner acusa `action-sem-sha`.
- **Nada de `pull_request_target`** com checkout do PR e segredos no mesmo job (scanner: `actions-prt`).
- **Permissão mínima do token:** `permissions: contents: read` por padrão; suba só onde precisa.
- **Segredos do CI** com escopo por ambiente, revisão para PR de fora (`environments` com aprovação), e **nunca** ecoados em log.
- **OIDC** para nuvem em vez de chave estática de longa duração quando o provedor permitir.

## Arquivos que a sua IA obedece
`CLAUDE.md`, `AGENTS.md`, `.cursorrules`, skills, servidores MCP e hooks em `.claude/settings.json` mandam na IA que programa. Um texto plantado ali roda comando na sua máquina, e continua lá depois que a skill ruim sai.
- Leia antes de instalar skill, MCP ou modelo de projeto; prefira autor conhecido e versão fixa. Mudança nesses arquivos em PR merece a mesma revisão que mudança no CI.
- Não abra a IA dentro de Downloads nem de repositório desconhecido com permissão total. Chave de produção não fica na máquina onde ela roda solta.
- A IA inventa nome de pacote, e criminosos registram esses nomes: confira que existe e quem publica **antes** de instalar.
- O scanner acusa `texto-invisivel`, `instrucao-ia-suspeita`, `agente-sem-freio` e os `mcp-*`. Travas e instalação segura: `references/ia-que-programa.md`. Ordem maliciosa escrita em linguagem comum só aparece lendo.

## Procedência
- Prefira dependência com repositório público, releases assinadas e SBOM quando houver. Para o que você publica, gere SBOM (CycloneDX/Syft) e, se der, proveniência (SLSA).

## No laudo
Liste: dependências com falha conhecida (de `npm audit`/`pip-audit`), Actions sem SHA, CDN sem SRI, ausência de lockfile, `postinstall` suspeito. Severidade pela exploração real e pelo que a dependência alcança (build, produção, dados).
