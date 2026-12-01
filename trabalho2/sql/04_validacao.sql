-- =============================================================
-- 04_validacao.sql — Conferências pós-carga e cobertura
-- =============================================================
SET search_path TO dw;

-- 1. Linhas por tabela
SELECT 'd_territorio' AS tabela, count(*) FROM d_territorio
UNION ALL SELECT 'f_populacao', count(*) FROM f_populacao
UNION ALL SELECT 'f_entorno',   count(*) FROM f_entorno
UNION ALL SELECT 'f_domicilios',count(*) FROM f_domicilios
UNION ALL SELECT 'f_renda',     count(*) FROM f_renda;

-- 2. Σ células demográficas = total de moradores (V01006) por setor.
--    Divergências só são aceitas em setores com células suprimidas ('X').
WITH s AS (SELECT t.cd_setor, sum(p.qtd_pessoas) AS soma, count(*) AS celulas
           FROM f_populacao p JOIN d_territorio t USING (sk_territorio)
           GROUP BY t.cd_setor)
SELECT (s.celulas < 22)                     AS setor_com_celula_suprimida,
       count(*)                             AS setores_divergentes,
       sum(ibge_num(d.v01006) - s.soma)     AS pessoas_nao_alocadas
FROM s JOIN stg.demografia d USING (cd_setor)
WHERE s.soma <> ibge_num(d.v01006)
GROUP BY 1;   -- esperado: apenas a linha "true"

-- 3. Totais municipais: população (V0001 x fato) e responsáveis (V06001) x domicílios ocupados (V0007)
SELECT (SELECT sum(ibge_num(v0001)) FROM stg.basico)            AS pop_v0001,
       (SELECT sum(qtd_pessoas) FROM f_populacao)               AS pop_fato,
       (SELECT sum(qtd_responsaveis) FROM f_renda)              AS responsaveis,
       (SELECT sum(qtd_domicilios) FROM f_domicilios f
          JOIN d_categoria_domiciliar c USING (sk_categoria)
         WHERE c.codigo_origem = 'V0007')                       AS dom_ocupados;

-- 4. Cobertura por fato (setores com população > 0)
WITH pop AS (SELECT sk_territorio, sum(qtd_pessoas) p FROM f_populacao GROUP BY 1)
SELECT count(*)                                                     AS setores_total,
       count(*) FILTER (WHERE pop.p > 0)                            AS setores_habitados,
       count(DISTINCT e.sk_territorio)                              AS com_entorno,
       count(*) FILTER (WHERE r.sk_territorio IS NOT NULL AND NOT r.dado_suprimido) AS com_renda,
       count(*) FILTER (WHERE r.dado_suprimido)                     AS renda_suprimida
FROM d_territorio t
LEFT JOIN pop USING (sk_territorio)
LEFT JOIN f_renda r USING (sk_territorio)
LEFT JOIN (SELECT DISTINCT sk_territorio FROM f_entorno) e USING (sk_territorio);

-- 5. Setores habitados sem entorno, por situação (Urbana/Rural)
SELECT t.situacao_setor, count(*) AS setores_sem_entorno
FROM d_territorio t
WHERE EXISTS (SELECT 1 FROM f_populacao p WHERE p.sk_territorio = t.sk_territorio AND p.qtd_pessoas > 0)
  AND NOT EXISTS (SELECT 1 FROM f_entorno e WHERE e.sk_territorio = t.sk_territorio)
GROUP BY 1;
