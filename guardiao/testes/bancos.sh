#!/usr/bin/env bash
# Testa limites e auditorias em bancos reais, em contêineres descartáveis e sem porta aberta.
# Precisa de Docker. Todos rodam em paralelo. Uso: bash testes/bancos.sh [mysql mariadb mongo redis sqlserver sqlite]
set -uo pipefail
A="$(cd "$(dirname "$0")/../assets" && pwd)"; export A
LOG="$(mktemp -d)"; ID="guardiao-teste-$$"; export ID
trap 'for b in mysql mariadb mongo redis sqlserver; do docker rm -f "$ID-$b" >/dev/null 2>&1; done; rm -rf "$LOG"' EXIT
confere() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "ERRO $1: esperado [$3], veio [$2]"; return 1; fi; }
espera() { for _ in $(seq 90); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done; echo "ERRO: não iniciou"; return 1; }
sobe() { docker run -d --rm --network none --name "$ID-$1" -v "$A:/a:ro" "${@:2}" >/dev/null; }

familia_mysql() { # nome imagem cliente
  local n=$1 cli=$3; sobe "$n" -e MYSQL_ROOT_PASSWORD=x -e MARIADB_ROOT_PASSWORD=x -e MYSQL_DATABASE=t "$2" || return 1
  q() { docker exec -i "$ID-$n" "$cli" -uroot -px --protocol=tcp -h127.0.0.1 -N t "$@" 2>/dev/null; }
  espera q -e 'select 1' || return 1
  q <"$A/limites-mysql.sql" && q <"$A/limites-mysql.sql" || { echo "ERRO instalar"; return 1; }
  q -e "create user app@localhost identified by 'x'; grant execute on procedure t.consumir_limite to app@localhost;"
  par() { docker exec "$ID-$n" sh -c "seq $1 | xargs -P 15 -I{} $cli -uroot -px --protocol=tcp -h127.0.0.1 -N t -e \"$2\" 2>/dev/null" | sort | uniq -c | tr -s ' \n' ' '; }
  confere "$n: 40 chamadas, limite 10" "$(par 40 "call consumir_limite('c',10,864000,@p); select @p")" " 30 0 10 1 " &&
  confere "$n: 30 reservas de 100, teto 1000" "$(par 30 "call reservar_cota('ia',100,1000,@p); select @p")" " 20 0 10 1 " &&
  confere "$n: devolver cota" "$(q -e "call reservar_cota('ia',-250,1000,@p); select usado from seg_cotas")" 750 &&
  confere "$n: app usa sem ver a tabela" "$(docker exec "$ID-$n" "$cli" -uapp -px -N t -e "call consumir_limite('a',1,60,@p); select @p; select * from seg_limites" 2>&1 | grep -cE '^1$|denied')" 2 &&
  confere "$n: auditoria acha root remoto" "$(q <"$A/auditoria-mysql.sql" | grep -c 'qualquer lugar.*root@%')" 1
}
t_mysql() { familia_mysql mysql mysql:8.4 mysql; }
t_mariadb() { familia_mysql mariadb mariadb:11 mariadb; }
t_mongo() { # com o driver oficial, em porta local aleatória
  docker run -d --rm --name "$ID-mongo" -p 127.0.0.1::27017 mongo:8 >/dev/null || return 1
  local d; d="$(mktemp -d)"; (cd "$d" && npm init -y && npm i --ignore-scripts mongodb) >/dev/null 2>&1 || { echo "ERRO npm"; return 1; }
  espera docker exec "$ID-mongo" mongosh --quiet --eval 1 || return 1
  local r; r="$(cd "$d" && U="mongodb://$(docker port "$ID-mongo" 27017)" node -e '
    const { MongoClient } = require("mongodb"), g = require(process.env.A + "/limites-mongo.js");
    (async () => {
      const c = await new MongoClient(process.env.U).connect(), db = c.db("t"), n = (k, f) => Promise.all(Array.from({ length: k }, f));
      const a = await n(40, () => g.consumirLimite(db, "c", 10, 864000)), b = await n(30, () => g.reservarCota(db, "ia", 100, 1000));
      console.log(a.filter(Boolean).length, b.filter(Boolean).length); await c.close();
    })()')"; rm -rf "$d"
  confere "mongo: limite e cota simultâneos" "$r" "10 10"
}
t_redis() {
  sobe redis redis:8 || return 1; espera docker exec "$ID-redis" redis-cli ping || return 1
  confere "redis: 40 chamadas, limite 10" "$(docker exec "$ID-redis" sh -c "seq 40 | xargs -P 15 -I{} redis-cli --eval /a/limites-redis.lua c , 10 1000 1" | sort | uniq -c | tr -s ' \n' ' ')" " 30 0 10 1 " &&
  confere "redis: janela expira" "$(docker exec "$ID-redis" redis-cli ttl c | awk '{print ($1>0 && $1<=1000)}')" 1
}
t_sqlserver() {
  sobe sqlserver -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Teste-Local-123' mcr.microsoft.com/mssql/server:2022-latest || return 1
  s() { docker exec -i "$ID-sqlserver" /opt/mssql-tools18/bin/sqlcmd -C -S 127.0.0.1 -U sa -P 'Teste-Local-123' -h -1 -W -b "$@"; }
  espera s -Q 'select 1' || return 1
  s -i /a/limites-sqlserver.sql && s -i /a/limites-sqlserver.sql || { echo "ERRO instalar"; return 1; }
  par() { docker exec "$ID-sqlserver" sh -c "seq $1 | xargs -P 10 -I{} /opt/mssql-tools18/bin/sqlcmd -C -S 127.0.0.1 -U sa -P Teste-Local-123 -h -1 -W -Q \"set nocount on; declare @p bit; $2; select @p\"" | sort | uniq -c | tr -s ' \n' ' '; }
  confere "sqlserver: 40 chamadas, limite 10" "$(par 40 "exec dbo.consumir_limite 'c',10,864000,@p output")" " 30 0 10 1 " &&
  confere "sqlserver: 30 reservas de 100, teto 1000" "$(par 30 "exec dbo.reservar_cota 'ia',100,1000,@p output")" " 20 0 10 1 " &&
  confere "sqlserver: auditoria acha sa" "$(s -i /a/auditoria-sqlserver.sql | grep -c 'Login sa habilitado')" 1
}
t_sqlite() {
  python3 - <<'PY'
import os, re, sqlite3, tempfile, threading
sql = open(os.path.join(os.environ["A"], "limites-sqlite.sql"), encoding="utf-8").read()
# usa as consultas exatamente como estão documentadas no arquivo
docs = re.findall(r"-- (insert into .*?returning \w+;)", sql, re.S)
lim, cota = (d.replace("\n--", "\n") for d in docs)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "t.db"); sqlite3.connect(f).executescript(sql); r = {"l": 0, "c": 0}; t = threading.Lock()
    def roda():
        c = sqlite3.connect(f, timeout=30, isolation_level=None)
        a = c.execute(lim, ("c", 864000, 10)).fetchall(); b = c.execute(cota, ("ia", 100, 1000)).fetchall()
        with t: r["l"] += bool(a); r["c"] += bool(b)
    ts = [threading.Thread(target=roda) for _ in range(30)]; [x.start() for x in ts]; [x.join() for x in ts]
ok = r == {"l": 10, "c": 10}
print("ok   sqlite: limite e cota simultâneos" if ok else f"ERRO sqlite: {r}"); raise SystemExit(not ok)
PY
}
[ $# -gt 0 ] || set -- mysql mariadb mongo redis sqlserver sqlite
declare -A P; for b in "$@"; do (trap - EXIT; "t_$b") >"$LOG/$b" 2>&1 & P[$b]=$!; done
R=0; for b in "$@"; do wait "${P[$b]}" || { R=1; echo "FALHOU $b"; }; cat "$LOG/$b"; done
[ $R = 0 ] && echo "Tudo certo."; exit $R
