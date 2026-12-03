-- Q3 — SLICE (Censo = 2022, tema = Circulação) e DICE (setores urbanos com renda
-- conhecida; indicadores obstáculo e rampa) por distrito × renda do setor.
-- Pergunta do gestor: em cada distrito, os setores de baixa renda têm calçada pior
-- (mais obstáculo, menos rampa) que os demais?
-- Decisão: onde a adequação deve ser obra pública, e não cobrança ao morador.
SET search_path TO dw;
SELECT t.nm_distrito                                         AS distrito,
       CASE i.sentido WHEN 'favoravel' THEN i.nome
                      ELSE 'Calçada sem obstáculo' END       AS indicador,
       CASE WHEN r.rend_medio <= 2 * 1212 THEN 'Baixa renda (até 2 SM)'
            ELSE 'Demais setores' END                        AS renda_setor,
       sum(e.qtd_universo)                                   AS moradores_universo,
       sum(CASE i.sentido WHEN 'favoravel' THEN e.qtd_universo - e.qtd_condicao
                          ELSE e.qtd_condicao END)           AS moradores_sem_condicao,
       round(100.0 * sum(CASE i.sentido WHEN 'favoravel' THEN e.qtd_condicao
                              ELSE e.qtd_universo - e.qtd_condicao END)
             / NULLIF(sum(e.qtd_universo), 0), 1)            AS pct_situacao_favoravel
FROM f_entorno e
JOIN d_territorio t USING (sk_territorio)
JOIN d_censo      c USING (sk_censo)
JOIN d_indicador  i USING (sk_indicador)
JOIN f_renda      r USING (sk_territorio, sk_censo)  -- grão setor: não multiplica linhas
WHERE c.ano_referencia = 2022                                          -- slice
  AND i.tema = 'Circulação'                                            -- slice
  AND i.nome IN ('Obstáculo na calçada', 'Rampa para cadeirante')      -- dice
  AND t.situacao_setor = 'Urbana'                                      -- dice
  AND NOT r.dado_suprimido                                             -- dice
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
