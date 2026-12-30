# Proteger você da IA que programa

As outras referências protegem o app. Esta protege o projeto, as chaves e a máquina de quem usa uma IA para programar. Ela erra por dois motivos: engano (apaga a pasta errada, roda no banco de produção) ou texto malicioso que ela leu e obedeceu.

## A regra que resume tudo
O perigo aparece quando a mesma sessão junta três coisas: **acesso a segredo ou dado de cliente**, **leitura de conteúdo de estranhos** (site, issue, e-mail, pacote, repositório) e **caminho para fora** (internet, push, mensagem). Tire uma das três. Pedir "tome cuidado" no `CLAUDE.md` ajuda, mas não é trava: o modelo pode ignorar. Trava é o que o programa impede.

## Camadas, da mais simples à mais forte
1. **Permissões do Claude Code.** Não use o modo que pula as perguntas (`bypassPermissions`) na sua máquina. Libere comandos específicos (`Bash(npm test)`), nunca `Bash` inteiro.
2. **Negar leitura de segredos.** `permissions.deny` com `Read(.env)`, `Read(~/.ssh/**)`, `Read(~/.aws/**)`.
3. **Trava do guardião** (abaixo): olha cada comando antes de rodar.
4. **Isolamento.** Sandbox do Claude Code, contêiner ou máquina na nuvem para repositório desconhecido ou tarefa longa sem ninguém olhando, com a rede limitada ao necessário.
5. **Credencial própria e fraca.** Chaves de teste, com pouco poder, prazo curto e fáceis de revogar. A IA não usa sua conta de dono nem a chave de produção.
6. **Rede de segurança.** Commit antes de cada tarefa, branch principal protegida no GitHub e backup do banco testado.

## Instalar a trava
`integracoes/trava-ia.py` roda antes de cada ação. Precisa só de `python3`, não grava nada e não usa a rede.

| Resposta | Exemplos |
|---|---|
| **Nega** | Apagar a pasta pessoal ou o projeto inteiro, mostrar o `.env` ou a chave SSH, `git commit --no-verify`, pôr `.env` no git, escrever chave verdadeira no código |
| **Pergunta** | Apagar pasta com código, `push --force`, `reset --hard`, `DROP`/`DELETE` sem `WHERE`, migration no banco remoto, publicar no ar, tornar repositório público, `curl \| bash`, afrouxar lint, baseline ou a própria trava |
| **Deixa passar** | Todo o resto, inclusive `rm -rf node_modules` |

Mostre à pessoa o que será criado e espere o sim. No projeto:

```bash
mkdir -p .claude/hooks
cp "$G/integracoes/trava-ia.py" .claude/hooks/
```

Depois junte o conteúdo de `integracoes/claude-settings.json` ao `.claude/settings.json` do projeto. **Se o arquivo já existir, some as listas; não substitua.** No Windows, troque `python3` por `python` se for esse o nome instalado. Com `.guardiao/varredura.py` no projeto (`references/integracoes.md`), a trava também barra chave verdadeira escrita no código.

Confira que ligou: peça para a IA ler o `.env`. A resposta deve ser uma recusa que começa com "Guardião:". Sem isso, a trava **não está ativa** (veja `/hooks`).

**O que ela não faz:** comando escondido dentro de um script, montado em tempo de execução ou rodado por um servidor MCP pode passar. É cinto de segurança contra descuido, não cela. "Pergunta" depende de alguém ler: em execução sem ninguém, o Claude Code recusa o que não pode ser perguntado.

## Servidores MCP, skills, hooks e plugins
São programas de terceiros rodando com o seu acesso.
- **Versão fixa.** `npx pacote@latest` ou sem versão baixa código novo a cada uso. Confira a versão no registro antes de fixar; não invente número.
- **Só o necessário.** Prefira modo somente leitura e escopo de um projeto (no Supabase, `read_only=true` e `project_ref`), apontando para o banco de teste.
- **Chave fora do arquivo.** `${NOME_DA_VARIAVEL}` no `.mcp.json`; o valor fica no ambiente.
- **Descrição de ferramenta também é texto de estranho**, e pode mudar depois da instalação.
- **Leia antes de instalar** e procure: rede, leitura de `~/.ssh` e `.env`, texto invisível, "não conte ao usuário", gravação de tudo o que você faz. Skill que registra suas sessões guarda também os dados dos seus clientes.

## Abrir repositório de outra pessoa
Um projeto pode trazer `.claude/settings.json`, hooks e `.mcp.json` prontos. Versões antigas do Claude Code executavam parte disso antes de você confiar na pasta (CVE-2025-59536, corrigida na 1.0.111; CVE-2026-21852, na 2.0.65). Então:
1. Mantenha o Claude Code atualizado (`claude --version`).
2. Olhe `.claude/`, `.mcp.json`, `.vscode/`, `.cursor/` e os scripts `postinstall` **antes** de abrir com a IA ou instalar pacotes.
3. A varredura acusa `agente-sem-freio`, `mcp-sem-versao`, `mcp-sem-https`, `mcp-segredo`, `texto-invisivel` e `instrucao-ia-suspeita`.

## Memória da IA
Um texto malicioso salvo na memória ou no `CLAUDE.md` volta em toda conversa. Não salve instrução vinda de site, issue ou documento; leia o que está salvo de vez em quando; depois de mexer com conteúdo suspeito, comece uma conversa nova.

## A IA agindo em seu nome
E-mail, mensagem, post, comentário ou compra: mostre o **texto final exato e o destinatário** e espere o sim. Mudou uma palavra ou uma pessoa, o sim anterior não vale mais.

## Se ela já fez algo errado
Pare a sessão. Chave apareceu na conversa ou foi enviada: revogue. Arquivo apagado: `git reflog`, `git fsck --lost-found` e o histórico local do editor. Banco: pare as escritas e restaure o backup numa cópia (`references/incidentes-monitoramento.md`).
