-- Q1 — ROLL-UP territorial: Setor → Distrito → Município
-- Pergunta do gestor: quantos idosos (60+) vivem em setores de baixa renda em cada
-- distrito, e qual distrito concentra a maior parte deles?
-- Decisão: onde reforçar CRAS, centro-dia do idoso e busca ativa.
-- Baixa renda: rendimento médio do responsável no setor <= 2 salários mínimos
-- de 2022 (SM = R$ 1.212). Setor sem renda (sigilo IBGE) nunca conta como baixa renda.
SET search_path TO dw;
SELECT CASE WHEN GROUPING(t.nm_distrito) = 1 THEN '** São Carlos (total) **'
            ELSE t.nm_distrito END                           AS distrito,
       sum(p.qtd_pessoas)                                    AS populacao,
       sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais') AS idosos_60mais,
       round(100.0 * sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais')
                   / sum(p.qtd_pessoas), 1)                  AS pct_idosos,
       sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais'
                                    AND r.rend_medio <= 2 * 1212) AS idosos_baixa_renda,
       round(100.0 * sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais'
                                                  AND r.rend_medio <= 2 * 1212)
                   / sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais'), 1)
                                                             AS pct_idosos_em_baixa_renda,
       round(100.0 * sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais'
                                                  AND r.rend_medio <= 2 * 1212)
             / sum(sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais'
                                                AND r.rend_medio <= 2 * 1212))
               OVER (PARTITION BY GROUPING(t.nm_distrito)), 1) AS pct_do_municipio
FROM f_populacao p
JOIN d_territorio   t USING (sk_territorio)
JOIN d_censo        c USING (sk_censo)
JOIN d_faixa_etaria f USING (sk_faixa)
LEFT JOIN f_renda   r USING (sk_territorio, sk_censo)   -- grão setor: 1 linha por setor
WHERE c.ano_referencia = 2022
GROUP BY ROLLUP (t.nm_distrito)
ORDER BY GROUPING(t.nm_distrito), idosos_baixa_renda DESC;
