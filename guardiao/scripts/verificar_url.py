#!/usr/bin/env python3
"""Checagem leve de um site publicado: só GET, no máximo ~40 requisições, sem ataque.

Uso: python3 verificar_url.py https://meuapp.com --autorizado

--autorizado confirma que o site é seu ou que você tem permissão do dono.
"""
import argparse
import os
import re
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from varredura import mascarar, segredos_em  # noqa: E402

TETO = 5_000_000
# caminho -> padrão que prova que o arquivo real veio (SPAs devolvem 200 + HTML para tudo)
EXPOSTOS = {
    "/.env": r"(?m)^\s*(?:export\s+)?[A-Z][A-Z0-9_]+\s*=", "/.env.local": r"(?m)^\s*[A-Z][A-Z0-9_]+\s*=",
    "/.env.production": r"(?m)^\s*[A-Z][A-Z0-9_]+\s*=", "/.git/HEAD": r"^ref: refs/|^[0-9a-f]{40}\s*$",
    "/.git/config": r"\[core\]", "/backup.sql": r"(?i)create table|insert into", "/dump.sql": r"(?i)create table|insert into",
    "/phpinfo.php": r"PHP Version", "/.DS_Store": r"Bud1",
    "/.npmrc": r"_authToken\s*=", "/.aws/credentials": r"(?i)aws_secret_access_key", "/.mcp.json": r'"mcpServers"',
    "/docker-compose.yml": r"(?m)^services:", "/.vscode/sftp.json": r'"(?:password|privateKeyPath)"',
}


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def pegar(url, seguir=True, cab=None):
    op = urllib.request.build_opener(*([] if seguir else [SemRedirecionar()]))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (verificacao-de-seguranca)", **(cab or {})})
    try:
        r = op.open(req, timeout=15)
    except urllib.error.HTTPError as e:
        r = e
    corpo = r.read(TETO).decode("utf-8", "replace")
    return r.status if hasattr(r, "status") else r.code, r.headers, corpo, r.geturl() if hasattr(r, "geturl") else url


# Sufixos em que qualquer um registra: "meuapp.com.br" é o domínio, "com.br" não.
SUFIXO2 = {"com", "net", "org", "gov", "edu", "co", "ac", "app", "dev", "eco", "ind", "art", "blog", "adv", "med", "tec"}
HOSPEDAGEM = (".vercel.app", ".netlify.app", ".pages.dev", ".workers.dev", ".github.io", ".web.app", ".firebaseapp.com",
              ".onrender.com", ".fly.dev", ".up.railway.app", ".herokuapp.com", ".lovable.app", ".supabase.co")


def txt_dns(nome):
    """Registros TXT via dig/nslookup. None = não deu para consultar; [] = consultou e não há."""
    exe = shutil.which("dig") or shutil.which("nslookup")
    if not exe:
        return None
    dig = os.path.basename(exe) == "dig"
    try:
        r = subprocess.run([exe, "+noall", "+comments", "+answer", "TXT", nome] if dig else [exe, "-type=TXT", nome],
                           capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    saida = r.stdout + r.stderr
    if re.search(r"timed out|SERVFAIL|REFUSED|no servers|communications error", saida) or (dig and r.returncode):
        return None
    # Um registro longo vem partido em vários trechos entre aspas na mesma linha.
    return ["".join(q) for q in (re.findall(r'"([^"]*)"', l) for l in saida.splitlines()) if q]


def dominios(host):
    """Do host até o domínio registrável, sem chegar a 'com.br'."""
    p = host.lower().strip(".").split(".")
    minimo = 3 if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in SUFIXO2 else 2
    return [".".join(p[i:]) for i in range(len(p) - minimo + 1)]


def checar_email(host, add):
    """SPF e DMARC do domínio do site. Aproximado: o e-mail pode sair de outro domínio."""
    if re.fullmatch(r"[\d.]+|.*:.*", host) or host.endswith(HOSPEDAGEM) or "." not in host:
        return
    nomes = dominios(host)
    spf = [txt_dns(d) for d in nomes]
    dmarc = [txt_dns("_dmarc." + d) for d in nomes]
    if None in spf or None in dmarc:
        print("SPF/DMARC não verificados: consulta DNS indisponível aqui.")
        return
    if not any(t.lower().startswith("v=spf1") for r in spf for t in r):
        add("CONFIRMAR", f"Sem SPF em {nomes[-1]}: facilita falsificar e-mail seu (confirme no domínio que envia)")
    pol = next((t for r in dmarc for t in r if t.lower().startswith("v=dmarc1")), "")
    if not pol:
        add("CONFIRMAR", f"Sem DMARC em {nomes[-1]}: sem política contra falsificação de e-mail")
    elif re.search(r"(?i);\s*p\s*=\s*none", pol):
        add("BAIXA", f"DMARC em {nomes[-1]} com p=none (só monitora, não bloqueia falsificação)")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("url")
    a.add_argument("--autorizado", action="store_true")
    o = a.parse_args()
    if not o.autorizado:
        a.error("confirme com --autorizado que o site é seu ou que você tem permissão do dono")
    u = urllib.parse.urlsplit(o.url)
    if u.scheme not in ("http", "https") or not u.netloc:
        a.error("informe a URL completa, ex.: https://meuapp.com")
    achados = []
    add = lambda s, m: achados.append((s, m))
    try:
        st, h, html, final = pegar(o.url)
    except (urllib.error.URLError, ssl.SSLError, OSError) as e:
        sys.exit(f"Não consegui acessar {o.url}: {e}. Nada foi verificado.")
    if st >= 400:
        sys.exit(f"{o.url} respondeu {st} (bloqueio, proteção ou erro). Nada foi verificado.")
    fu = urllib.parse.urlsplit(final)
    base = f"{fu.scheme}://{fu.netloc}"
    local = fu.hostname in ("localhost", "127.0.0.1", "::1")

    if fu.scheme != "https" and not local:
        add("ALTA", "Site servido sem HTTPS")
    elif not local:
        try:
            s, hh, _, _ = pegar(f"http://{fu.netloc}/", seguir=False)
            if not (300 <= s < 400 and hh.get("Location", "").startswith("https")):
                add("MEDIA", f"HTTP não redireciona para HTTPS (status {s})")
        except OSError:
            pass
        if not h.get("Strict-Transport-Security"):
            add("MEDIA", "Sem Strict-Transport-Security (HSTS)")
    csp = h.get("Content-Security-Policy", "")
    if not csp:
        add("MEDIA", "Sem Content-Security-Policy (segunda barreira contra XSS)")
    if not h.get("X-Frame-Options") and "frame-ancestors" not in csp:
        add("MEDIA", "Pode ser aberto dentro de outro site (clickjacking)")
    if (h.get("X-Content-Type-Options") or "").lower() != "nosniff":
        add("BAIXA", "Sem X-Content-Type-Options: nosniff")
    if not h.get("Referrer-Policy"):
        add("BAIXA", "Sem Referrer-Policy")
    for c in h.get_all("Set-Cookie") or []:
        nome = c.split("=", 1)[0]
        falta = [f for f in ("Secure", "HttpOnly", "SameSite") if not re.search(rf";\s*{f}", c, re.I)]
        if falta:
            add("CONFIRMAR", f"Cookie '{nome}' sem {', '.join(falta)} (grave se for de sessão)")

    for cam, rx in EXPOSTOS.items():
        try:
            s, hh, corpo, _ = pegar(base + cam, seguir=False)
        except OSError:
            continue
        if s == 200 and "<html" not in corpo[:2000].lower() and re.search(rx, corpo):
            add("CRITICA", f"Arquivo exposto: {cam} (tire do ar e troque todas as chaves)")

    scripts = []
    for m in re.finditer(r"""(?:src|href)=["']([^"']+\.m?js(?:\?[^"']*)?)["']""", html):
        j = urllib.parse.urljoin(final, m.group(1))
        if urllib.parse.urlsplit(j).netloc == fu.netloc and j not in scripts:
            scripts.append(j)
    textos = [("página inicial", html)]
    mapa = False
    for j in scripts[:20]:
        try:
            s, _, corpo, _ = pegar(j)
        except OSError:
            continue
        if s != 200:
            continue
        textos.append((urllib.parse.urlsplit(j).path, corpo))
        m = re.search(r"//# sourceMappingURL=(?!data:)(\S+)\s*$", corpo)
        if m and not mapa:
            try:
                s, _, c, _ = pegar(urllib.parse.urljoin(j, m.group(1)))
                if s == 200 and '"mappings"' in c:
                    mapa = True
                    add("BAIXA", "Source maps públicos: o código original pode ser lido")
            except OSError:
                pass
    vistos = set()
    for onde, t in textos:
        for _, tipo, v in segredos_em(t):
            if v not in vistos:
                vistos.add(v)
                add("CRITICA", f"{tipo} no código do navegador ({onde}): {mascarar(v)}")

    # Só a página inicial é testada; APIs precisam ser testadas à parte.
    try:
        _, hh, _, _ = pegar(final, cab={"Origin": "https://origem-nao-confiavel.example"})
        if hh.get("Access-Control-Allow-Origin") == "https://origem-nao-confiavel.example":
            grave = (hh.get("Access-Control-Allow-Credentials") or "").lower() == "true"
            add("ALTA" if grave else "MEDIA", "CORS aceita qualquer origem" + (" com credenciais" if grave else ""))
    except OSError:
        pass

    if not local and fu.hostname:
        checar_email(fu.hostname, add)

    peso = ["CRITICA", "ALTA", "MEDIA", "BAIXA", "CONFIRMAR"]
    for s, m in sorted(achados, key=lambda x: peso.index(x[0])):
        print(f"[{s}] {m}")
    print(f"\n{base}: {len(achados)} achado(s); {len(textos) - 1} de {len(scripts)} arquivos JS lidos.")
    print("Não testa login, permissões entre usuários, banco nem APIs.")


if __name__ == "__main__":
    main()
