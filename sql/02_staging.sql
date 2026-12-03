-- =============================================================
-- 02_staging.sql — Área de preparação (dados brutos do IBGE)
-- Valores mantidos como texto, exatamente como no arquivo; a
-- conversão e o tratamento de 'X' (sigilo) ocorrem no povoamento.
-- Carga feita por etl/carregar.py (COPY), filtrando São Carlos.
-- =============================================================
DROP SCHEMA IF EXISTS stg CASCADE;
CREATE SCHEMA stg;
SET search_path TO stg;

-- Agregados por setores — Básico (identificação territorial + V0001..V0009)
CREATE TABLE basico (
    cd_setor TEXT PRIMARY KEY, situacao TEXT, area_km2 TEXT,
    cd_uf TEXT, nm_uf TEXT, cd_mun TEXT, nm_mun TEXT,
    cd_dist TEXT, nm_dist TEXT, nm_fcu TEXT,
    v0001 TEXT, v0007 TEXT, v0008 TEXT, v0009 TEXT
);

-- Agregados por setores — Demografia (moradores por sexo × faixa etária)
CREATE TABLE demografia (
    cd_setor TEXT PRIMARY KEY,
    v01006 TEXT,
    v01009 TEXT, v01010 TEXT, v01011 TEXT, v01012 TEXT, v01013 TEXT, v01014 TEXT,
    v01015 TEXT, v01016 TEXT, v01017 TEXT, v01018 TEXT, v01019 TEXT,
    v01020 TEXT, v01021 TEXT, v01022 TEXT, v01023 TEXT, v01024 TEXT, v01025 TEXT,
    v01026 TEXT, v01027 TEXT, v01028 TEXT, v01029 TEXT, v01030 TEXT
);

-- Características urbanísticas do entorno — unidade: moradores
CREATE TABLE entorno (
    cd_setor TEXT PRIMARY KEY,
    v05200 TEXT,
    v05206 TEXT, v05207 TEXT, v05208 TEXT,   -- via pavimentada  SIM/NÃO/ND
    v05212 TEXT, v05213 TEXT, v05214 TEXT,   -- iluminação pública
    v05221 TEXT, v05222 TEXT, v05223 TEXT,   -- calçada
    v05224 TEXT, v05225 TEXT, v05226 TEXT,   -- obstáculo na calçada
    v05227 TEXT, v05228 TEXT, v05229 TEXT    -- rampa para cadeirante
);

-- Rendimento do responsável
CREATE TABLE renda (
    cd_setor TEXT PRIMARY KEY,
    v06001 TEXT, v06002 TEXT, v06004 TEXT, v06006 TEXT
);
