#!/usr/bin/env bash
# Sobe o Grafana local (http://127.0.0.1:3000, login admin/admin) apontando para o DW.
set -euo pipefail
cd "$(dirname "$0")"
export OLAP_GRAFANA="$PWD" OLAP_DASHBOARDS="$PWD/dashboards"
mkdir -p data
"$(cd .. && pwd)/.venv/bin/python" gerar_dashboard.py
HOME_GRAFANA=/usr/share/grafana
# Desde o Grafana 12/13 o PostgreSQL é plugin à parte (não vem no pacote do Arch)
[ -d data/plugins/grafana-postgresql-datasource ] || \
  grafana cli --homepath "$HOME_GRAFANA" --pluginsDir "$PWD/data/plugins" plugins install grafana-postgresql-datasource
exec grafana server --homepath "$HOME_GRAFANA" --config "$PWD/grafana.ini"
