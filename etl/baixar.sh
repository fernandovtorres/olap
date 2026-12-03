#!/usr/bin/env bash
# Baixa os arquivos oficiais do IBGE (Censo 2022) usados no DW e registra sha256.
set -euo pipefail
DEST="$(dirname "$0")/../dados/brutos"
mkdir -p "$DEST"
B=https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022
URLS=(
  "$B/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/Agregados_por_setores_basico_BR_20260520.zip"
  "$B/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/Agregados_por_setores_demografia_BR.zip"
  "$B/Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/Agregados_por_Setor_csv/Agregados_por_setores_entorno_moradores_BR.zip"
  "$B/Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/dicionarios_de_dados_entorno.zip"
  "$B/Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip"
  "$B/Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/dicionario_de_dados_renda_responsavel_20260508.xlsx"
  "$B/Agregados_por_Setores_Censitarios/dicionario_de_dados_agregados_por_setores_censitarios_20261113.xlsx"
  "$B/Agregados_por_Setores_Censitarios/malha_com_atributos/setores/gpkg/UF/SP/SP_setores_CD2022.gpkg"
)
cd "$DEST"
for u in "${URLS[@]}"; do
  f=$(basename "$u")
  [ -s "$f" ] || curl -fsS -o "$f" "$u"
  case "$f" in *.zip) unzip -o -q "$f";; esac
done
date -u +"obtido_em=%Y-%m-%dT%H:%M:%SZ" > MANIFESTO.txt
printf '%s\n' "${URLS[@]}" >> MANIFESTO.txt
sha256sum *.zip *.xlsx *.gpkg >> MANIFESTO.txt
