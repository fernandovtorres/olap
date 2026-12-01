-- =============================================================
-- 01_esquema.sql — Criação do Data Warehouse (PostgreSQL)
-- Constelação: F_Populacao, F_Entorno, F_Domicilios, F_Renda
-- Dimensões compartilhadas: D_Territorio, D_Censo
-- =============================================================
DROP SCHEMA IF EXISTS dw CASCADE;
CREATE SCHEMA dw;
SET search_path TO dw;

-- ---------- Dimensões compartilhadas ----------
CREATE TABLE d_territorio (
    sk_territorio  SERIAL PRIMARY KEY,
    cd_setor       CHAR(15)     NOT NULL UNIQUE,   -- chave natural IBGE
    situacao_setor VARCHAR(10)  NOT NULL,          -- Urbana / Rural
    area_km2       NUMERIC(12,6),
    nm_fcu         VARCHAR(120),                   -- favela/comunidade urbana (NULL = não)
    cd_distrito    CHAR(9)      NOT NULL,
    nm_distrito    VARCHAR(120) NOT NULL,          -- hierarquia: Setor ≤ Distrito
    cd_municipio   CHAR(7)      NOT NULL,
    nm_municipio   VARCHAR(120) NOT NULL,          --            ≤ Município
    cd_uf          CHAR(2)      NOT NULL,
    sigla_uf       CHAR(2)      NOT NULL           --            ≤ UF ≤ Todos
);

CREATE TABLE d_censo (
    sk_censo           SERIAL PRIMARY KEY,
    ano_referencia     SMALLINT    NOT NULL,
    edicao             VARCHAR(60) NOT NULL,
    versao_territorial VARCHAR(60) NOT NULL,
    UNIQUE (ano_referencia, edicao)
);

-- ---------- Dimensões específicas ----------
CREATE TABLE d_faixa_etaria (
    sk_faixa          SERIAL PRIMARY KEY,
    rotulo            VARCHAR(20) NOT NULL UNIQUE,
    idade_min         SMALLINT    NOT NULL,
    idade_max         SMALLINT,                    -- NULL = faixa aberta (70+)
    grupo_prioritario VARCHAR(12) NOT NULL CHECK (grupo_prioritario IN ('Menos de 60','60 ou mais')),
    ordem             SMALLINT    NOT NULL UNIQUE
);

CREATE TABLE d_sexo (
    sk_sexo     SERIAL PRIMARY KEY,
    codigo_sexo CHAR(1)     NOT NULL UNIQUE,
    descricao   VARCHAR(20) NOT NULL
);

CREATE TABLE d_indicador (
    sk_indicador       SERIAL PRIMARY KEY,
    codigo_origem      VARCHAR(30)  NOT NULL UNIQUE, -- variáveis SIM/NÃO/ND do IBGE
    nome               VARCHAR(80)  NOT NULL,
    tema               VARCHAR(30)  NOT NULL,        -- hierarquia: Indicador ≤ Tema
    unidade            VARCHAR(40)  NOT NULL,
    definicao_universo VARCHAR(200) NOT NULL,
    sentido            VARCHAR(15)  NOT NULL CHECK (sentido IN ('favoravel','desfavoravel'))
);

CREATE TABLE d_categoria_domiciliar (
    sk_categoria  SERIAL PRIMARY KEY,
    codigo_origem VARCHAR(6)  NOT NULL UNIQUE,
    descricao     VARCHAR(80) NOT NULL
);

-- ---------- Fatos ----------
CREATE TABLE f_populacao (
    sk_territorio INT NOT NULL REFERENCES d_territorio,
    sk_censo      INT NOT NULL REFERENCES d_censo,
    sk_faixa      INT NOT NULL REFERENCES d_faixa_etaria,
    sk_sexo       INT NOT NULL REFERENCES d_sexo,
    qtd_pessoas   INT NOT NULL CHECK (qtd_pessoas >= 0),
    PRIMARY KEY (sk_territorio, sk_censo, sk_faixa, sk_sexo)
);

CREATE TABLE f_entorno (
    sk_territorio INT NOT NULL REFERENCES d_territorio,
    sk_censo      INT NOT NULL REFERENCES d_censo,
    sk_indicador  INT NOT NULL REFERENCES d_indicador,
    qtd_condicao       INT NOT NULL CHECK (qtd_condicao >= 0),      -- moradores em face com a condição (SIM)
    qtd_universo       INT NOT NULL CHECK (qtd_universo >= qtd_condicao), -- SIM + NÃO
    qtd_nao_declarado  INT NOT NULL CHECK (qtd_nao_declarado >= 0), -- fora do universo, auditado
    PRIMARY KEY (sk_territorio, sk_censo, sk_indicador)
);

CREATE TABLE f_domicilios (
    sk_territorio  INT NOT NULL REFERENCES d_territorio,
    sk_censo       INT NOT NULL REFERENCES d_censo,
    sk_categoria   INT NOT NULL REFERENCES d_categoria_domiciliar,
    qtd_domicilios INT NOT NULL CHECK (qtd_domicilios >= 0),
    PRIMARY KEY (sk_territorio, sk_censo, sk_categoria)
);

-- Novo processo: rendimento dos responsáveis (TP2)
CREATE TABLE f_renda (
    sk_territorio    INT NOT NULL REFERENCES d_territorio,
    sk_censo         INT NOT NULL REFERENCES d_censo,
    qtd_responsaveis INT,            -- V06001, aditiva entre setores
    qtd_moradores    INT,            -- V06002, aditiva entre setores
    rend_medio       NUMERIC(12,2),  -- V06004, não aditiva
    rend_mediano     NUMERIC(12,2),  -- V06006, não aditiva (não agregável)
    dado_suprimido   BOOLEAN NOT NULL DEFAULT FALSE, -- 'X' do IBGE (sigilo)
    PRIMARY KEY (sk_territorio, sk_censo),
    CHECK (dado_suprimido OR (qtd_responsaveis >= 0 AND rend_medio >= 0))
);
