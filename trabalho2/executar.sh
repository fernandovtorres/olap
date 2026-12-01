#!/usr/bin/env bash
# Pipeline completo: baixa dados, sobe um PostgreSQL local (sem serviço do sistema),
# cria e povoa o DW, valida e gera resultados + gráficos.
set -euo pipefail
cd "$(dirname "$0")"
PGDATA="$PWD/pgdata"; PGPORT=5433; SOCK="$PWD/pgdata"
export PGHOST=localhost PGPORT PGDATABASE=olap PGURL="postgresql://localhost:$PGPORT/olap"

./etl/baixar.sh
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q "psycopg[binary]" matplotlib geopandas pyogrio; }

if [ ! -f "$PGDATA/PG_VERSION" ]; then
  initdb -D "$PGDATA" -U "$USER" --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
fi
pg_ctl -D "$PGDATA" -o "-p $PGPORT -k $SOCK -c listen_addresses=localhost" -l "$PGDATA/log.txt" status >/dev/null \
  || pg_ctl -D "$PGDATA" -o "-p $PGPORT -k $SOCK -c listen_addresses=localhost" -l "$PGDATA/log.txt" -w start
psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='olap'" | grep -q 1 || createdb olap

psql -v ON_ERROR_STOP=1 -q -f sql/01_esquema.sql
psql -v ON_ERROR_STOP=1 -q -f sql/02_staging.sql
.venv/bin/python etl/carregar.py
psql -v ON_ERROR_STOP=1 -q -f sql/03_povoamento.sql
psql -v ON_ERROR_STOP=1 -f sql/04_validacao.sql
.venv/bin/python viz/graficos.py
echo "Pronto. Para parar o banco: pg_ctl -D $PGDATA stop"
