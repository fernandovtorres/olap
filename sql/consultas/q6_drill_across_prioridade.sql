-- Q6 — DRILL-ACROSS: F_Populacao × F_Renda × F_Entorno no grão setor–censo.
-- Cada fato é agregado SEPARADAMENTE ao grão comum e só depois combinado pelas
-- dimensões conformadas (Território, Censo) — evita multiplicar linhas.
-- Pergunta do gestor: quais setores combinam (a) proporção de idosos acima da
-- mediana e (b) renda média do responsável de até 2 SM (R$ 2.424)?
-- Decisão: lista territorial para busca ativa (CRAS/UBS) e vistoria de calçadas.
-- Rampa e calçada sem obstáculo entram como informação para a vistoria, não como filtro;
-- setores rurais ou sem pesquisa do entorno também entram (colunas vazias).
SET search_path TO dw;
WITH pop AS (
    SELECT p.sk_territorio, p.sk_censo,
           sum(p.qtd_pessoas) AS populacao,
           sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais') AS idosos,
           count(*) = 22 AS completo          -- sem células suprimidas pelo IBGE
    FROM f_populacao p JOIN d_faixa_etaria f USING (sk_faixa)
    GROUP BY 1, 2
), ent AS (
    SELECT e.sk_territorio, e.sk_censo,
           100.0 * sum(e.qtd_condicao) FILTER (WHERE i.nome = 'Rampa para cadeirante')
                 / NULLIF(sum(e.qtd_universo) FILTER (WHERE i.nome = 'Rampa para cadeirante'), 0) AS pct_rampa,
           100.0 * sum(e.qtd_universo - e.qtd_condicao) FILTER (WHERE i.nome = 'Obstáculo na calçada')
                 / NULLIF(sum(e.qtd_universo) FILTER (WHERE i.nome = 'Obstáculo na calçada'), 0)  AS pct_sem_obstaculo
    FROM f_entorno e JOIN d_indicador i USING (sk_indicador)
    GROUP BY 1, 2
), ren AS (
    SELECT sk_territorio, sk_censo, rend_medio
    FROM f_renda WHERE NOT dado_suprimido
), base AS (
    SELECT t.cd_setor, t.nm_distrito, pop.populacao, pop.idosos,
           100.0 * pop.idosos / pop.populacao AS pct_idosos,
           ren.rend_medio, ent.pct_rampa, ent.pct_sem_obstaculo
    FROM pop
    JOIN ren USING (sk_territorio, sk_censo)
    LEFT JOIN ent USING (sk_territorio, sk_censo)
    JOIN d_territorio t USING (sk_territorio)
    WHERE pop.completo AND pop.populacao > 0
), cortes AS (
    SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY pct_idosos) AS med_idosos FROM base
)
SELECT b.cd_setor, b.nm_distrito AS distrito, b.populacao, b.idosos,
       round(b.pct_idosos, 1)        AS pct_idosos,
       round(b.rend_medio, 0)        AS rend_medio,
       round(b.pct_rampa, 1)         AS pct_rampa,
       round(b.pct_sem_obstaculo, 1) AS pct_sem_obstaculo
FROM base b, cortes c
WHERE b.pct_idosos > c.med_idosos
  AND b.rend_medio <= 2 * 1212      -- baixa renda (ver Q5)
ORDER BY b.idosos DESC;
