#!/usr/bin/env python3
"""Trava para a IA que programa (hook PreToolUse do Claude Code).

Olha cada ação ANTES de ela acontecer e responde:
  nega      o que quase nunca é intencional: apagar a pasta pessoal, ler o .env, pular o pre-commit.
  pergunta  o que pode estar certo, mas quem decide é você: apagar pasta, forçar push, publicar, mexer no banco.
Todo o resto passa sem atraso e segue as permissões normais.

Não grava nada, não usa a rede e não mostra segredo. Instalação: references/ia-que-programa.md.
É um cinto de segurança contra descuido, não uma jaula: comando montado em tempo de execução, ou
escondido dentro de um script, passa. Para conteúdo não confiável, use também sandbox ou contêiner.
"""
import json
import os
import re
import shlex
import sys

# Pastas que se refazem com um comando: apagar é rotina.
REFAZ = {"node_modules", "dist", "build", "out", ".next", ".turbo", ".cache", "coverage", "__pycache__", ".venv", "venv",
         ".pytest_cache", ".svelte-kit", ".nuxt", ".output", ".expo", ".parcel-cache", ".vite", "test-results", "playwright-report"}
RAIZ = re.compile(r"^(?:/|~|\$\{?HOME\}?|\.|\.\.|/(?:home|Users|root|etc|usr|var|bin|opt)|/(?:home|Users)/[^/]+|[A-Za-z]:|"
                  r"\$env:USERPROFILE)(?:/+\*?)?$|^(?:\./|/)?\*$", re.I)
ENV = re.compile(r"(?:^|[/=@:])(?:\.env(?:\.[\w.-]+)?|\.dev\.vars(?:\.[\w.-]+)?)$", re.I)
ENV_MODELO = re.compile(r"\.(?:example|sample|template|exemplo|dist)$", re.I)
COFRE = re.compile(r"(?:^|/)(?:\.ssh/(?!.*\.pub$|known_hosts$|config$).+|\.aws/credentials|\.netrc|\.pgpass|\.git-credentials|"
                   r"(?:service-account|credentials)[\w.-]*\.json|[\w.-]+\.(?:p12|pfx|jks|keystore)|id_(?:rsa|ed25519|ecdsa))$", re.I)
# Arquivos que afrouxam uma verificação ou mandam na própria IA.
GUARDAS = re.compile(r"(?:^|/)(?:\.claude/(?:settings(?:\.local)?\.json|hooks/.+)|\.mcp\.json|\.guardiao/.+|\.gitleaks\.toml|\.gitleaksignore|"
                     r"\.husky/.+|\.git/hooks/.+|\.pre-commit-config\.yaml|lefthook\.ya?ml|\.eslintignore|\.semgrepignore|"
                     r"\.eslintrc[\w.]*|(?:eslint|biome|prettier)\.config\.\w+|biome\.jsonc?)$", re.I)
SQL_RUIM = [
    (re.compile(r"\bdrop\s+(?:table|database|schema|column|user|role)\b", re.I), "apaga tabela, coluna ou banco"),
    (re.compile(r"\btruncate\b(?!\s*\()", re.I), "esvazia uma tabela inteira"),
    (re.compile(r"\bdelete\s+from\s+[\w.\"`]+\s*(?:;|$|\\)(?!.*\bwhere\b)", re.I), "apaga TODAS as linhas (sem WHERE)"),
    (re.compile(r"\bupdate\s+[\w.\"`]+\s+set\b(?:(?!\bwhere\b)[^;])*(?:;|$)", re.I), "altera TODAS as linhas (sem WHERE)"),
    (re.compile(r"\bdisable\s+row\s+level\s+security\b", re.I), "desliga a proteção de linhas (RLS)"),
    (re.compile(r"\bgrant\s+[^;]*\bto\s+[^;]*\banon\b", re.I), "dá permissão a visitante sem login"),
]
BANCO = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "mongosh", "supabase", "wrangler", "turso", "duckdb"}
LEITORES = {"cat", "less", "more", "head", "tail", "bat", "batcat", "grep", "egrep", "rg", "awk", "sed", "strings", "xxd", "od", "base64",
            "nl", "tac", "cut", "sort", "get-content", "gc", "type", "curl", "scp", "rsync", "nc"}
PREFIXO = {"sudo", "env", "command", "nohup", "time", "exec", "doas", "nice", "xargs", "builtin"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
RODA_PACOTE = {"npx", "bunx", "pnpx"}


class Decisao(Exception):
    def __init__(self, tipo, motivo):
        super().__init__(motivo)
        self.tipo, self.motivo = tipo, motivo


def nega(m):
    raise Decisao("deny", m)


def pergunta(m):
    raise Decisao("ask", m)


def eh_env(p):
    return bool(ENV.search(p)) and not ENV_MODELO.search(p)


def eh_segredo(p):
    return eh_env(p) or bool(COFRE.search(p))


def tirar_heredoc(cmd):
    """Separa o corpo dos heredocs: é texto, a não ser que alimente um shell ou um banco."""
    corpos = []
    rx = re.compile(r"<<-?\s*(['\"]?)([\w.-]+)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2[ \t]*(?=\n|$)|$)", re.S)

    def troca(m):
        inicio = cmd.rfind("\n", 0, m.start()) + 1
        corpos.append((cmd[inicio:m.start()] + m.group(3), m.group(4)))
        return m.group(3) + "\n"
    return rx.sub(troca, cmd), corpos


def pedacos(cmd):
    """Divide em comandos simples: [(palavras, separador que veio antes)]. Texto entre aspas continua uma palavra só."""
    cmd = cmd.replace("\\\n", " ")
    lex = shlex.shlex(cmd.replace("\n", " ; "), posix=True, punctuation_chars=";|&()<>")
    lex.whitespace_split, lex.commenters = True, ""
    try:
        toks = list(lex)
    except ValueError:  # aspas abertas: melhor analisar aproximado do que deixar passar
        toks = re.findall(r"[;|&()<>]+|[^\s;|&()<>'\"]+", cmd)
    saida, atual, sep = [], [], ""
    for t in toks:
        if re.fullmatch(r"[;|&()]+", t):
            if atual:
                saida.append((atual, sep))
            atual, sep = [], t
        else:
            atual.append(t)
    if atual:
        saida.append((atual, sep))
    return saida


def tem(args, curta, longa=""):
    """A opção está presente? Aceita juntas (-rf) e a forma longa."""
    return any((curta and re.fullmatch(r"-[A-Za-z]+", a) and curta in a[1:]) or (longa and (a == longa or a.startswith(longa + "="))) for a in args)


def comando(cmd, fundo=0):
    if fundo > 4 or not cmd.strip():
        return
    limpo, corpos = tirar_heredoc(cmd)
    for linha, corpo in corpos:
        nomes = {os.path.basename(p) for ws, _ in pedacos(linha) for p in ws}
        if nomes & SHELLS:
            comando(corpo, fundo + 1)
        if nomes & BANCO:
            sql(corpo)
    # $(...) e `...` também rodam, inclusive dentro de aspas duplas; entre aspas simples são só texto.
    sem_simples = re.sub(r"'[^']*'", "''", limpo) if '"' not in limpo else limpo
    for m in re.finditer(r"\$\(([^()]*(?:\([^()]*\)[^()]*)*)\)|`([^`]+)`", sem_simples):
        comando(m.group(1) or m.group(2) or "", fundo + 1)
    partes = pedacos(limpo)
    baixou = False
    for ws, sep in partes:
        while ws and (re.match(r"^\w+=", ws[0]) or os.path.basename(ws[0]) in PREFIXO or (ws[0].startswith("-") and len(ws) > 1)):
            if ws[0].lower().startswith("husky=0"):
                nega("Isso desliga as verificações do commit. Corrija o que elas acusam.")
            ws = ws[1:]
        if not ws:
            continue
        nome = os.path.basename(ws[0].replace("\\", "/")).lower().removesuffix(".exe")
        if sep.startswith("|") and baixou and (nome in SHELLS or nome in {"python", "python3", "node", "iex", "invoke-expression"}):
            pergunta("Baixa um programa da internet e executa direto, sem ninguém ler. Prefira baixar, abrir o arquivo e só então rodar.")
        baixou = nome in {"curl", "wget", "iwr", "irm", "invoke-webrequest"} or (baixou and sep.startswith("|"))
        simples(nome, ws[1:], fundo)


def simples(nome, args, fundo):
    a = " ".join(args)
    # escrever por redirecionamento em arquivo que é uma guarda, ou ler segredo com "<"
    for i, t in enumerate(args[:-1]):
        if re.fullmatch(r"\d*>+&?|>+\|?", t) and GUARDAS.search(args[i + 1]):
            pergunta(f"Altera {args[i + 1]}, que controla as proteções do projeto.")
        if t == "<" and eh_segredo(args[i + 1]):
            nega(MSG_SEGREDO)
    if nome in SHELLS and "-c" in args[:-1]:
        comando(args[args.index("-c") + 1], fundo + 1)
    elif nome == "eval":
        comando(a, fundo + 1)
    if nome in {"tee", "mv", "cp", "rm", "truncate"} or (nome in {"sed", "perl"} and re.search(r"(?:^|\s)-\w*i", a)):
        for p in args:
            if GUARDAS.search(p):
                pergunta(f"Altera {p}, que controla as proteções do projeto.")
    if nome in LEITORES:
        # No grep o primeiro argumento é o que se procura; citar ".env" ali não abre o arquivo.
        alvos = [x for x in args if not x.startswith("-") or "=" in x or "@" in x]
        if nome in {"grep", "egrep", "rg", "awk", "sed"} and not tem(args, "e", "--regexp"):
            alvos = alvos[1:]
        if any(eh_segredo(x) for x in alvos) and not (nome == "grep" and (tem(args, "q", "--quiet") or tem(args, "c", "--count"))):
            nega(MSG_SEGREDO)

    if nome in {"rm", "remove-item", "ri", "rmdir", "del", "rd"}:
        apagar(nome, args)
    elif nome == "find" and ("-delete" in args or re.search(r"-exec(?:dir)?\s+(?:\S*/)?rm\b", a)):
        pergunta("Apaga todos os arquivos que a busca encontrar. Veja a lista antes, rodando sem apagar.")
    elif nome in {"dd", "shred", "mkfs"} or nome.startswith("mkfs."):
        if nome != "dd" or re.search(r"\bof=/dev/(?!null|stdout)", a):
            nega("Grava por cima do disco e não tem volta. Se for mesmo necessário, rode você.")
    elif nome == "chmod" and re.search(r"(?:^|\s)0?777(?:\s|$)|a\+rwx", a):
        pergunta("Libera leitura e escrita para qualquer usuário da máquina.")
    elif nome == "git":
        git(args, a)
    elif nome in BANCO:
        banco(nome, args, a)
    elif nome == "gh":
        if re.match(r"repo\s+delete|release\s+delete|secret\s+delete", a):
            pergunta("Apaga algo no GitHub, e pode não ter volta.")
        if re.match(r"repo\s+(?:edit|create)", a) and re.search(r"--public\b|--visibility[ =]public", a):
            pergunta("Deixa o repositório PÚBLICO, com todo o histórico. Rode antes a varredura com --publico --historico.")
    elif nome in {"docker", "podman", "docker-compose"} and re.search(
            r"system\s+prune|volume\s+(?:rm|prune)|(?:^|\s)down\b.*(?:\s-\w*v\b|--volumes)", a):
        pergunta("Apaga volumes do Docker, onde ficam os dados do banco local.")
    elif nome in {"kubectl", "terraform", "tofu", "pulumi"} and re.search(r"(?:^|\s)(?:delete|destroy|drain)\b", a):
        pergunta("Destrói recursos do servidor ou da nuvem.")
    elif nome in {"vercel", "netlify", "firebase", "fly", "flyctl", "railway", "eas"}:
        if re.search(r"--prod\b|(?:^|\s)(?:deploy|promote)\b", a) and not re.search(r"--dry-run", a) and not (
                nome == "netlify" and "--prod" not in a) and not (nome == "vercel" and not re.search(r"--prod|promote", a)):
            pergunta("Publica no ar, para os seus usuários.")
        if re.search(r"(?:^|\s)(?:rm|remove|destroy|delete)\b|env\s+rm\b", a):
            pergunta("Remove algo da hospedagem.")
        if re.search(r"(?:^|\s)env\s+pull\b", a):
            pergunta("Baixa para esta máquina as chaves guardadas na hospedagem.")
    elif nome in {"npm", "pnpm", "yarn", "bun", "cargo", "twine"} | RODA_PACOTE:
        pacotes(nome, args, a, fundo)
    elif nome in {"prisma", "drizzle-kit", "sequelize", "knex"}:
        orm(nome, a)
    elif nome == "crontab" and tem(args, "r"):
        pergunta("Apaga todas as tarefas agendadas.")


MSG_SEGREDO = ("Esse arquivo guarda chaves, e o conteúdo iria parar na conversa. Para saber quais variáveis existem, use o "
               ".env.example ou veja no código os nomes usados; para testar, deixe o próprio app ler o arquivo.")


def apagar(nome, args):
    alvos = [x.replace("\\", "/") for x in args if not x.startswith("-") and not (nome in {"del", "rd", "rmdir"} and re.fullmatch(r"/[a-zA-Z]", x))]
    if any(re.match(r"-{1,2}no-preserve-root", x) for x in args):
        nega("Apagaria o computador inteiro.")
    rec = (nome in {"rm"} and (tem(args, "r", "--recursive") or tem(args, "R"))) or any(re.fullmatch(r"-rec\w*|-r|/s", x, re.I) for x in args)
    if not rec:
        if any(eh_segredo(x) for x in alvos):
            pergunta("Apaga um arquivo de chaves. Você tem outra cópia delas?")
        return
    for x in alvos:
        if RAIZ.match(x):
            nega(f"Apagaria tudo em '{x}'. Diga a pasta exata; se for isso mesmo, rode você.")
        if re.search(r"\$\{?\w+\}?/", x) and not re.match(r"\$\{?(?:TMPDIR|RUNNER_TEMP)\b", x) or re.fullmatch(r"\$\{?\w+\}?", x):
            pergunta(f"Apaga '{x}'. Se essa variável estiver vazia, o alvo vira outra pasta.")
    if alvos and all(os.path.basename(x.rstrip("/*")) in REFAZ for x in alvos):
        return
    if alvos and all(re.match(r"/tmp/[^/*]+|\$\{?(?:TMPDIR|RUNNER_TEMP)\}?/[^/*]+", x) and ".." not in x for x in alvos):
        return
    pergunta("Apaga em definitivo, sem lixeira: " + (", ".join(alvos)[:200] or "(alvo não identificado)"))


def git(args, a):
    # opções globais: git -C pasta -c chave=valor comando
    while args and args[0].startswith("-"):
        if args[0] == "-c" and len(args) > 1 and args[1].lower().startswith("core.hookspath"):
            nega("Isso desliga as verificações do commit. Corrija o que elas acusam.")
        args = args[2:] if args[0] in {"-C", "-c", "--git-dir", "--work-tree"} else args[1:]
    if not args:
        return
    sub, r = args[0], args[1:]
    if sub in {"commit", "push", "merge", "rebase", "am"} and ("--no-verify" in r or (sub == "commit" and any(
            re.fullmatch(r"-[aqsv]*n[aqsv]*m?", x) for x in r))):
        nega("Isso pula as verificações (segredos, testes). Corrija o que elas acusam; se for alarme falso, justifique na baseline.")
    if sub == "config" and any(x.lower() == "core.hookspath" for x in r) and "--get" not in r:
        pergunta("Muda de onde vêm as verificações do commit, e pode desligá-las.")
    if sub == "push":
        if any(x == "--force" or x.startswith("--force-with-lease") or x.startswith("+") for x in r) or tem(r, "f"):
            pergunta("Força o envio e pode apagar commits que só existem no GitHub.")
        if "--delete" in r or tem(r, "d") or any(re.match(r"^:\S", x) for x in r) or "--mirror" in r:
            pergunta("Apaga uma branch ou tag no GitHub.")
    elif sub == "reset" and "--hard" in r:
        pergunta("Descarta tudo que ainda não foi commitado. Para guardar antes: git stash -u")
    elif sub == "clean" and tem(r, "f", "--force") and not tem(r, "n", "--dry-run"):
        pergunta("Apaga arquivos que o git não guarda" + (" (inclusive o .env)" if tem(r, "x") or tem(r, "X") else "") + ". Veja antes com: git clean -n")
    elif (sub == "checkout" and ("." in r or ("--" in r and "-b" not in r) or tem(r, "f", "--force"))) or (
            sub == "restore" and not ("--staged" in r and "--worktree" not in r)) or (sub == "switch" and "--discard-changes" in r):
        pergunta("Descarta mudanças que ainda não foram commitadas.")
    elif sub == "branch" and (tem(r, "D") or ("--delete" in r and "--force" in r)):
        pergunta("Apaga uma branch mesmo com trabalho que não foi juntado.")
    elif sub == "stash" and r[:1] in (["drop"], ["clear"]):
        pergunta("Apaga trabalho guardado no stash.")
    elif sub in {"filter-branch", "filter-repo"} or (sub == "reflog" and "expire" in r):
        pergunta("Reescreve o histórico do projeto.")
    elif sub == "add" and any(eh_segredo(x) for x in r):
        nega("Colocaria um arquivo de chaves no git, e quem vê o repositório veria as chaves. Ponha no .gitignore.")


def sql(t):
    sem_coment = re.sub(r"--[^\n]*|/\*.*?\*/", " ", t, flags=re.S)
    for trecho in sem_coment.split(";"):
        for rx, o_que in SQL_RUIM:
            if rx.search(trecho.strip() + ";"):
                pergunta(f"Comando de banco que {o_que}. Confira se é o banco de teste e se há backup.")


def banco(nome, args, a):
    if nome == "supabase":
        if re.search(r"\bdb\s+reset\b", a) and re.search(r"--linked|--db-url", a):
            pergunta("Zera o banco remoto e apaga todos os dados dele.")
        if re.search(r"\bdb\s+push\b", a) and "--dry-run" not in a and "--local" not in a:
            pergunta("Altera o banco que está no ar. Veja antes com --dry-run.")
        if re.search(r"\b(?:projects|branches|functions|secrets)\s+(?:delete|unset)\b", a):
            pergunta("Remove algo do projeto Supabase.")
        if re.search(r"\bfunctions\s+deploy\b", a):
            pergunta("Publica no ar, para os seus usuários.")
    if nome == "wrangler" and "--dry-run" not in a:
        if re.search(r"(?:^|\s)(?:deploy|publish)\b", a):
            pergunta("Publica no ar, para os seus usuários.")
        if re.search(r"(?:^|\s)(?:delete|rollback)\b", a):
            pergunta("Remove ou troca o que está publicado.")
        if re.search(r"\bd1\s+(?:execute|migrations\s+apply)\b.*--remote", a):
            pergunta("Altera o banco que está no ar.")
    if re.search(r"dropDatabase\(|\.drop\(\)|deleteMany\(\s*(?:\{\s*\})?\s*\)", a):
        pergunta("Apaga dados do MongoDB em massa.")
    for x in args:
        sql(x)


def pacotes(nome, args, a, fundo):
    if nome in {"npm", "pnpm", "yarn", "bun", "cargo", "twine"} and args[:1] and args[0] in {"publish", "unpublish", "upload"} and "--dry-run" not in a:
        pergunta("Publica (ou retira) um pacote que qualquer pessoa pode baixar.")
    # atalhos do package.json: o comando perigoso fica lá dentro, então vale o nome do atalho
    if nome in {"npm", "pnpm", "yarn", "bun"}:
        nomes = [x for x in args if not x.startswith("-")]
        atalho = nomes[1] if nomes[:1] and nomes[0] in {"run", "run-script"} and len(nomes) > 1 else nomes[0] if nomes and nome != "npm" else ""
        if re.search(r"(?:^|[:_-])(?:deploy|publish|publicar|release)(?:$|[:_-])", atalho, re.I) and "--dry-run" not in a:
            pergunta(f"O atalho '{atalho}' parece publicar no ar, para os seus usuários.")
    # npx/pnpm dlx/yarn/bun x <programa>: olhar o programa que vai rodar
    i = 0 if nome in RODA_PACOTE else 1 if args[:1] and args[0] in {"exec", "dlx", "x"} else None
    if i is None and nome in {"pnpm", "yarn", "bun"} and args and re.sub(r"@.*", "", args[0]) in {"supabase", "wrangler", "vercel", "prisma", "drizzle-kit", "netlify", "firebase"}:
        i = 0
    if i is not None:
        resto = args[i:]
        while resto and resto[0].startswith("-"):
            resto = resto[2:] if resto[0] in {"-p", "--package", "-c"} else resto[1:]
        if resto:
            simples(re.sub(r"(?<=.)@.*$", "", os.path.basename(resto[0])), resto[1:], fundo + 1)


def orm(nome, a):
    if re.search(r"migrate\s+reset|--accept-data-loss|--force-reset|db:drop|migrate:rollback", a):
        pergunta("Pode apagar dados do banco configurado no .env. Confira se é o de teste.")
    if re.search(r"migrate\s+deploy", a):
        pergunta("Aplica mudanças no banco configurado no .env. Confira qual é.")


def segredo_no_texto(texto):
    """Com a varredura do guardião instalada na MESMA pasta-mãe desta trava, barra chave verdadeira no código.

    Nunca procura a partir do projeto aberto: numa instalação para todos os projetos, isso executaria
    um varredura.py plantado por um repositório desconhecido."""
    # <projeto>/.claude/hooks/trava-ia.py -> <projeto>/.guardiao/varredura.py
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    pasta = os.path.join(base, ".guardiao")
    if not os.path.isfile(os.path.join(pasta, "varredura.py")):
        return None
    sys.dont_write_bytecode = True
    sys.path.insert(0, pasta)
    try:
        from varredura import segredos_em
        return next((tipo for _, tipo, _ in segredos_em(texto)), None)
    except Exception:
        return None
    finally:
        sys.path.remove(pasta)


def textos(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from textos(x)
    elif isinstance(v, list):
        for x in v:
            yield from textos(x)


def avaliar(ferramenta, dados):
    """Devolve (decisão, motivo) ou None quando não há nada a dizer."""
    try:
        caminho = str(dados.get("file_path") or dados.get("notebook_path") or dados.get("path") or "").replace("\\", "/")
        if ferramenta in {"Bash", "PowerShell"}:
            cmd = str(dados.get("command") or "")
            comando(cmd.replace("\\", "/") if ferramenta == "PowerShell" else cmd)
        elif ferramenta in {"Read", "Grep"}:
            if eh_segredo(caminho):
                nega(MSG_SEGREDO)
        elif ferramenta in {"Edit", "MultiEdit", "Write", "NotebookEdit"}:
            if GUARDAS.search(caminho):
                pergunta(f"Altera {os.path.basename(caminho)}, que controla as proteções do projeto. Ele está sendo afrouxado para um erro sumir?")
            if not eh_env(caminho):
                tipo = segredo_no_texto("\n".join(t for k, v in dados.items() if not k.startswith("old") for t in textos(v)))
                if tipo:
                    nega(f"{tipo} escrita no código. Ponha no .env e leia por variável de ambiente.")
        elif ferramenta.startswith("mcp__"):
            if re.search(r"sql|query|migration|database", ferramenta, re.I):
                for t in textos(dados):
                    sql(t)
            if re.search(r"__(?:delete|drop|destroy|remove|reset|pause)_", ferramenta, re.I):
                pergunta("Remove ou desliga algo num serviço conectado.")
    except Decisao as d:
        return d.tipo, d.motivo
    return None


def main():
    try:
        e = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        r = avaliar(e.get("tool_name") or "", e.get("tool_input") or {})
    except Exception:  # na dúvida, pergunta: trava que falha calada não protege
        r = ("ask", "A trava não conseguiu analisar esta ação. Leia com atenção antes de aprovar.")
    if r:
        saida = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": r[0],
                                        "permissionDecisionReason": "Guardião: " + r[1]}}
        sys.stdout.buffer.write(json.dumps(saida, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    main()
