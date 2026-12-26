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


def txt_dns(nome):
    """Registros TXT de um nome, via nslookup/dig se existir. Best-effort: nunca levanta erro."""
    exe = shutil.which("dig") or shutil.which("nslookup")
    if not exe:
        return None  # sem resolvedor: não dá para afirmar nada
    cmd = ([exe, "+short", "TXT", nome] if exe.endswith("dig") else [exe, "-type=TXT", nome])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        return None
    txts = re.findall(r'"([^"]*)"', r.stdout)
    return txts if txts else [l for l in r.stdout.splitlines() if "=spf1" in l or "DMARC" in l]


def checar_email(host, add):
    """Dica de autenticação de e-mail do domínio (SPF/DMARC). Best-effort e aproximado."""
    partes = host.split(".")
    dominio = ".".join(partes[-2:]) if len(partes) >= 2 else host
    spf = txt_dns(dominio)
    if spf is None:
        return  # sem resolvedor DNS aqui: confira à mão no domínio que envia e-mail
    if not any("v=spf1" in t for t in spf):
        add("CONFIRMAR", f"Sem SPF em {dominio}: facilita falsificar e-mail seu (confirme no domínio que envia)")
    dmarc = txt_dns("_dmarc." + dominio) or []
    pol = next((t for t in dmarc if "v=DMARC1" in t), "")
    if not pol:
        add("CONFIRMAR", f"Sem DMARC em {dominio}: sem política contra falsificação de e-mail")
    elif re.search(r"p=none", pol):
        add("BAIXA", f"DMARC em {dominio} com p=none (só monitora, não bloqueia falsificação)")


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
