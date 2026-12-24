#!/usr/bin/env python3
"""Procura sinais de abuso em logs HTTP e monta a linha do tempo. Somente leitura, sem rede.

Uso: python3 analisar_logs.py ARQUIVO... [--ip 1.2.3.4 | --usuario ID] [--limite 50]

Aceita log combinado (Nginx/Apache) e JSON por linha ou lista JSON (Vercel, Cloudflare, Supabase...).
--ip/--usuario imprime a linha do tempo daquele ator. Valores de query string são ocultados.
"""
import argparse
import collections
import datetime as dt
import json
import re
import sys

COMB = re.compile(r'^(\S+) \S+ (\S+) \[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3})')
CAMPOS = {
    "ip": ("ip", "clientIp", "client_ip", "ClientIP", "remote_addr", "remoteAddr", "cf_connecting_ip"),
    "quem": ("userId", "user_id", "usuario_id", "sub", "auth_user"),
    "quando": ("timestamp", "time", "ts", "datetime", "EdgeStartTimestamp", "timestampInMs", "created_at"),
    "metodo": ("method", "requestMethod", "ClientRequestMethod"),
    "caminho": ("path", "requestPath", "url", "ClientRequestURI", "ClientRequestPath", "uri"),
    "status": ("status", "statusCode", "status_code", "responseStatusCode", "EdgeResponseStatus"),
}
LOGIN = re.compile(r"(?i)/(?:login|signin|sign-in|entrar|token|otp|verify|recover|session)\b")
SONDA = re.compile(r"(?i)/\.(?:env|git|aws|ssh)|wp-login|wp-admin|phpmyadmin|xmlrpc\.php|/etc/passwd|\.\./|union(?:\s|\+|%20)+select|<script|%3Cscript|\.sql\b")
ID = re.compile(r"/(\d+|[0-9a-fA-F]{8}-[0-9a-fA-F-]{27})(?=/|$)")


def data(v):
    try:
        if isinstance(v, (int, float)) or str(v).isdigit():
            v = float(v)
            while v > 1e11:  # ms, us, ns
                v /= 1000
            return dt.datetime.fromtimestamp(v, dt.timezone.utc)
        try:
            d = dt.datetime.strptime(str(v), "%d/%b/%Y:%H:%M:%S %z")
        except ValueError:
            d = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def achatar(o, s=None):
    s = {} if s is None else s
    for k, v in o.items():
        if isinstance(v, dict):
            achatar(v, s)
        else:
            s.setdefault(k, v)
    return s


def de_json(o):
    o = achatar(o)
    e = {c: next((o[n] for n in ns if o.get(n) not in (None, "")), None) for c, ns in CAMPOS.items()}
    try:
        e["status"] = int(e["status"])
    except (TypeError, ValueError):
        return None
    e["quando"] = data(e["quando"])
    if not e["quando"] or not e["caminho"]:
        return None
    e["caminho"] = re.sub(r"^https?://[^/]+", "", str(e["caminho"])) or "/"
    e["ip"], e["quem"] = str(e["ip"] or "?"), str(e["quem"] or "-")
    return e


def ler(arquivos):
    ev, ruins = [], 0
    for a in arquivos:
        with open(a, encoding="utf-8", errors="replace") as f:
            ini = f.read(1)
            f.seek(0)
            if ini == "[":
                itens = json.load(f)
            else:
                itens = (l for l in f if l.strip())
            for l in itens:
                e = None
                if isinstance(l, dict):
                    e = de_json(l)
                elif l.lstrip().startswith("{"):
                    try:
                        e = de_json(json.loads(l))
                    except ValueError:
                        pass
                elif m := COMB.match(l):
                    e = dict(ip=m[1], quem=m[2], quando=data(m[3]), metodo=m[4], caminho=m[5], status=int(m[6]))
                    e = e if e["quando"] else None
                if e:
                    ev.append(e)
                else:
                    ruins += 1
    return sorted(ev, key=lambda e: e["quando"]), ruins


def exibir(c):
    # tira valores da query e caracteres de controle (o log é texto do atacante)
    c = re.sub(r"=([^&]*)", "=…", c)
    return "".join(x if x.isprintable() else "?" for x in c)[:120]


def pico(tempos, janela=60):
    m = i = 0
    for j, t in enumerate(tempos):
        while (t - tempos[i]).total_seconds() >= janela:
            i += 1
        m = max(m, j - i + 1)
    return m


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("arquivos", nargs="+")
    a.add_argument("--ip")
    a.add_argument("--usuario")
    a.add_argument("--limite", type=int, default=50)
    o = a.parse_args()
    ev, ruins = ler(o.arquivos)
    if not ev:
        sys.exit(f"Nenhum evento reconhecido ({ruins} linhas ignoradas).")
    fmt = lambda t: t.strftime("%d/%m/%Y %H:%M:%S UTC")
    print(f"{len(ev)} eventos, de {fmt(ev[0]['quando'])} a {fmt(ev[-1]['quando'])}. {ruins} linhas não reconhecidas.")
    if o.ip or o.usuario:
        ev = [e for e in ev if (not o.ip or e["ip"] == o.ip) and (not o.usuario or e["quem"] == o.usuario)]
        for e in ev[:o.limite]:
            print(f"{fmt(e['quando'])}  {e['ip']}  {e['quem']}  {e['metodo']} {exibir(e['caminho'])}  {e['status']}")
        print(f"{min(len(ev), o.limite)} de {len(ev)} eventos deste ator.")
        return
    por = collections.defaultdict(list)
    for e in ev:
        por["usuário " + e["quem"] if e["quem"] != "-" else "IP " + e["ip"]].append(e)
    sinais = []
    ipl = collections.defaultdict(list)
    for e in ev:
        if LOGIN.search(e["caminho"]) and e["metodo"] == "POST":
            ipl[e["ip"]].append(e)
    for ip, es in ipl.items():
        ruim = [e for e in es if e["status"] in (400, 401, 403, 422, 429)]
        if len(ruim) >= 10:
            ok = [e for e in es if e["status"] < 400 and e["quando"] > ruim[9]["quando"]]
            sinais.append((3 if ok else 2, f"IP {ip}: {len(ruim)} falhas de login" + (
                f" SEGUIDAS DE SUCESSO em {fmt(ok[0]['quando'])}: possível conta invadida" if ok else "")))
    for quem, es in por.items():
        ids = collections.defaultdict(lambda: ([set(), set()]))
        for e in es:
            c = e["caminho"].split("?")[0]
            if m := ID.search(c):
                rota = ID.sub("/:id", c)
                ids[rota][0].add(m[1])
                if e["status"] < 300:
                    ids[rota][1].add(m[1])
        for rota, (tot, ok) in ids.items():
            if len(tot) >= 20:
                sinais.append((3 if len(ok) >= 20 else 2, f"{quem}: percorreu {len(tot)} IDs em {exibir(rota)}, {len(ok)} com sucesso"))
        s = [e for e in es if SONDA.search(e["caminho"])]
        if s:
            ok = [e for e in s if e["status"] < 300]
            sinais.append((2 if ok else 1, f"{quem}: {len(s)} sondagens, ex. {exibir((ok or s)[0]['caminho'])}" + (
                f"; {len(ok)} responderam 2xx (confira o conteúdo)" if ok else "")))
        p = pico([e["quando"] for e in es])
        if p >= 120:
            sinais.append((2, f"{quem}: pico de {p} requisições em 1 minuto"))
    erros = [e for e in ev if e["status"] >= 500]
    if len(erros) >= 20:
        r = collections.Counter(ID.sub("/:id", e["caminho"].split("?")[0]) for e in erros).most_common(1)[0]
        sinais.append((2, f"{len(erros)} erros 5xx desde {fmt(erros[0]['quando'])}; rota principal {exibir(r[0])} ({r[1]})"))
    for g, t in sorted(sinais, key=lambda x: -x[0])[:o.limite]:
        print(f"[{'BAIXO MEDIO ALTO'.split()[g - 1]}] {t}")
    if not sinais:
        print("Nenhum dos padrões conhecidos apareceu. Isso não prova que não houve abuso.")
    print("Use --ip ou --usuario para a linha do tempo. IP pode ser compartilhado: não trate como identidade.")


if __name__ == "__main__":
    main()
