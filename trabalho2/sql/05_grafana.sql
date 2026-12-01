-- =============================================================
-- 05_grafana.sql — Camada de visualização (Grafana)
-- Papel somente-leitura + centroides dos setores para o mapa.
-- =============================================================
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_ro') THEN
    CREATE ROLE grafana_ro LOGIN PASSWORD 'grafana_ro';
  END IF;
END $$;
GRANT USAGE ON SCHEMA dw TO grafana_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA dw TO grafana_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA dw GRANT SELECT ON TABLES TO grafana_ro;

-- Camada geográfica auxiliar ligada ao setor (prevista no TP1): centroide em WGS84/SIRGAS
CREATE TABLE IF NOT EXISTS dw.aux_geo_setor (
    cd_setor CHAR(15) PRIMARY KEY REFERENCES dw.d_territorio (cd_setor),
    lat NUMERIC(9,6) NOT NULL,
    lon NUMERIC(9,6) NOT NULL
);
GRANT SELECT ON dw.aux_geo_setor TO grafana_ro;
