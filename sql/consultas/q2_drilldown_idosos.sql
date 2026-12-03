-- Q2 — DRILL-DOWN: 60+ → faixa (60–69 / 70+) → faixa × renda do setor
-- Pergunta do gestor: quantos idosos de 70+ (maior dependência de cuidado) vivem em
-- setores de baixa renda, em cada distrito?
-- Decisão: dimensionar cuidador/acompanhante domiciliar, centro-dia e vagas em ILPI.
SET search_path TO dw;
WITH idosos AS (
    SELECT t.nm_distrito, f.rotulo, p.qtd_pessoas,
           CASE WHEN r.rend_medio IS NULL       THEN 'Sem informação'
                WHEN r.rend_medio <= 2 * 1212   THEN 'Baixa renda (até 2 SM)'
                ELSE 'Demais setores' END AS renda_setor
    FROM f_populacao p
    JOIN d_territorio   t USING (sk_territorio)
    JOIN d_faixa_etaria f USING (sk_faixa)
    LEFT JOIN f_renda   r USING (sk_territorio, sk_censo)
    WHERE f.grupo_prioritario = '60 ou mais'
)
SELECT COALESCE(nm_distrito, '** São Carlos **')                              AS distrito,
       CASE WHEN GROUPING(rotulo) = 1 THEN '60 ou mais (total)' ELSE rotulo END AS faixa,
       CASE WHEN GROUPING(renda_setor) = 1 THEN 'Todos' ELSE renda_setor END    AS renda_setor,
       sum(qtd_pessoas)                                                        AS pessoas
FROM idosos
GROUP BY GROUPING SETS ( (),                                 -- nível município
                         (rotulo),                           -- drill-down: faixa
                         (rotulo, renda_setor),              -- drill-down: faixa × renda
                         (nm_distrito, rotulo, renda_setor) ) -- + distrito
ORDER BY nm_distrito NULLS FIRST, GROUPING(rotulo) DESC, rotulo,
         GROUPING(renda_setor) DESC, renda_setor;
