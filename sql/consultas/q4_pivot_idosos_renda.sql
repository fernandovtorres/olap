-- Q4 — PIVOT: distritos nas linhas × faixas de renda do setor (em salários mínimos
-- de 2022) nas colunas; valor = número de idosos (60+).
-- Pergunta do gestor: quantos idosos há em cada combinação distrito × faixa de renda?
-- Decisão: dimensionar a oferta socioassistencial e de saúde do idoso por distrito.
SET search_path TO dw;
WITH idosos AS (
    SELECT t.nm_distrito, p.qtd_pessoas,
           CASE WHEN r.rend_medio IS NULL         THEN 'sem informação'
                WHEN r.rend_medio <= 1.5 * 1212   THEN 'até 1,5 SM'
                WHEN r.rend_medio <= 2 * 1212     THEN '1,5 a 2 SM'
                WHEN r.rend_medio <= 3 * 1212     THEN '2 a 3 SM'
                WHEN r.rend_medio <= 5 * 1212     THEN '3 a 5 SM'
                ELSE 'mais de 5 SM' END AS faixa
    FROM f_populacao p
    JOIN d_territorio   t USING (sk_territorio)
    JOIN d_faixa_etaria f USING (sk_faixa)
    LEFT JOIN f_renda   r USING (sk_territorio, sk_censo)
    WHERE f.grupo_prioritario = '60 ou mais'
)
SELECT COALESCE(nm_distrito, '** São Carlos (total) **')            AS distrito,
       sum(qtd_pessoas) FILTER (WHERE faixa = 'até 1,5 SM')         AS "até 1,5 SM",
       sum(qtd_pessoas) FILTER (WHERE faixa = '1,5 a 2 SM')         AS "1,5 a 2 SM",
       sum(qtd_pessoas) FILTER (WHERE faixa = '2 a 3 SM')           AS "2 a 3 SM",
       sum(qtd_pessoas) FILTER (WHERE faixa = '3 a 5 SM')           AS "3 a 5 SM",
       sum(qtd_pessoas) FILTER (WHERE faixa = 'mais de 5 SM')       AS "mais de 5 SM",
       sum(qtd_pessoas) FILTER (WHERE faixa = 'sem informação')     AS "sem informação",
       sum(qtd_pessoas)                                             AS total
FROM idosos
GROUP BY ROLLUP (nm_distrito)
ORDER BY GROUPING(nm_distrito),
         sum(qtd_pessoas) FILTER (WHERE faixa IN ('até 1,5 SM', '1,5 a 2 SM')) DESC;

-- Q4b — PIVOT transposto: faixas de renda nas linhas × distritos nas colunas (crosstab)
CREATE EXTENSION IF NOT EXISTS tablefunc;
SELECT * FROM crosstab(
  $$ SELECT CASE WHEN r.rend_medio IS NULL       THEN '6. sem informação'
                 WHEN r.rend_medio <= 1.5 * 1212 THEN '1. até 1,5 SM'
                 WHEN r.rend_medio <= 2 * 1212   THEN '2. 1,5 a 2 SM'
                 WHEN r.rend_medio <= 3 * 1212   THEN '3. 2 a 3 SM'
                 WHEN r.rend_medio <= 5 * 1212   THEN '4. 3 a 5 SM'
                 ELSE '5. mais de 5 SM' END,
            t.nm_distrito,
            sum(p.qtd_pessoas)
     FROM dw.f_populacao p
     JOIN dw.d_territorio   t USING (sk_territorio)
     JOIN dw.d_faixa_etaria f USING (sk_faixa)
     LEFT JOIN dw.f_renda   r USING (sk_territorio, sk_censo)
     WHERE f.grupo_prioritario = '60 ou mais'
     GROUP BY 1, 2 ORDER BY 1, 2 $$,
  -- lista explícita: a ordem aqui define a ordem das colunas declaradas abaixo
  $$ VALUES ('Água Vermelha'), ('Bela Vista São-Carlense'), ('Santa Eudóxia'),
            ('São Carlos'), ('Vila Nery') $$
) AS pivot(faixa_renda TEXT, "Água Vermelha" NUMERIC, "Bela Vista São-Carlense" NUMERIC,
           "Santa Eudóxia" NUMERIC, "São Carlos" NUMERIC, "Vila Nery" NUMERIC);
