#!/usr/bin/env python3
"""Prova quem acessa o quê: repete as mesmas requisições como visitante, usuário A, usuário B...

Uso: python3 testar_acesso.py casos.json --autorizado

casos.json:
{
  "base": "http://localhost:3000",
  "atores": {
    "visitante": {},
    "maria": {"Authorization": "Bearer ${TOKEN_MARIA}"},
    "joao":  {"Cookie": "${COOKIE_JOAO}"}
  },
  "casos": [
    {"nome": "pedido da Maria", "metodo": "GET", "caminho": "/api/pedidos/123",
     "permitidos": ["maria"], "nao_pode_conter": ["maria@teste.com"]}
  ]
}

Use contas de TESTE. Credenciais vêm de variáveis de ambiente, nunca do arquivo.
Métodos que alteram dados só rodam em localhost, ou com --permitir-escrita em ambiente de teste.
Permitido = resposta 2xx. Negado = 401, 403, 404, 405 ou redirecionamento. Outros códigos são inconclusivos.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request


class SemRedirecionar(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


ABRIR = urllib.request.build_opener(SemRedirecionar())


def env(v):
    def troca(m):
        if not os.environ.get(m.group(1)):
            sys.exit(f"Defina a variável de ambiente {m.group(1)}")
        return os.environ[m.group(1)]
    return re.sub(r"\$\{(\w+)\}", troca, v)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("arquivo")
    a.add_argument("--autorizado", action="store_true")
    a.add_argument("--permitir-escrita", action="store_true")
    o = a.parse_args()
    if not o.autorizado:
        a.error("confirme com --autorizado que o sistema é seu ou que você tem permissão do dono")
    with open(o.arquivo, encoding="utf-8") as f:
        c = json.load(f)
    base = c["base"].rstrip("/")
    host = urllib.parse.urlsplit(base).hostname
    local = host in ("localhost", "127.0.0.1", "::1")
    atores = {n: {k: env(v) for k, v in h.items()} for n, h in c["atores"].items()}
    falhas = duvidas = 0
    for caso in c["casos"]:
        metodo = caso.get("metodo", "GET").upper()
        if set(caso["permitidos"]) - set(atores):
            sys.exit(f"Caso '{caso['nome']}': 'permitidos' cita ator inexistente")
        if not caso["caminho"].startswith("/"):
            sys.exit(f"Caso '{caso['nome']}': 'caminho' deve começar com /")
        if metodo not in ("GET", "HEAD") and not (local or o.permitir_escrita):
            print(f"PULADO  {caso['nome']}: {metodo} altera dados; use ambiente de teste e --permitir-escrita")
            duvidas += 1
            continue
        corpo = json.dumps(caso["corpo"]).encode() if "corpo" in caso else None
        # quem não pode vai primeiro: um DELETE permitido apagaria o alvo e esconderia a falha
        for ator in sorted(atores, key=lambda n: n in caso["permitidos"]):
            cab = {**({"Content-Type": "application/json"} if corpo else {}), **atores[ator]}
            try:
                with ABRIR.open(urllib.request.Request(base + caso["caminho"], corpo, cab, method=metodo), timeout=15) as r:
                    st, t = r.status, r.read(2_000_000).decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                st, t = e.code, e.read(2_000_000).decode("utf-8", "replace")
            except OSError as e:
                print(f"DÚVIDA  {caso['nome']} como {ator}: sem resposta ({e})")
                duvidas += 1
                continue
            pode = ator in caso["permitidos"]
            passou, negou = 200 <= st < 300, st in (401, 403, 404, 405) or 300 <= st < 400
            vazou = not pode and any(x in t for x in caso.get("nao_pode_conter", []))
            if vazou:
                res, falhas = "FALHA  ", falhas + 1
            elif not passou and not negou:
                res, duvidas = "DÚVIDA ", duvidas + 1
            elif passou != pode:
                res, falhas = "FALHA  ", falhas + 1
            else:
                res = "ok     "
            obs = " e devolveu dado que não podia" if vazou else ""
            print(f"{res} {caso['nome']} como {ator}: {st}, esperado {'permitir' if pode else 'negar'}{obs}")
    print(f"\n{falhas} falha(s), {duvidas} inconclusivo(s).")
    sys.exit(1 if falhas else 2 if duvidas else 0)


if __name__ == "__main__":
    main()
