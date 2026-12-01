"""Executa as consultas analíticas no PostgreSQL e gera, para cada uma:
  resultados/qN.csv  — resultado tabular
  resultados/qN.tex  — tabela booktabs para os slides
  figs/qN.png        — gráfico
Uso: .venv/bin/python viz/graficos.py   (variável PGURL opcional)
"""
import csv
import os
from decimal import Decimal
from statistics import median
from pathlib import Path

import geopandas as gpd
import matplotlib
import psycopg

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CONSULTAS = RAIZ / "sql" / "consultas"
RES, FIGS = RAIZ / "resultados", RAIZ / "figs"
PGURL = os.environ.get("PGURL", "postgresql://localhost:5433/olap")
MALHA = RAIZ / "dados" / "brutos" / "SP_setores_CD2022.gpkg"

# Paleta categórica de ordem fixa (validada; ver skill dataviz) e rampa sequencial azul
CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SEQ = LinearSegmentedColormap.from_list("azul", ["#cce3fd", "#84b9f3", "#257de0", "#1757ac", "#0e3d7e"])
TXT, TXT2, GRADE = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": GRADE,
    "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRADE, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlecolor": TXT,
    "axes.titlelocation": "left", "legend.frameon": False, "figure.dpi": 150,
})


def executar(cur, arquivo):
    """Executa um .sql (pode ter vários comandos) e devolve os conjuntos de resultados."""
    cur.execute((CONSULTAS / arquivo).read_text())
    conjuntos = []
    while True:
        if cur.description:
            cols = [d.name for d in cur.description]
            conjuntos.append((cols, [list(r) for r in cur.fetchall()]))
        if not cur.nextset():
            break
    return conjuntos


def fmt(v):
    if v is None:
        return "--"
    if isinstance(v, Decimal) and v == v.to_integral_value() and v.as_tuple().exponent >= 0:
        v = int(v)
    if isinstance(v, (float, Decimal)):
        return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if isinstance(v, int):
        return f"{v:,}".replace(",", ".")
    return str(v)


def salvar(nome, cols, linhas, max_linhas=None):
    with open(RES / f"{nome}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(linhas)
    esc = lambda s: s.replace("_", r"\_").replace("%", r"\%").replace("&", r"\&").replace("*", "").strip()
    corpo = linhas if max_linhas is None else linhas[:max_linhas]
    tex = [r"\begin{tabular}{" + "l" + "r" * (len(cols) - 1) + "}", r"\toprule",
           " & ".join(esc(c) for c in cols) + r" \\", r"\midrule"]
    tex += [" & ".join(esc(fmt(v)) for v in r) + r" \\" for r in corpo]
    if max_linhas is not None and len(linhas) > max_linhas:
        tex.append(r"\multicolumn{%d}{c}{\dots\ (%d linhas no total)} \\" % (len(cols), len(linhas)))
    tex += [r"\bottomrule", r"\end{tabular}"]
    (RES / f"{nome}.tex").write_text("\n".join(tex) + "\n")


def fechar(fig, nome):
    fig.tight_layout()
    fig.savefig(FIGS / f"{nome}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


SM = 1212                      # salário mínimo de 2022 (R$)
BAIXA, DEMAIS = "Baixa renda (até 2 SM)", "Demais setores"
LARANJA_CLARO, AZUL_CLARO = "#f8b08a", "#b6d5f8"


def g_q1(cols, linhas):
    dados = [r for r in linhas if not str(r[0]).startswith("*")][::-1]
    nomes = [r[0] for r in dados]
    baixa = [r[4] for r in dados]
    demais = [r[2] - r[4] for r in dados]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    ax.barh(nomes, baixa, color=CAT[1], height=0.6, label="Idosos em setores de baixa renda (até 2 SM)")
    bars = ax.barh(nomes, demais, left=baixa, color=AZUL_CLARO, height=0.6, label="Idosos nos demais setores")
    for b, r in zip(bars, dados):
        ax.text(b.get_x() + b.get_width(), b.get_y() + b.get_height() / 2,
                f"  {fmt(r[4])} de {fmt(r[2])} em baixa renda ({fmt(r[5])}%)",
                va="center", color=TXT, fontsize=10)
    ax.set_xlim(0, max(r[2] for r in dados) * 1.6)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Pessoas com 60 anos ou mais")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax.set_title("Q1 · Idosos por distrito e renda do setor (roll-up setor → distrito)")
    fechar(fig, "q1")


def g_q2(cols, linhas):
    dados = [r for r in linhas if r[0] != "** São Carlos **"]
    distritos = sorted({r[0] for r in dados},
                       key=lambda d: -sum(r[3] for r in dados if r[0] == d and r[2] == BAIXA))
    series = [("70 ou mais", BAIXA, CAT[1]), ("60 a 69", BAIXA, LARANJA_CLARO),
              ("70 ou mais", DEMAIS, CAT[0]), ("60 a 69", DEMAIS, AZUL_CLARO)]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    esquerda = [0] * len(distritos)
    for faixa, renda, cor in series:
        vals = [next((r[3] for r in dados if r[0] == d and r[1] == faixa and r[2] == renda), 0)
                for d in distritos]
        rotulo = f"{faixa} · {'baixa renda' if renda == BAIXA else 'demais setores'}"
        ax.barh(distritos[::-1], vals[::-1], left=esquerda[::-1], color=cor, height=0.6,
                edgecolor="white", linewidth=2, label=rotulo)
        esquerda = [a + b for a, b in zip(esquerda, vals)]
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Pessoas com 60 anos ou mais")
    ax.legend(ncol=2, loc="lower right")
    ax.set_title("Q2 · Drill-down do grupo 60+ por faixa e renda do setor")
    fechar(fig, "q2")


def g_q3(cols, linhas):
    distritos = sorted({r[0] for r in linhas})
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    w = 0.38
    for ax, ind in zip(axes, ["Calçada sem obstáculo", "Rampa para cadeirante"]):
        for k, (renda, cor) in enumerate([(BAIXA, CAT[1]), (DEMAIS, CAT[0])]):
            vals = [next((float(r[5]) for r in linhas if r[0] == d and r[1] == ind and r[2] == renda),
                         float("nan")) for d in distritos]
            xs = [i + (k - 0.5) * w for i in range(len(distritos))]
            ax.bar(xs, vals, width=w - 0.04, color=cor,
                   label="Setores de baixa renda (até 2 SM)" if renda == BAIXA else "Demais setores")
            for x, v in zip(xs, vals):
                if v == v:
                    ax.text(x, v + 1.5, f"{v:.0f}", ha="center", fontsize=8, color=TXT)
        ax.set_xticks(range(len(distritos)), [d.replace(" São-Carlense", "\nSão-Carlense") for d in distritos],
                      fontsize=8)
        ax.set_ylim(0, 110)
        ax.grid(axis="x", visible=False)
        ax.set_title(ind, fontsize=11)
    axes[0].set_ylabel("% de moradores em situação favorável")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("Q3 · Calçada nos setores urbanos: baixa renda × demais, por distrito",
                 x=0.01, ha="left", fontweight="bold", color=TXT)
    fechar(fig, "q3")


def g_q4(cols, linhas):
    dados = [r for r in linhas if not str(r[0]).startswith("*")]
    nomes = [r[0] for r in dados]
    faixas = cols[1:6]
    mat = [[float(v) if v is not None else float("nan") for v in r[1:6]] for r in dados]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    im = ax.imshow(mat, cmap=SEQ, vmin=0, vmax=max(v for r in mat for v in r if v == v), aspect="auto")
    ax.set_xticks(range(len(faixas)), faixas)
    ax.set_yticks(range(len(nomes)), nomes)
    ax.grid(False)
    limite = 0.55 * im.get_clim()[1]
    for i, r in enumerate(mat):
        for j, v in enumerate(r):
            ax.text(j, i, fmt(int(v)) if v == v else "–", ha="center", va="center", fontsize=10,
                    color="white" if v == v and v > limite else TXT)
    ax.axvline(1.5, color=CAT[1], lw=2)
    ax.text(1.5, -0.65, "← baixa renda (até 2 SM)  ", ha="right", va="bottom", color=CAT[1], fontsize=9)
    cb = fig.colorbar(im, ax=ax, fraction=0.03)
    cb.set_label("Idosos (60+)")
    ax.set_title("Q4 · Pivot distrito × faixa de renda do setor (número de idosos)", pad=18)
    fechar(fig, "q4")


def g_q5(cols, linhas):
    dados = [r for r in linhas if r[0] != "Total"]
    rot = [f"{r[0]}\nR$ {fmt(int(r[2]))}" for r in dados]
    cores = [CAT[1] if i < 2 else CAT[0] for i in range(len(dados))]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    vals = [float(r[4]) for r in dados]
    bars = ax.bar(rot, vals, color=cores, width=0.6)
    for b, r in zip(bars, dados):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{fmt(r[4])}\n({fmt(r[5])}% da pop.)",
                ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, max(vals) * 1.25)
    ax.set_title("Idosos (60+) e % na população", fontsize=11)
    ax = axes[1]
    w = 0.38
    for k, (idx, nome, cor) in enumerate([(6, "Calçada sem obstáculo", CAT[3]), (7, "Rampa", CAT[4])]):
        xs = [i + (k - 0.5) * w for i in range(len(dados))]
        vs = [float(r[idx]) for r in dados]
        ax.bar(xs, vs, width=w - 0.04, color=cor, label=nome)
        for x, v in zip(xs, vs):
            ax.text(x, v + 1, f"{v:.0f}", ha="center", fontsize=8)
    ax.set_xticks(range(len(dados)), rot)
    ax.set_ylim(0, 75)
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title("% de moradores em situação favorável", fontsize=11)
    for ax in axes:
        ax.grid(axis="x", visible=False)
        ax.tick_params(axis="x", labelsize=8)
        ax.set_xlabel("Faixa de renda do setor (SM de 2022) e rend. médio ponderado", fontsize=9)
    fig.suptitle("Q5 · Envelhecimento e calçada por faixa de renda do setor (laranja = baixa renda)",
                 x=0.01, ha="left", fontweight="bold", color=TXT)
    fechar(fig, "q5")


def g_q6(base, prioritarios):
    """Dispersão de todos os setores + mapa coroplético com os prioritários destacados."""
    sel = {r[0] for r in prioritarios}
    fig, ax = plt.subplots(figsize=(9, 5))
    outros = [r for r in base if r[0] not in sel]
    ax.scatter([r[3] for r in outros], [r[4] for r in outros], s=18, color=AZUL_CLARO,
               edgecolor="white", linewidth=0.6, label="Demais setores")
    pri = [r for r in base if r[0] in sel]
    ax.scatter([r[3] for r in pri], [r[4] for r in pri], s=40, color=CAT[1],
               edgecolor="white", linewidth=0.8, label="Prioritários (Q6)")
    med_x = median(r[3] for r in base)
    ax.set_yscale("log")
    ax.axvline(med_x, color=TXT2, lw=1, ls="--")
    ax.axhline(2 * SM, color=TXT2, lw=1, ls="--")
    topo = max(r[4] for r in base)
    ax.text(med_x, topo, f" mediana % idosos ({med_x:.1f}%)", color=TXT2, fontsize=9, va="top")
    ax.text(max(r[3] for r in base), 2 * SM * 0.93, "2 SM (R$ 2.424) ", color=TXT2, fontsize=9,
            ha="right", va="top")
    ax.set_yticks([1000, 2000, 3000, 5000, 10000, 15000],
                  ["R$ 1 mil", "R$ 2 mil", "R$ 3 mil", "R$ 5 mil", "R$ 10 mil", "R$ 15 mil"])
    ax.minorticks_off()
    ax.set_xlabel("% de idosos (60+) no setor")
    ax.set_ylabel("Rendimento médio do responsável (escala log)")
    ax.legend(loc="upper right")
    ax.set_title("Q6 · Setores: envelhecimento × renda (laranja = prioritários)")
    fechar(fig, "q6_dispersao")

    if not MALHA.exists():
        return
    geo = gpd.read_file(MALHA, where="CD_MUN = '3548906'")
    # enquadra a mancha urbana contínua da sede (distritos São Carlos, Vila Nery, Bela Vista)
    urb = geo[(geo["SITUACAO"] == "Urbana")
              & geo["NM_DIST"].isin(["São Carlos", "Vila Nery", "Bela Vista São-Carlense"])]
    dados = {r[0]: r for r in base}
    geo["pct_idosos"] = geo["CD_SETOR"].map(lambda c: dados[c][3] if c in dados else None)
    fig, ax = plt.subplots(figsize=(8, 8))
    geo.plot(ax=ax, color="#f2f2f2", edgecolor="white", linewidth=0.3)
    geo.dropna(subset=["pct_idosos"]).plot(ax=ax, column="pct_idosos", cmap=SEQ,
                                           edgecolor="white", linewidth=0.3, legend=True,
                                           legend_kwds={"label": "% de idosos (60+)", "shrink": 0.6})
    geo[geo["CD_SETOR"].isin(sel)].plot(ax=ax, facecolor="none", edgecolor=CAT[1], linewidth=1.8)
    xmin, ymin, xmax, ymax = urb.total_bounds
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_axis_off()
    ax.set_title("Q6 · Área urbana: % de idosos; contorno laranja = setores prioritários")
    fechar(fig, "q6_mapa")


# Mesma base da Q6 (setores com população completa e renda divulgada)
BASE_SETORES = """
WITH pop AS (SELECT p.sk_territorio, sum(p.qtd_pessoas) populacao,
                    sum(p.qtd_pessoas) FILTER (WHERE f.grupo_prioritario='60 ou mais') idosos,
                    count(*) = 22 completo
             FROM dw.f_populacao p JOIN dw.d_faixa_etaria f USING (sk_faixa) GROUP BY 1)
SELECT t.cd_setor, pop.populacao, pop.idosos,
       100.0*pop.idosos/pop.populacao AS pct_idosos, r.rend_medio
FROM pop JOIN dw.d_territorio t USING (sk_territorio)
JOIN dw.f_renda r USING (sk_territorio)
WHERE pop.completo AND pop.populacao > 0 AND NOT r.dado_suprimido
"""


def main():
    RES.mkdir(exist_ok=True)
    FIGS.mkdir(exist_ok=True)
    with psycopg.connect(PGURL, autocommit=True) as con, con.cursor() as cur:
        (c1, l1), = executar(cur, "q1_rollup_territorial.sql")
        salvar("q1", c1, l1); g_q1(c1, l1)
        (c2, l2), = executar(cur, "q2_drilldown_idosos.sql")
        salvar("q2", c2, l2, max_linhas=7); g_q2(c2, l2)
        (c3, l3), = executar(cur, "q3_slice_dice_circulacao.sql")
        salvar("q3", c3, l3); g_q3(c3, l3)
        (c4, l4), (c4b, l4b) = executar(cur, "q4_pivot_idosos_renda.sql")
        salvar("q4", c4, l4); salvar("q4b", c4b, l4b); g_q4(c4, l4)
        (c5, l5), = executar(cur, "q5_drill_across_faixa_renda.sql")
        salvar("q5", c5, l5); g_q5(c5, l5)
        (c6, l6), = executar(cur, "q6_drill_across_prioridade.sql")
        salvar("q6", c6, l6, max_linhas=10)
        cur.execute(BASE_SETORES)
        base = [[r[0], r[1], r[2], float(r[3]), float(r[4])] for r in cur.fetchall()]
        g_q6(base, l6)
        for arq in sorted(RES.glob("*.csv")):
            print(arq.name, sum(1 for _ in open(arq)) - 1, "linhas")


if __name__ == "__main__":
    main()
