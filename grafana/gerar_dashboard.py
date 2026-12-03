"""Gera grafana/dashboards/olap.json — painel do DW (Censo 2022, São Carlos).

As consultas são as mesmas operações OLAP dos slides (Q1–Q6), com foco em idosos
que vivem em setores de baixa renda, em formato tabular para os painéis. Variáveis:
  $distrito  — filtro territorial (multi-seleção);
  $limite_sm — corte de baixa renda: rendimento médio do responsável no setor até
               N salários mínimos de 2022 (SM = R$ 1.212). Os arquivos SQL usam 2 SM.
"""
import json
from pathlib import Path

DS = {"type": "grafana-postgresql-datasource", "uid": "olap-pg"}
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]  # mesma paleta dos slides
LARANJA_CLARO, AZUL_CLARO = "#f8b08a", "#b6d5f8"
FILTRO = "t.nm_distrito IN ($distrito)"
BAIXA = "r.rend_medio <= $limite_sm * 1212"          # r = dw.f_renda
NAO_BAIXA = f"(r.rend_medio IS NULL OR NOT {BAIXA})"  # inclui setor sem renda divulgada
IDOSO = "f.grupo_prioritario = '60 ou mais'"

# ---------- blocos SQL reaproveitados ----------
POP_SETOR = """
  SELECT p.sk_territorio, sum(p.qtd_pessoas) AS populacao,
         sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario = '60 ou mais') AS idosos,
         count(*) = 22 AS completo
  FROM dw.f_populacao p JOIN dw.d_faixa_etaria f USING (sk_faixa)
  GROUP BY 1"""
ENT_SETOR = """
  SELECT sk_territorio, livre_sim, livre_univ, rampa_sim, rampa_univ,
         100.0 * rampa_sim / NULLIF(rampa_univ, 0) AS pct_rampa,
         100.0 * livre_sim / NULLIF(livre_univ, 0) AS pct_sem_obstaculo
  FROM (SELECT e.sk_territorio,
               sum(e.qtd_universo - e.qtd_condicao) FILTER (WHERE i.nome = 'Obstáculo na calçada')  AS livre_sim,
               sum(e.qtd_universo)                  FILTER (WHERE i.nome = 'Obstáculo na calçada')  AS livre_univ,
               sum(e.qtd_condicao)                  FILTER (WHERE i.nome = 'Rampa para cadeirante') AS rampa_sim,
               sum(e.qtd_universo)                  FILTER (WHERE i.nome = 'Rampa para cadeirante') AS rampa_univ
        FROM dw.f_entorno e JOIN dw.d_indicador i USING (sk_indicador)
        GROUP BY 1) s"""
REN_SETOR = """
  SELECT sk_territorio, rend_medio FROM dw.f_renda WHERE NOT dado_suprimido"""
BASE = f"""
WITH pop AS ({POP_SETOR}), ent AS ({ENT_SETOR}), ren AS ({REN_SETOR}),
base AS (
  SELECT t.cd_setor, t.nm_distrito, pop.populacao, pop.idosos,
         100.0 * pop.idosos / pop.populacao AS pct_idosos, ren.rend_medio,
         ent.pct_rampa, ent.pct_sem_obstaculo
  FROM pop JOIN ren USING (sk_territorio) LEFT JOIN ent USING (sk_territorio)
  JOIN dw.d_territorio t USING (sk_territorio)
  WHERE pop.completo AND pop.populacao > 0),
cortes AS (
  SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY pct_idosos) AS med_idosos FROM base),
prioritarios AS (
  SELECT b.* FROM base b, cortes c
  WHERE b.pct_idosos > c.med_idosos AND b.rend_medio <= $limite_sm * 1212)"""
# junções comuns: população por setor com a renda do setor (grão setor: não multiplica linhas)
FROM_POP_RENDA = """FROM dw.f_populacao p JOIN dw.d_territorio t USING (sk_territorio)
JOIN dw.d_faixa_etaria f USING (sk_faixa)
LEFT JOIN dw.f_renda r USING (sk_territorio, sk_censo)"""


def favoravel(nome, condicao="TRUE"):
    return (f"round(100.0 * sum(CASE i.sentido WHEN 'favoravel' THEN e.qtd_condicao "
            f"ELSE e.qtd_universo - e.qtd_condicao END) FILTER (WHERE i.nome = '{nome}' AND {condicao}) "
            f"/ NULLIF(sum(e.qtd_universo) FILTER (WHERE i.nome = '{nome}' AND {condicao}), 0), 1)")


_ids = iter(range(1, 100))


def alvo(sql, ref="A"):
    return {"refId": ref, "datasource": DS, "editorMode": "code", "format": "table",
            "rawQuery": True, "rawSql": sql.strip()}


def painel(tipo, titulo, gp, sql, descricao="", opcoes=None, campos=None, overrides=None, alvos=None):
    return {
        "id": next(_ids), "type": tipo, "title": titulo, "description": descricao,
        "datasource": DS, "gridPos": dict(zip("xywh", gp)),
        "targets": alvos or [alvo(sql)],
        "options": opcoes or {},
        "fieldConfig": {"defaults": campos or {}, "overrides": overrides or []},
    }


def stat(titulo, gp, sql, unidade="short", decimais=0, cor="#257de0", descricao=""):
    return painel("stat", titulo, gp, sql, descricao,
                  {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                   "colorMode": "value", "graphMode": "none", "textMode": "value", "justifyMode": "center"},
                  {"unit": unidade, "decimals": decimais,
                   "color": {"mode": "fixed", "fixedColor": cor}})


def barras(titulo, gp, sql, descricao="", horizontal=False, empilhado=False, unidade="short",
           cores=None, maximo=None):
    campos = {"unit": unidade, "color": {"mode": "palette-classic"},
              "custom": {"fillOpacity": 90, "lineWidth": 0, "gradientMode": "none"}}
    if maximo is not None:
        campos["max"] = maximo
        campos["min"] = 0
    overrides = [{"matcher": {"id": "byName", "options": nome},
                  "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": cor}}]}
                 for nome, cor in (cores or {}).items()]
    return painel("barchart", titulo, gp, sql, descricao,
                  {"orientation": "horizontal" if horizontal else "vertical",
                   "stacking": "normal" if empilhado else "none",
                   "showValue": "auto", "groupWidth": 0.75, "barWidth": 0.9,
                   "xTickLabelRotation": 0, "legend": {"showLegend": True, "displayMode": "list",
                                                       "placement": "bottom"},
                   "tooltip": {"mode": "multi", "sort": "none"}},
                  campos, overrides)


def tabela(titulo, gp, sql, descricao="", overrides=None, campos=None):
    return painel("table", titulo, gp, sql, descricao,
                  {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
                  campos or {"custom": {"align": "auto"}}, overrides)


def pct_col(nome, cor_celula=False):
    props = [{"id": "unit", "value": "percent"}, {"id": "decimals", "value": 1}]
    if cor_celula:
        props += [{"id": "custom.cellOptions", "value": {"type": "color-background", "mode": "gradient"}},
                  {"id": "color", "value": {"mode": "continuous-blues"}},
                  {"id": "min", "value": 0}, {"id": "max", "value": 100}]
    return {"matcher": {"id": "byName", "options": nome}, "properties": props}


def brl_col(nome):
    return {"matcher": {"id": "byName", "options": nome},
            "properties": [{"id": "unit", "value": "currencyBRL"}, {"id": "decimals", "value": 0}]}


def linha(titulo, y):
    return {"id": next(_ids), "type": "row", "title": titulo, "collapsed": False,
            "gridPos": {"x": 0, "y": y, "w": 24, "h": 1}, "panels": []}


P = []
# ---------- Indicadores-chave ----------
P.append(linha("Visão geral — idosos e baixa renda, São Carlos, Censo 2022", 0))
P.append(stat("População", (0, 1, 4, 4), f"""SELECT sum(p.qtd_pessoas)
FROM dw.f_populacao p JOIN dw.d_territorio t USING (sk_territorio)
WHERE {FILTRO}"""))
P.append(stat("Idosos (60+)", (4, 1, 4, 4), f"""SELECT sum(p.qtd_pessoas)
FROM dw.f_populacao p JOIN dw.d_territorio t USING (sk_territorio) JOIN dw.d_faixa_etaria f USING (sk_faixa)
WHERE {FILTRO} AND {IDOSO}"""))
P.append(stat("% de idosos", (8, 1, 4, 4), f"""SELECT 100.0 * sum(p.qtd_pessoas) FILTER (WHERE {IDOSO})
       / sum(p.qtd_pessoas)
FROM dw.f_populacao p JOIN dw.d_territorio t USING (sk_territorio) JOIN dw.d_faixa_etaria f USING (sk_faixa)
WHERE {FILTRO}""", "percent", 1))
P.append(stat("Idosos em setores de baixa renda", (12, 1, 4, 4), f"""SELECT sum(p.qtd_pessoas)
{FROM_POP_RENDA}
WHERE {FILTRO} AND {IDOSO} AND {BAIXA}""", cor=CAT[1],
              descricao="Setor de baixa renda: rendimento médio do responsável até $limite_sm SM (SM 2022 = R$ 1.212)."))
P.append(stat("% dos idosos em setores de baixa renda", (16, 1, 4, 4), f"""SELECT
  100.0 * sum(p.qtd_pessoas) FILTER (WHERE {BAIXA}) / sum(p.qtd_pessoas)
{FROM_POP_RENDA}
WHERE {FILTRO} AND {IDOSO}""", "percent", 1, CAT[1]))
P.append(stat("Setores prioritários (Q6)", (20, 1, 4, 4),
              BASE + "\nSELECT count(*) FROM prioritarios WHERE nm_distrito IN ($distrito)",
              cor=CAT[1], descricao="% de idosos acima da mediana municipal e renda até $limite_sm SM."))

# ---------- Q1 e Q2 ----------
P.append(linha("Onde estão os idosos de baixa renda (Q1 roll-up, Q2 drill-down)", 5))
P.append(barras("Q1 · Idosos por distrito e renda do setor (roll-up setor → distrito)", (0, 6, 12, 9), f"""
SELECT t.nm_distrito AS distrito,
       sum(p.qtd_pessoas) FILTER (WHERE {BAIXA})     AS "Setores de baixa renda",
       sum(p.qtd_pessoas) FILTER (WHERE {NAO_BAIXA}) AS "Demais setores"
{FROM_POP_RENDA}
WHERE {FILTRO} AND {IDOSO}
GROUP BY 1 ORDER BY 2 DESC NULLS LAST""",
                   "Decisão: onde reforçar CRAS, centro-dia do idoso e busca ativa.",
                   horizontal=True, empilhado=True,
                   cores={"Setores de baixa renda": CAT[1], "Demais setores": AZUL_CLARO}))
P.append(tabela("Q1 · Roll-up com total municipal (GROUP BY ROLLUP)", (12, 6, 12, 9), f"""
SELECT COALESCE(t.nm_distrito, 'São Carlos (total)') AS distrito,
       sum(p.qtd_pessoas) AS populacao,
       sum(p.qtd_pessoas) FILTER (WHERE {IDOSO}) AS idosos,
       100.0 * sum(p.qtd_pessoas) FILTER (WHERE {IDOSO}) / sum(p.qtd_pessoas) AS pct_idosos,
       sum(p.qtd_pessoas) FILTER (WHERE {IDOSO} AND {BAIXA}) AS idosos_baixa_renda,
       100.0 * sum(p.qtd_pessoas) FILTER (WHERE {IDOSO} AND {BAIXA})
             / sum(p.qtd_pessoas) FILTER (WHERE {IDOSO}) AS pct_idosos_em_baixa_renda
{FROM_POP_RENDA}
WHERE {FILTRO}
GROUP BY ROLLUP (t.nm_distrito)
ORDER BY GROUPING(t.nm_distrito), idosos_baixa_renda DESC NULLS LAST""",
                overrides=[pct_col("pct_idosos"), pct_col("pct_idosos_em_baixa_renda", True)]))
P.append(barras("Q2 · Drill-down do grupo 60+: faixa × renda do setor, por distrito", (0, 15, 24, 9), f"""
SELECT t.nm_distrito AS distrito,
       sum(p.qtd_pessoas) FILTER (WHERE f.rotulo = '70 ou mais' AND {BAIXA})     AS "70 ou mais · baixa renda",
       sum(p.qtd_pessoas) FILTER (WHERE f.rotulo = '60 a 69' AND {BAIXA})        AS "60 a 69 · baixa renda",
       sum(p.qtd_pessoas) FILTER (WHERE f.rotulo = '70 ou mais' AND {NAO_BAIXA}) AS "70 ou mais · demais setores",
       sum(p.qtd_pessoas) FILTER (WHERE f.rotulo = '60 a 69' AND {NAO_BAIXA})    AS "60 a 69 · demais setores"
{FROM_POP_RENDA}
WHERE {FILTRO} AND {IDOSO}
GROUP BY 1 ORDER BY sum(p.qtd_pessoas) FILTER (WHERE {BAIXA}) DESC NULLS LAST""",
                   "70+ em setores de baixa renda: público de cuidador/acompanhante domiciliar, centro-dia e ILPI.",
                   horizontal=True, empilhado=True,
                   cores={"70 ou mais · baixa renda": CAT[1], "60 a 69 · baixa renda": LARANJA_CLARO,
                          "70 ou mais · demais setores": CAT[0], "60 a 69 · demais setores": AZUL_CLARO}))

# ---------- Q3 e Q4 ----------
P.append(linha("Calçada e renda (Q3 slice & dice) · Idosos por faixa de renda (Q4 pivot)", 24))
R_BAIXA = "r.rend_medio <= $limite_sm * 1212"
R_DEMAIS = "r.rend_medio > $limite_sm * 1212"
P.append(barras("Q3 · Setores urbanos: % de moradores em situação favorável, baixa renda × demais",
                (0, 25, 12, 10), f"""
SELECT t.nm_distrito AS distrito,
       {favoravel('Obstáculo na calçada', R_BAIXA)}   AS "Sem obstáculo · baixa renda",
       {favoravel('Obstáculo na calçada', R_DEMAIS)}  AS "Sem obstáculo · demais",
       {favoravel('Rampa para cadeirante', R_BAIXA)}  AS "Rampa · baixa renda",
       {favoravel('Rampa para cadeirante', R_DEMAIS)} AS "Rampa · demais"
FROM dw.f_entorno e JOIN dw.d_territorio t USING (sk_territorio)
JOIN dw.d_censo c USING (sk_censo) JOIN dw.d_indicador i USING (sk_indicador)
JOIN dw.f_renda r USING (sk_territorio, sk_censo)
WHERE c.ano_referencia = 2022 AND i.tema = 'Circulação'
  AND t.situacao_setor = 'Urbana' AND NOT r.dado_suprimido AND {FILTRO}
GROUP BY 1 ORDER BY 1""",
                "Slice: Censo 2022, tema Circulação. Dice: setores urbanos com renda divulgada. "
                "Onde a baixa renda tem calçada pior, a adequação tende a ser obra pública.",
                unidade="percent", maximo=100,
                cores={"Sem obstáculo · baixa renda": CAT[1], "Sem obstáculo · demais": AZUL_CLARO,
                       "Rampa · baixa renda": "#c4501a", "Rampa · demais": CAT[0]}))
FAIXAS = ["até 1,5 SM", "1,5 a 2 SM", "2 a 3 SM", "3 a 5 SM", "mais de 5 SM"]
CASE_FAIXA = """CASE WHEN r.rend_medio <= 1.5 * 1212 THEN 1 WHEN r.rend_medio <= 2 * 1212 THEN 2
            WHEN r.rend_medio <= 3 * 1212 THEN 3 WHEN r.rend_medio <= 5 * 1212 THEN 4 ELSE 5 END"""
colunas_q4 = ",\n".join(f'       sum(qtd_pessoas) FILTER (WHERE faixa = {k}) AS "{nome}"'
                        for k, nome in enumerate(FAIXAS, 1))
P.append(tabela("Q4 · Pivot distrito × faixa de renda do setor (número de idosos)", (12, 25, 12, 10), f"""
WITH idosos AS (
  SELECT t.nm_distrito, p.qtd_pessoas,
         CASE WHEN r.rend_medio IS NULL THEN 0 ELSE {CASE_FAIXA} END AS faixa
  {FROM_POP_RENDA}
  WHERE {FILTRO} AND {IDOSO})
SELECT COALESCE(nm_distrito, 'São Carlos (total)') AS distrito,
{colunas_q4},
       sum(qtd_pessoas) FILTER (WHERE faixa = 0) AS "sem informação",
       sum(qtd_pessoas) AS total
FROM idosos
GROUP BY ROLLUP (nm_distrito)
ORDER BY GROUPING(nm_distrito), sum(qtd_pessoas) FILTER (WHERE faixa IN (1, 2)) DESC NULLS LAST""",
                "Faixas fixas em salários mínimos de 2022 (R$ 1.212). As duas primeiras colunas são a baixa renda "
                "do critério padrão (até 2 SM). Decisão: dimensionar a oferta socioassistencial por distrito.",
                overrides=[{"matcher": {"id": "byName", "options": nome},
                            "properties": [{"id": "custom.cellOptions",
                                            "value": {"type": "color-background", "mode": "gradient"}},
                                           {"id": "color", "value": {"mode": "continuous-blues"}}]}
                           for nome in FAIXAS]))

# ---------- Q5 ----------
P.append(linha("Faixas de renda (Q5 drill-across)", 35))
Q5 = f"""
WITH pop AS ({POP_SETOR}), ent AS ({ENT_SETOR}),
ren AS (
  SELECT r.sk_territorio, r.qtd_responsaveis, r.rend_medio, {CASE_FAIXA} AS ordem
  FROM dw.f_renda r WHERE NOT r.dado_suprimido)
SELECT (ARRAY{FAIXAS!r})[ren.ordem] AS faixa_renda,
       {{medida}}
FROM ren JOIN pop USING (sk_territorio) LEFT JOIN ent USING (sk_territorio)
JOIN dw.d_territorio t USING (sk_territorio)
WHERE {FILTRO}
GROUP BY ren.ordem ORDER BY ren.ordem"""
P.append(barras("Q5 · Idosos por faixa de renda do setor", (0, 36, 12, 9),
                Q5.replace("{medida}", 'sum(pop.idosos) AS "Idosos (60+)", '
                                       '100.0 * sum(pop.idosos) / sum(pop.populacao) AS "% de idosos"'),
                "F_Renda × F_Populacao. Faixas fixas em salários mínimos de 2022.",
                cores={"Idosos (60+)": CAT[1], "% de idosos": CAT[0]}))
P[-1]["fieldConfig"]["overrides"].append({"matcher": {"id": "byName", "options": "% de idosos"},
                                          "properties": [{"id": "unit", "value": "percent"},
                                                         {"id": "decimals", "value": 1},
                                                         {"id": "custom.axisPlacement", "value": "right"}]})
P.append(barras("Q5 · Calçada por faixa de renda do setor (% de moradores em situação favorável)",
                (12, 36, 12, 9),
                Q5.replace("{medida}", """
       100.0 * sum(ent.livre_sim) / NULLIF(sum(ent.livre_univ), 0) AS "Calçada sem obstáculo",
       100.0 * sum(ent.rampa_sim) / NULLIF(sum(ent.rampa_univ), 0) AS "Rampa"
"""),
                "F_Renda × F_Entorno: moradores em situação favorável / moradores pesquisados, por faixa.",
                unidade="percent", maximo=100,
                cores={"Calçada sem obstáculo": CAT[3], "Rampa": CAT[4]}))

# ---------- Q6 ----------
P.append(linha("Setores prioritários: muitos idosos e baixa renda (Q6 drill-across)", 45))
mapa = painel("geomap", "Q6 · Mapa: % de idosos por setor (azul) e setores prioritários (laranja)", (0, 46, 12, 16), "",
              "Centroides dos setores (malha IBGE 2022). Tamanho = número de idosos.",
              {"view": {"id": "coords", "lat": -22.012, "lon": -47.89, "zoom": 12.3},
               "controls": {"showZoom": True, "mouseWheelZoom": True, "showAttribution": True},
               "basemap": {"type": "default", "name": "Mapa base"},
               "tooltip": {"mode": "details"},
               "layers": [
                   {"type": "markers", "name": "Setores", "tooltip": True,
                    "location": {"mode": "coords", "latitude": "lat", "longitude": "lon"},
                    "filterData": {"id": "byRefId", "options": "A"},
                    "config": {"showLegend": True,
                               "style": {"size": {"field": "idosos", "min": 3, "max": 14, "fixed": 5},
                                         "color": {"field": "pct_idosos"}, "opacity": 0.75,
                                         "symbol": {"mode": "fixed", "fixed": "img/icons/marker/circle.svg"}}}},
                   {"type": "markers", "name": "Prioritários (Q6)", "tooltip": True,
                    "location": {"mode": "coords", "latitude": "lat", "longitude": "lon"},
                    "filterData": {"id": "byRefId", "options": "B"},
                    "config": {"showLegend": True,
                               "style": {"size": {"fixed": 9}, "color": {"fixed": CAT[1]}, "opacity": 0.95,
                                         "symbol": {"mode": "fixed", "fixed": "img/icons/marker/circle.svg"}}}}]},
              {"color": {"mode": "continuous-blues"}, "unit": "short"},
              [pct_col("pct_idosos"), brl_col("rend_medio")],
              alvos=[alvo(BASE + """
SELECT b.cd_setor, b.nm_distrito AS distrito, b.idosos, b.pct_idosos, b.rend_medio, g.lat, g.lon
FROM base b JOIN dw.aux_geo_setor g USING (cd_setor)
WHERE b.nm_distrito IN ($distrito)""", "A"),
                     alvo(BASE + """
SELECT p.cd_setor, p.nm_distrito AS distrito, p.idosos, p.pct_idosos, p.rend_medio, g.lat, g.lon
FROM prioritarios p JOIN dw.aux_geo_setor g USING (cd_setor)
WHERE p.nm_distrito IN ($distrito)""", "B")])
P.append(mapa)
disp = painel("xychart", "Q6 · Envelhecimento × renda por setor", (12, 46, 12, 16), "",
              "Cada ponto é um setor. Prioritários: % de idosos acima da mediana municipal e renda até $limite_sm SM.",
              {"mapping": "manual", "series": [
                  {"name": "Demais setores", "frame": 0, "x": {"matcher": {"id": "byName", "options": "pct_idosos"}},
                   "y": {"matcher": {"id": "byName", "options": "rend_medio"}},
                   "color": {"matcher": {"id": "byName", "options": "rend_medio"}, "fixed": AZUL_CLARO},
                   "size": {"fixed": 5}},
                  {"name": "Prioritários (Q6)", "frame": 1, "x": {"matcher": {"id": "byName", "options": "pct_idosos"}},
                   "y": {"matcher": {"id": "byName", "options": "rend_medio"}},
                   "color": {"fixed": CAT[1]}, "size": {"fixed": 8}}],
               "legend": {"showLegend": True, "displayMode": "list", "placement": "bottom"},
               "tooltip": {"mode": "single"}},
              {"custom": {"show": "points", "pointSize": {"fixed": 5}}},
              [{"matcher": {"id": "byFrameRefID", "options": "A"},
                "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": AZUL_CLARO}}]},
               {"matcher": {"id": "byFrameRefID", "options": "B"},
                "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": CAT[1]}}]},
               {"matcher": {"id": "byName", "options": "pct_idosos"},
                "properties": [{"id": "unit", "value": "percent"}]},
               {"matcher": {"id": "byName", "options": "rend_medio"},
                "properties": [{"id": "unit", "value": "currencyBRL"},
                               {"id": "custom.scaleDistribution", "value": {"type": "log", "log": 10}}]}],
              alvos=[alvo(BASE + """
SELECT b.pct_idosos, b.rend_medio, b.cd_setor FROM base b
WHERE b.nm_distrito IN ($distrito)
  AND b.cd_setor NOT IN (SELECT cd_setor FROM prioritarios)""", "A"),
                     alvo(BASE + """
SELECT p.pct_idosos, p.rend_medio, p.cd_setor FROM prioritarios p
WHERE p.nm_distrito IN ($distrito)""", "B")])
disp["fieldConfig"]["defaults"]["custom"]["axisLabel"] = ""
P.append(disp)
P.append(tabela("Q6 · Lista de setores prioritários (busca ativa e vistoria)", (0, 62, 24, 10), BASE + """
SELECT p.cd_setor, p.nm_distrito AS distrito, p.populacao, p.idosos,
       p.pct_idosos, p.rend_medio, p.pct_rampa, p.pct_sem_obstaculo
FROM prioritarios p
WHERE p.nm_distrito IN ($distrito)
ORDER BY p.idosos DESC""", "Ordenada pelo número de idosos. Rampa e calçada sem obstáculo orientam a vistoria "
                           "(vazias em setor rural ou sem pesquisa do entorno).",
                overrides=[pct_col("pct_idosos"), pct_col("pct_rampa", True), pct_col("pct_sem_obstaculo", True),
                           brl_col("rend_medio")]))

dashboard = {
    "uid": "olap-sao-carlos",
    "title": "Envelhecimento e baixa renda — São Carlos (Censo 2022)",
    "description": "SCC0245 — TP2. Data warehouse (constelação de fatos) no PostgreSQL.",
    "tags": ["SCC0245", "Censo 2022", "OLAP"],
    "timezone": "browser", "editable": True, "graphTooltip": 0,
    "schemaVersion": 39, "version": 1, "refresh": "",
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {"hidden": True},
    "templating": {"list": [{
        "name": "distrito", "label": "Distrito", "type": "query", "datasource": DS,
        "query": "SELECT DISTINCT nm_distrito FROM dw.d_territorio ORDER BY 1",
        "definition": "SELECT DISTINCT nm_distrito FROM dw.d_territorio ORDER BY 1",
        "refresh": 1, "multi": True, "includeAll": True,
        "current": {"selected": True, "text": ["All"], "value": ["$__all"]},
        "sort": 1,
    }, {
        "name": "limite_sm", "label": "Baixa renda: renda média do responsável até", "type": "custom",
        "query": "1 SM : 1,1.5 SM : 1.5,2 SM : 2,3 SM : 3",
        "multi": False, "includeAll": False,
        "current": {"selected": True, "text": "2 SM", "value": "2"},
        "options": [{"selected": v == "2", "text": f"{v} SM", "value": v} for v in ["1", "1.5", "2", "3"]],
    }]},
    "panels": P,
}

saida = Path(__file__).resolve().parent / "dashboards" / "olap.json"
saida.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2))
print(f"{saida.name}: {len(P)} painéis")
