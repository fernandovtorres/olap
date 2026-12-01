"""Calcula o centroide de cada setor de São Carlos (malha IBGE 2022) e carrega dw.aux_geo_setor."""
import os
from pathlib import Path

import geopandas as gpd
import psycopg

MALHA = Path(__file__).resolve().parent.parent / "dados" / "brutos" / "SP_setores_CD2022.gpkg"
PGURL = os.environ.get("PGURL", "postgresql://localhost:5433/olap")

geo = gpd.read_file(MALHA, where="CD_MUN = '3548906'")
# centroide calculado em projeção métrica (SIRGAS 2000 / UTM 23S) e devolvido em graus
cent = geo.to_crs(31983).centroid.to_crs(4674)
with psycopg.connect(PGURL) as con, con.cursor() as cur:
    cur.execute("TRUNCATE dw.aux_geo_setor")
    with cur.copy("COPY dw.aux_geo_setor (cd_setor, lat, lon) FROM STDIN") as cp:
        for cd, p in zip(geo["CD_SETOR"], cent):
            cp.write_row((cd, round(p.y, 6), round(p.x, 6)))
print(f"aux_geo_setor: {len(geo)} setores")
