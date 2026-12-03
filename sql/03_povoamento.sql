-- =============================================================
-- 03_povoamento.sql — Transformação staging → DW
-- Pré-requisitos: 01_esquema.sql, 02_staging.sql, etl/carregar.py
-- =============================================================
SET search_path TO dw;

-- Converte valores do IBGE: 'X' (sigilo), '.', '' -> NULL; vírgula decimal -> ponto
CREATE OR REPLACE FUNCTION dw.ibge_num(t TEXT) RETURNS NUMERIC
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN t IS NULL OR btrim(t) IN ('', '.', 'X', '-') THEN NULL
                ELSE replace(t, ',', '.')::NUMERIC END
$$;

TRUNCATE f_populacao, f_entorno, f_domicilios, f_renda,
         d_territorio, d_censo, d_faixa_etaria, d_sexo, d_indicador,
         d_categoria_domiciliar RESTART IDENTITY CASCADE;

-- ---------- Dimensões ----------
INSERT INTO d_censo (ano_referencia, edicao, versao_territorial)
VALUES (2022, 'Censo Demográfico 2022', 'Malha de setores censitários 2022');

INSERT INTO d_territorio (cd_setor, situacao_setor, area_km2, nm_fcu,
        cd_distrito, nm_distrito, cd_municipio, nm_municipio, cd_uf, sigla_uf)
SELECT b.cd_setor, b.situacao, ibge_num(b.area_km2),
       NULLIF(NULLIF(btrim(b.nm_fcu), ''), '.'),
       b.cd_dist, b.nm_dist, b.cd_mun, b.nm_mun, b.cd_uf, 'SP'
FROM stg.basico b
ORDER BY b.cd_setor;

INSERT INTO d_faixa_etaria (rotulo, idade_min, idade_max, grupo_prioritario, ordem)
VALUES ('0 a 4',   0,  4, 'Menos de 60',  1), ('5 a 9',   5,  9, 'Menos de 60',  2),
       ('10 a 14',10, 14, 'Menos de 60',  3), ('15 a 19',15, 19, 'Menos de 60',  4),
       ('20 a 24',20, 24, 'Menos de 60',  5), ('25 a 29',25, 29, 'Menos de 60',  6),
       ('30 a 39',30, 39, 'Menos de 60',  7), ('40 a 49',40, 49, 'Menos de 60',  8),
       ('50 a 59',50, 59, 'Menos de 60',  9), ('60 a 69',60, 69, '60 ou mais', 10),
       ('70 ou mais',70, NULL, '60 ou mais', 11);

INSERT INTO d_sexo (codigo_sexo, descricao) VALUES ('M', 'Masculino'), ('F', 'Feminino');

INSERT INTO d_indicador (codigo_origem, nome, tema, unidade, definicao_universo, sentido) VALUES
 ('V05206/V05207/V05208', 'Via pavimentada',          'Pavimentação', 'moradores', 'Moradores em DPPO de setores do entorno com resposta SIM ou NÃO', 'favoravel'),
 ('V05212/V05213/V05214', 'Iluminação pública',       'Iluminação',   'moradores', 'Moradores em DPPO de setores do entorno com resposta SIM ou NÃO', 'favoravel'),
 ('V05221/V05222/V05223', 'Calçada',                  'Circulação',   'moradores', 'Moradores em DPPO de setores do entorno com resposta SIM ou NÃO', 'favoravel'),
 ('V05224/V05225/V05226', 'Obstáculo na calçada',     'Circulação',   'moradores', 'Moradores em DPPO de setores do entorno com resposta SIM ou NÃO', 'desfavoravel'),
 ('V05227/V05228/V05229', 'Rampa para cadeirante',    'Circulação',   'moradores', 'Moradores em DPPO de setores do entorno com resposta SIM ou NÃO', 'favoravel');

INSERT INTO d_categoria_domiciliar (codigo_origem, descricao) VALUES
 ('V0007', 'Domicílios particulares ocupados'),
 ('V0008', 'Domicílios particulares de uso ocasional'),
 ('V0009', 'Domicílios particulares permanentes vagos');

-- ---------- Fatos ----------
-- F_Populacao: despivota 22 colunas (11 faixas × 2 sexos)
INSERT INTO f_populacao (sk_territorio, sk_censo, sk_faixa, sk_sexo, qtd_pessoas)
SELECT t.sk_territorio, 1, fe.sk_faixa, sx.sk_sexo, v.qtd
FROM stg.demografia d
JOIN d_territorio t USING (cd_setor)
CROSS JOIN LATERAL (VALUES
   ('M', 1, ibge_num(d.v01009)), ('M', 2, ibge_num(d.v01010)), ('M', 3, ibge_num(d.v01011)),
   ('M', 4, ibge_num(d.v01012)), ('M', 5, ibge_num(d.v01013)), ('M', 6, ibge_num(d.v01014)),
   ('M', 7, ibge_num(d.v01015)), ('M', 8, ibge_num(d.v01016)), ('M', 9, ibge_num(d.v01017)),
   ('M',10, ibge_num(d.v01018)), ('M',11, ibge_num(d.v01019)),
   ('F', 1, ibge_num(d.v01020)), ('F', 2, ibge_num(d.v01021)), ('F', 3, ibge_num(d.v01022)),
   ('F', 4, ibge_num(d.v01023)), ('F', 5, ibge_num(d.v01024)), ('F', 6, ibge_num(d.v01025)),
   ('F', 7, ibge_num(d.v01026)), ('F', 8, ibge_num(d.v01027)), ('F', 9, ibge_num(d.v01028)),
   ('F',10, ibge_num(d.v01029)), ('F',11, ibge_num(d.v01030))
) AS v(sexo, ordem, qtd)
JOIN d_faixa_etaria fe ON fe.ordem = v.ordem
JOIN d_sexo sx ON sx.codigo_sexo = v.sexo
WHERE v.qtd IS NOT NULL;            -- células suprimidas não viram zero

-- F_Domicilios: despivota V0007, V0008, V0009
INSERT INTO f_domicilios (sk_territorio, sk_censo, sk_categoria, qtd_domicilios)
SELECT t.sk_territorio, 1, c.sk_categoria, v.qtd
FROM stg.basico b
JOIN d_territorio t USING (cd_setor)
CROSS JOIN LATERAL (VALUES ('V0007', ibge_num(b.v0007)),
                           ('V0008', ibge_num(b.v0008)),
                           ('V0009', ibge_num(b.v0009))) AS v(cod, qtd)
JOIN d_categoria_domiciliar c ON c.codigo_origem = v.cod
WHERE v.qtd IS NOT NULL;

-- F_Entorno: um registro por indicador; universo = SIM + NÃO
INSERT INTO f_entorno (sk_territorio, sk_censo, sk_indicador,
                       qtd_condicao, qtd_universo, qtd_nao_declarado)
SELECT t.sk_territorio, 1, i.sk_indicador, v.sim, v.sim + v.nao, v.nd
FROM stg.entorno e
JOIN d_territorio t USING (cd_setor)
CROSS JOIN LATERAL (VALUES
   ('V05206/V05207/V05208', ibge_num(e.v05206), ibge_num(e.v05207), ibge_num(e.v05208)),
   ('V05212/V05213/V05214', ibge_num(e.v05212), ibge_num(e.v05213), ibge_num(e.v05214)),
   ('V05221/V05222/V05223', ibge_num(e.v05221), ibge_num(e.v05222), ibge_num(e.v05223)),
   ('V05224/V05225/V05226', ibge_num(e.v05224), ibge_num(e.v05225), ibge_num(e.v05226)),
   ('V05227/V05228/V05229', ibge_num(e.v05227), ibge_num(e.v05228), ibge_num(e.v05229))
) AS v(cod, sim, nao, nd)
JOIN d_indicador i ON i.codigo_origem = v.cod
WHERE v.sim IS NOT NULL AND v.nao IS NOT NULL
  AND v.sim + v.nao > 0;            -- setor sem observação do entorno não entra

-- F_Renda: grão setor × censo; 'X' vira NULL com marca de supressão
INSERT INTO f_renda (sk_territorio, sk_censo, qtd_responsaveis, qtd_moradores,
                     rend_medio, rend_mediano, dado_suprimido)
SELECT t.sk_territorio, 1,
       ibge_num(r.v06001), ibge_num(r.v06002),
       ibge_num(r.v06004), ibge_num(r.v06006),
       ibge_num(r.v06004) IS NULL
FROM stg.renda r
JOIN d_territorio t USING (cd_setor);

ANALYZE;
