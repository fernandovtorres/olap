# Envelhecimento e baixa renda em São Carlos — DW do Censo 2022 (SCC0245, TP2)

Data warehouse em PostgreSQL (constelação de fatos) sobre os agregados por setor censitário do
Censo 2022 do IBGE. O projeto inclui seis consultas OLAP (Q1–Q6), gráficos, slides e um dashboard
Grafana. O foco é localizar **idosos (60+) em setores de baixa renda**, para uso da Prefeitura em
política pública.

Um setor é de **baixa renda** quando o rendimento médio do responsável é de até 2 salários mínimos
de 2022 (SM = R$ 1.212). No dashboard, esse limite pode ser ajustado entre 1 e 3 SM.

Tudo roda localmente, sem serviços do sistema. O PostgreSQL usa um cluster próprio em `pgdata/`,
na porta **5433**. O Grafana usa a pasta `grafana/data/`, na porta **3000**.

---

## 1. Requisitos

| Ferramenta | Versão testada | Para quê |
|---|---|---|
| PostgreSQL (servidor + cliente + contrib) | 18 | DW; `initdb`, `pg_ctl`, `psql`, `createdb`; extensão `tablefunc` (Q4b) |
| Python 3 com `venv` | 3.14 | ETL, gráficos e geração do dashboard |
| `curl`, `unzip` | — | download dos arquivos do IBGE |
| Grafana OSS | 13.3 | dashboard (opcional) |

Espaço em disco: cerca de 550 MB de dados brutos, 430 MB do ambiente Python, 70 MB do banco e
600 MB do Grafana com plugins.

### Arch Linux

```bash
sudo pacman -S postgresql python curl unzip grafana
```

### Debian / Ubuntu

```bash
sudo apt install postgresql postgresql-contrib python3-venv curl unzip
# Os binários initdb/pg_ctl não ficam no PATH no Debian/Ubuntu:
export PATH="/usr/lib/postgresql/$(ls /usr/lib/postgresql | sort -V | tail -1)/bin:$PATH"
```

Para o Grafana no Debian/Ubuntu, use o repositório APT oficial da Grafana Labs
(<https://grafana.com/docs/grafana/latest/setup-grafana/installation/debian/>).

Não é preciso iniciar o serviço `postgresql` nem o `grafana-server` do sistema. Os scripts sobem
instâncias próprias, com o seu usuário.

---

## 2. Execução rápida

Rode tudo a partir da raiz do repositório:

```bash
# 1) Pipeline completo: download, banco, carga, validação, resultados e gráficos
./executar.sh

# 2) Camada do Grafana: papel somente-leitura e centroides dos setores (mapa)
export PGHOST=localhost PGPORT=5433 PGDATABASE=olap
psql -v ON_ERROR_STOP=1 -f sql/05_grafana.sql
.venv/bin/python etl/centroides.py

# 3) Dashboard (fica em primeiro plano; Ctrl+C encerra)
grafana/iniciar.sh
```

Depois, abra <http://127.0.0.1:3000>. O dashboard **"Envelhecimento e baixa renda — São Carlos
(Censo 2022)"** é a página inicial. O acesso anônimo é somente-leitura. Para editar, entre com
`admin` / `admin`.

> O passo 2 **não** faz parte do `executar.sh`. Repita-o sempre que rodar o `executar.sh`
> de novo: o `sql/01_esquema.sql` apaga e recria o schema `dw` (`DROP SCHEMA dw CASCADE`), o que
> remove a tabela de centroides e as permissões do usuário `grafana_ro`.

---

## 3. Passo a passo (o que cada etapa faz)

Todos os comandos abaixo partem da raiz do repositório com estas variáveis definidas:

```bash
export PGHOST=localhost PGPORT=5433 PGDATABASE=olap
export PGURL="postgresql://localhost:5433/olap"   # lida pelos scripts Python
```

### 3.1 Download dos dados do IBGE

```bash
./etl/baixar.sh
```

O script baixa os CSVs nacionais (básico, demografia, entorno, renda), os dicionários e a malha de
setores de SP para `dados/brutos/`, e grava `MANIFESTO.txt` com a data e o SHA-256 de cada arquivo.
Arquivos já baixados são reaproveitados.

### 3.2 Ambiente Python

```bash
python3 -m venv .venv
.venv/bin/pip install "psycopg[binary]" matplotlib geopandas pyogrio
```

### 3.3 Banco local (cluster próprio na porta 5433)

```bash
initdb -D "$PWD/pgdata" -U "$USER" --auth=trust --encoding=UTF8 --locale=C.UTF-8
pg_ctl -D "$PWD/pgdata" -o "-p 5433 -k $PWD/pgdata -c listen_addresses=localhost" \
       -l "$PWD/pgdata/log.txt" -w start
createdb olap
```

O cluster aceita conexões só de `localhost`, sem senha (`trust`). Não exponha essa porta.

### 3.4 Esquema, carga e validação

```bash
psql -v ON_ERROR_STOP=1 -q -f sql/01_esquema.sql   # schema dw: dimensões e fatos
psql -v ON_ERROR_STOP=1 -q -f sql/02_staging.sql   # schema stg: dados brutos como texto
.venv/bin/python etl/carregar.py                    # filtra São Carlos (3548906) e faz COPY
psql -v ON_ERROR_STOP=1 -q -f sql/03_povoamento.sql # staging → DW (trata 'X' do IBGE)
psql -v ON_ERROR_STOP=1    -f sql/04_validacao.sql  # contagens e conferências de totais
```

### 3.5 Consultas, resultados e gráficos

```bash
.venv/bin/python viz/graficos.py
```

O script executa `sql/consultas/q1…q6` e gera, para cada consulta:

- `resultados/qN.csv` — resultado tabular;
- `resultados/qN.tex` — tabela usada nos slides;
- `figs/qN.png` — gráfico; a Q6 também gera `q6_dispersao.png` e `q6_mapa.png`.

Para rodar uma consulta avulsa:

```bash
psql -f sql/consultas/q6_drill_across_prioridade.sql
```

| Arquivo | Operação | Pergunta |
|---|---|---|
| `q1_rollup_territorial.sql` | roll-up setor → distrito → município | onde estão os idosos de baixa renda |
| `q2_drilldown_idosos.sql` | drill-down 60+ → faixa → faixa × renda | quantos 70+ vivem em setores de baixa renda |
| `q3_slice_dice_circulacao.sql` | slice & dice | calçada/rampa na baixa renda × demais setores |
| `q4_pivot_idosos_renda.sql` | pivot + `crosstab` | idosos por distrito × faixa de renda |
| `q5_drill_across_faixa_renda.sql` | drill-across + roll-up | envelhecimento e calçada por faixa de renda |
| `q6_drill_across_prioridade.sql` | drill-across | lista de setores prioritários |

### 3.6 Camada do Grafana

```bash
psql -v ON_ERROR_STOP=1 -f sql/05_grafana.sql  # papel grafana_ro + tabela dw.aux_geo_setor
.venv/bin/python etl/centroides.py              # centroides dos setores (malha IBGE 2022)
```

### 3.7 Dashboard

```bash
grafana/iniciar.sh
```

O script faz três coisas:

1. regenera `grafana/dashboards/olap.json` a partir de `grafana/gerar_dashboard.py`;
2. instala o plugin `grafana-postgresql-datasource` em `grafana/data/plugins` (só na primeira vez;
   precisa de internet);
3. sobe o Grafana com `grafana/grafana.ini`. A fonte de dados e o dashboard vêm de
   `grafana/provisioning/`.

Filtros no topo do dashboard:

- **Distrito**: uma seleção, várias ou todos.
- **Baixa renda: renda média do responsável até**: 1, 1,5, 2 (padrão) ou 3 SM. Afeta os
  indicadores, Q1–Q3 e os setores prioritários da Q6. As faixas da Q4 e da Q5 são fixas.

O script `iniciar.sh` assume o Grafana em `/usr/share/grafana`, que é o caminho dos pacotes do Arch
e do Debian/Ubuntu. Se o seu estiver em outro lugar, ajuste a variável `HOME_GRAFANA` no script.

---

## 4. Relatório e slides

Na raiz ficam `relatorio.tex` (relatório do TP2), `apresentacao.tex` (slides técnicos) e
`apresentacao_prefeitura.tex` (slides para a Prefeitura). Os três usam `figs/` e, os slides,
também `resultados/`. O enunciado e os requisitos do relatório estão em `docs/`.

`apresentacao.tex` compila com pdfLaTeX. O caminho recomendado é o Overleaf: envie `overleaf.zip`,
que traz `apresentacao.tex`, `figs/`, `resultados/`, `sql/`, `etl/`, `viz/` e `executar.sh`.
Para compilar localmente, é preciso uma instalação TeX Live completa, com `beamer`, `listings`,
`tikz`, `booktabs` e `babel-portuges`:

```bash
pdflatex apresentacao.tex && pdflatex apresentacao.tex
```

Se mudar consultas ou gráficos, rode `viz/graficos.py` de novo e atualize o `overleaf.zip`.

---

## 5. Parar, reiniciar e limpar

```bash
# parar / iniciar o banco
pg_ctl -D "$PWD/pgdata" stop
pg_ctl -D "$PWD/pgdata" -o "-p 5433 -k $PWD/pgdata -c listen_addresses=localhost" \
       -l "$PWD/pgdata/log.txt" -w start

# parar o Grafana: Ctrl+C no terminal do iniciar.sh
```

Para recomeçar do zero, apague os dados gerados. Os comandos são **irreversíveis**, mas os
arquivos podem ser recriados com `./executar.sh` e com o passo 2:

```bash
pg_ctl -D "$PWD/pgdata" stop
rm -rf pgdata grafana/data .venv
```

---

## 6. Problemas comuns

| Sintoma | Causa provável e solução |
|---|---|
| `initdb: command not found` (Debian/Ubuntu) | Os binários estão em `/usr/lib/postgresql/<versão>/bin`; adicione ao `PATH` (seção 1). |
| `connection refused` na porta 5433 | O banco não está no ar. Inicie com `pg_ctl ... start` (seção 5). |
| `pg_ctl: another server might be running` | Sobrou um `postmaster.pid` de uma execução interrompida. Se nenhum `postgres` estiver rodando (`pgrep postgres`), o `pg_ctl start` segue normalmente. |
| `extension "tablefunc" is not available` | Falta o pacote contrib do PostgreSQL (`postgresql-contrib` no Debian/Ubuntu). |
| Painéis do Grafana com `permission denied` ou mapa vazio | O passo 2 não foi refeito depois do `executar.sh`. Rode `sql/05_grafana.sql` e `etl/centroides.py`. |
| Grafana sem fonte de dados PostgreSQL | O plugin não foi instalado (sem internet na primeira execução). Rode `grafana/iniciar.sh` com conexão. |
| `Address already in use` na porta 3000 | Já existe um Grafana rodando (por exemplo, o serviço do sistema). Pare-o ou mude `http_port` em `grafana/grafana.ini`. |
