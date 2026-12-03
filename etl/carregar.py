"""Extrai os setores de São Carlos dos CSVs nacionais do IBGE e carrega
as tabelas de staging (schema stg) via COPY.

Uso: .venv/bin/python etl/carregar.py   (variável PGURL opcional)
"""
import csv
import os
from pathlib import Path

import psycopg

MUNICIPIO = "3548906"  # São Carlos/SP
BRUTOS = Path(__file__).resolve().parent.parent / "dados" / "brutos"
PGURL = os.environ.get("PGURL", "postgresql://localhost:5433/olap")

# tabela -> (arquivo, codificação, {coluna_stg: coluna_csv})
FONTES = {
    "basico": ("Agregados_por_setores_basico_BR.csv", "latin-1", {
        "cd_setor": "CD_SETOR", "situacao": "SITUACAO", "area_km2": "AREA_KM2",
        "cd_uf": "CD_UF", "nm_uf": "NM_UF", "cd_mun": "CD_MUN", "nm_mun": "NM_MUN",
        "cd_dist": "CD_DIST", "nm_dist": "NM_DIST", "nm_fcu": "NM_FCU",
        "v0001": "v0001", "v0007": "v0007", "v0008": "v0008", "v0009": "v0009"}),
    "demografia": ("Agregados_por_setores_demografia_BR.csv", "latin-1",
                   {"cd_setor": "CD_setor", "v01006": "V01006",
                    **{f"v010{i:02d}": f"V010{i:02d}" for i in range(9, 31)}}),
    "entorno": ("Agregados_por_setores_entorno_moradores_BR.csv", "latin-1",
                {"cd_setor": "CD_setor",
                 **{f"v0{c}": f"V0{c}" for c in
                    [5200, 5206, 5207, 5208, 5212, 5213, 5214, 5221, 5222,
                     5223, 5224, 5225, 5226, 5227, 5228, 5229]}}),
    "renda": ("Agregados_por_setores_renda_responsavel_BR.csv", "latin-1",
              {"cd_setor": "CD_SETOR", "v06001": "V06001", "v06002": "V06002",
               "v06004": "V06004", "v06006": "V06006"}),
}


def linhas(arquivo, codificacao, mapa):
    with open(BRUTOS / arquivo, encoding=codificacao, newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        chave = mapa["cd_setor"]
        faltando = set(mapa.values()) - set(leitor.fieldnames)
        if faltando:
            raise SystemExit(f"{arquivo}: colunas ausentes {sorted(faltando)}")
        for r in leitor:
            if r[chave].startswith(MUNICIPIO):
                yield [r[c] for c in mapa.values()]


def main():
    with psycopg.connect(PGURL) as con, con.cursor() as cur:
        for tabela, (arquivo, cod, mapa) in FONTES.items():
            cur.execute(f"TRUNCATE stg.{tabela}")
            n = 0
            cols = ", ".join(mapa)
            with cur.copy(f"COPY stg.{tabela} ({cols}) FROM STDIN") as cp:
                for row in linhas(arquivo, cod, mapa):
                    cp.write_row(row)
                    n += 1
            print(f"stg.{tabela}: {n} setores")


if __name__ == "__main__":
    main()
