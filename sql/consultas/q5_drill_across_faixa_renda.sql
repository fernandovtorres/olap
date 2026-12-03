-- Q5 — DRILL-ACROSS + ROLL-UP por faixa de renda: setores agrupados pelo rendimento
-- médio do responsável (F_Renda), em salários mínimos de 2022, e comparados quanto a
-- envelhecimento (F_Populacao) e condição da calçada (F_Entorno).
-- Pergunta do gestor: nas faixas de renda mais baixas há mais idosos e calçadas
-- piores? Isso sustenta o corte de 2 SM usado na Q6.
SET search_path TO dw;
WITH ren AS (
    SELECT sk_territorio, sk_censo, qtd_responsaveis, rend_medio,
           CASE WHEN rend_medio <= 1.5 * 1212 THEN 1
                WHEN rend_medio <= 2 * 1212   THEN 2
                WHEN rend_medio <= 3 * 1212   THEN 3
                WHEN rend_medio <= 5 * 1212   THEN 4
                ELSE 5 END AS ordem
    FROM f_renda WHERE NOT dado_suprimido
), pop AS (
    SELECT p.sk_territorio, p.sk_censo, sum(p.qtd_pessoas) AS populacao,
           sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais') AS idosos
    FROM f_populacao p JOIN d_faixa_etaria f USING (sk_faixa)
    GROUP BY 1, 2
), ent AS (
    SELECT e.sk_territorio, e.sk_censo,
           sum(e.qtd_universo - e.qtd_condicao) FILTER (WHERE i.nome = 'Obstáculo na calçada')  AS livre_sim,
           sum(e.qtd_universo)                  FILTER (WHERE i.nome = 'Obstáculo na calçada')  AS livre_univ,
           sum(e.qtd_condicao)                  FILTER (WHERE i.nome = 'Rampa para cadeirante') AS rampa_sim,
           sum(e.qtd_universo)                  FILTER (WHERE i.nome = 'Rampa para cadeirante') AS rampa_univ
    FROM f_entorno e JOIN d_indicador i USING (sk_indicador)
    GROUP BY 1, 2
)
SELECT CASE WHEN GROUPING(ren.ordem) = 1 THEN 'Total'
            ELSE (ARRAY['até 1,5 SM', '1,5 a 2 SM', '2 a 3 SM', '3 a 5 SM', 'mais de 5 SM'])[ren.ordem]
       END                                                            AS faixa_renda,
       count(*)                                                       AS setores,
       round(sum(ren.rend_medio * ren.qtd_responsaveis)
             / sum(ren.qtd_responsaveis), 0)                          AS rend_medio_ponderado,
       sum(pop.populacao)                                             AS populacao,
       sum(pop.idosos)                                                AS idosos,
       round(100.0 * sum(pop.idosos) / sum(pop.populacao), 1)         AS pct_idosos,
       round(100.0 * sum(ent.livre_sim) / NULLIF(sum(ent.livre_univ), 0), 1) AS pct_sem_obstaculo,
       round(100.0 * sum(ent.rampa_sim) / NULLIF(sum(ent.rampa_univ), 0), 1) AS pct_rampa
FROM ren
JOIN pop USING (sk_territorio, sk_censo)
LEFT JOIN ent USING (sk_territorio, sk_censo)
GROUP BY ROLLUP (ren.ordem)
ORDER BY ren.ordem NULLS LAST;
