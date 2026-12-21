# 02 — Variáveis e hipóteses — Design

**Spec**: `.specs/features/02-variaveis-hipoteses/spec.md`
**Status**: Draft

---

## Architecture Overview

O Python calcula as datas (AD-004) e grava a tabela `cortes`. Daí em diante, cada grupo de variáveis é um arquivo SQL que cria uma tabela com chave (`corte`, `codigo_investidor`) a partir de `operacoes JOIN cortes`. A `base_modelo` junta tudo. As hipóteses leem agregados do banco e calculam a estatística em Python.

```mermaid
graph TD
    K[cortes.py<br/>CORTES] -->|INSERT| C[(cortes)]
    O[(operacoes)] --> P[sql/110 populacao_alvo]
    E[(entidades)] --> P
    C --> P
    P --> R[sql/120 rfv]
    P --> D[sql/121 diversidade_saidas_canal]
    P --> V[sql/122 vencimentos]
    I[(investidores)] --> L[sql/123 relacionamento_perfil]
    P --> L
    R & D & V & L --> B[sql/130 base_modelo]
    I --> A[sql/140 auditoria_cortes]
    P --> A
    P --> H1[sql/150 canal_predominante] --> T[estatistica.two_proportion_test] --> CSV1[reports/hipotese_canal.csv]
    O --> H2[sql/160 coorte_km] --> S[sobrevivencia.py: lifelines] --> CSV2[reports/km_*.csv]
    B --> VZ[tests/integration/test_vazamento.py]
```

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --------- | -------- | ---------- |
| `db.executar_sql`, `db.criar_engine` | `src/projeto_a/db.py` (feature 01) | Executar os SQL desta feature |
| `config.CODIGO_COMPRA`, `SEED`, `REPORTS_DIR` | `src/projeto_a/config.py` | Parâmetro `:compra` dos SQL e caminhos |
| Fixtures sintéticos e conftest com schema por sessão | `tests/fixtures/sintetico.py`, `tests/integration/conftest.py` | Estender com cenários escritos à mão |
| `two_proportion_test` (interface) | Design do projeto-a-reclamacoes (AD-009) | Mesma assinatura e mesmas saídas |
| Janelas fixas da T11 da feature 01 | `src/projeto_a/qualidade.py` | Trocar a constante por `cortes.CORTES` (T2) |

### Integration Points

| System | Integration Method |
| ------ | ------------------ |
| PostgreSQL | SQL versionado em `sql/1xx_*.sql`, parâmetro `:compra` |
| lifelines | `KaplanMeierFitter` e `lifelines.statistics.multivariate_logrank_test` (conferidos no Context7, `/camdavidsonpilon/lifelines`) |

---

## Components

### cortes

- **Purpose**: Datas dos cortes e das janelas (COR-01 a COR-03).
- **Location**: `src/projeto_a/cortes.py`
- **Interfaces**:
  - `fim_do_mes(d: date, meses: int) -> date`: último dia do mês de `d` deslocado de `meses`
  - `Corte` (dataclass congelada): `data`, `papel` (`treino` \| `validacao` \| `teste`), `inicio_3m`, `inicio_6m`, `inicio_12m`, `inicio_17m`, `fim_alvo`
  - `montar_cortes(corte_teste: date, n_treino: int = 3, passo_meses: int = 6, meses_alvo: int = 6) -> tuple[Corte, ...]`
  - `CORTE_TESTE = date(2026, 5, 31)`; `CORTES = montar_cortes(CORTE_TESTE)`
  - `gravar_cortes(conn) -> None`: recria a tabela `cortes`
- **Dependencies**: `calendar`, `dataclasses`, `db`
- **Reuses**: —

### variaveis

- **Purpose**: Construir as tabelas derivadas e expor a lista de variáveis.
- **Location**: `src/projeto_a/variaveis.py`
- **Interfaces**:
  - `FEATURES: tuple[str, ...]` (as 21 colunas da spec), `CATEGORICAS = ("uf", "profissao")`, `PROIBIDAS: frozenset[str]`
  - `checar_colunas(colunas: Iterable[str]) -> None`: levanta `LeakageError`
  - `construir(conn) -> None`: `gravar_cortes`, depois `110`, `120`, `121`, `122`, `123`, `130`, `140`, nessa ordem, cada um numa transação
  - `ler_base(conn, papeis: Sequence[str]) -> pd.DataFrame`: lê `base_modelo` ordenada por (`corte`, `codigo_investidor`), com as numéricas em `float64` (o psycopg devolve `numeric` como `Decimal`) e `uf` e `profissao` como texto; o agrupamento de categorias raras fica na feature 03
  - `gravar_populacao(conn, caminho: Path) -> None`: `reports/populacao_cortes.csv`
- **Dependencies**: `db`, `cortes`, pandas
- **Reuses**: `build_X` com `LeakageError` (projeto-a-reclamacoes)

### estatistica

- **Purpose**: Teste de duas proporções (HIP-02).
- **Location**: `src/projeto_a/estatistica.py`
- **Interfaces**: `two_proportion_test(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> dict[str, float]`, com `p1, p2, diff_pp, ci_low_pp, ci_high_pp, z, p_value, cohen_h`; o p bilateral vem de `math.erfc(abs(z) / sqrt(2))`; com `n1 == 0` ou `n2 == 0` devolve `NaN`
- **Dependencies**: `math`
- **Reuses**: interface do projeto-a-reclamacoes (AD-009)

### sobrevivencia

- **Purpose**: Kaplan-Meier e log-rank (HIP-04 a HIP-06).
- **Location**: `src/projeto_a/sobrevivencia.py`
- **Interfaces**:
  - `agrupar_raros(grupos: pd.Series, min_n: int = 100) -> pd.Series`: grupos com menos de `min_n` viram `outros`
  - `tabela_km(coorte: pd.DataFrame, tempos: Sequence[int] = (30, 90, 180, 365)) -> pd.DataFrame`: por grupo, `KaplanMeierFitter().fit(duracao, evento)`, `survival_function_at_times(tempos)`, IC de `confidence_interval_survival_function_` no tempo t e número em risco em t
  - `logrank(coorte: pd.DataFrame) -> dict[str, float]`: `multivariate_logrank_test(duracao, grupo, evento)`, com `test_statistic`, `p_value` e graus de liberdade = grupos − 1
- **Dependencies**: lifelines, pandas
- **Reuses**: —

### hipoteses

- **Purpose**: Comando `hipoteses`.
- **Location**: `src/projeto_a/hipoteses.py`
- **Interfaces**: `rodar(conn, reports: Path) -> list[Path]`: executa `150` e `160`, agrega por corte e grupo, chama `two_proportion_test`, `tabela_km` e `logrank`, e grava os três CSVs
- **Dependencies**: `estatistica`, `sobrevivencia`, `db`
- **Reuses**: —

---

## Data Models

```sql
-- sql/100_cortes.sql
CREATE TABLE IF NOT EXISTS cortes (
  corte date PRIMARY KEY, papel text NOT NULL CHECK (papel IN ('treino','validacao','teste')),
  inicio_3m date NOT NULL, inicio_6m date NOT NULL, inicio_12m date NOT NULL,
  inicio_17m date NOT NULL, fim_alvo date NOT NULL);

-- sql/110_populacao_alvo.sql (forma)
CREATE TABLE populacao AS
SELECT c.corte, c.papel, o.codigo_investidor,
       CASE WHEN EXISTS (SELECT 1 FROM operacoes f
                         WHERE f.codigo_investidor = o.codigo_investidor
                           AND f.tipo_operacao = :compra
                           AND f.data_operacao > c.corte AND f.data_operacao <= c.fim_alvo)
            THEN 0 ELSE 1 END AS alvo
FROM cortes c
JOIN operacoes o ON o.tipo_operacao = :compra
                AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
JOIN entidades e ON e.codigo_investidor = o.codigo_investidor AND e.classe = 'pf'
GROUP BY c.corte, c.papel, o.codigo_investidor, c.fim_alvo;
```

As variáveis usam agregação condicional numa passada só, por exemplo `count(DISTINCT o.data_operacao) FILTER (WHERE o.tipo_operacao = :compra AND o.data_operacao > c.inicio_3m)`, sobre `populacao p JOIN cortes c USING (corte) JOIN operacoes o ON o.codigo_investidor = p.codigo_investidor AND o.data_operacao > c.inicio_17m AND o.data_operacao <= c.corte`. **Todo SQL de variável tem `o.data_operacao <= c.corte` no `JOIN`**; o alvo é o único lugar com `> c.corte`.

`base_modelo`: `corte date, papel text, codigo_investidor text, alvo smallint` + as 21 colunas de `FEATURES` (`integer` para contagens e dias, `numeric(18,2)` para valores, `double precision` para frações, `text` para `uf` e `profissao`), com `PRIMARY KEY (corte, codigo_investidor)`.

`auditoria_cortes`: `corte, codigo_investidor, genero, faixa_etaria, regiao`, com a mesma chave e fora da `base_modelo`.

`coorte_km` (sql/160): `codigo_investidor, grupo, duracao_dias, evento`.

**Relationships**: `base_modelo` e `auditoria_cortes` ligam por (`corte`, `codigo_investidor`); só a feature 03 faz essa junção, e só para a auditoria.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `operacoes` ou `entidades` vazias (carga não rodou) | `variaveis` para antes do primeiro SQL com `CargaError("rode carregar antes")` | Código 1 com a instrução |
| Coluna proibida na lista de variáveis | `LeakageError` em `checar_colunas`, chamado sobre as colunas do X antes de treinar e de pontuar (feature 03) | O treino não começa |
| Grupo do teste por canal com n = 0 | Linha gravada com estatísticas `NULL` (edge case da spec) | CSV completo; o README comenta |
| Falha num SQL | Rollback daquele arquivo; a tabela anterior fica intacta | Código 1 com o nome do SQL |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| Censura à esquerda: a base começa em 2023-01-01 | `sql/122_vencimentos.sql`, `sql/123_relacionamento_perfil.sql` | Variáveis com escala diferente entre cortes | Janela fixa de 17 meses para vencimentos; tempo de casa pela adesão; coorte do Kaplan-Meier só com quem entrou depois de 2023 |
| Posições compradas antes da janela de 17 meses não entram no valor a vencer | `sql/122_vencimentos.sql` | Subestima vencimentos de investidores antigos | Limitação documentada no README; a variável é comparável entre cortes |
| UF e profissão são da data da extração | `sql/123_relacionamento_perfil.sql` | Mudança de UF depois do corte entra no modelo | Aceito pelo PRD como "perfil estável"; citado nas limitações |
| Janelas com aritmética de mês do SQL erram fins de mês | Todos os `sql/1xx` | Janelas um dia mais curtas | Nenhuma conta de data no SQL: as datas vêm prontas da tabela `cortes` |
| Vazamento por descuido num `JOIN` | `sql/12x` | Métrica inflada | Teste de truncamento (VAZ-01) com controle positivo (VAZ-02) |
| Desempenho do `JOIN` operações × cortes | `sql/12x` | Execução lenta | Índice (`codigo_investidor`, `data_operacao`); cada operação casa com no máximo 3 cortes na janela de 17 meses |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Uma tabela por grupo de variáveis | `rfv`, `diversidade_saidas_canal`, `vencimentos`, `relacionamento_perfil`, unidas em `base_modelo` | Cada SQL é pequeno, testável e depurável sozinho |
| p-valor sem SciPy | `math.erfc` | Uma linha da biblioteca padrão |
| Classe da entidade fora do truncamento | `entidades` é calculada uma vez com o cadastro inteiro (AD-006, item 4) | PF, PJ ou caridade é atributo fixo, não comportamento |
| IC do Kaplan-Meier | O padrão do lifelines (Greenwood exponencial, "log-log") | Conferido rodando o lifelines 0.30.3: o IC do exemplo da spec bate com a fórmula |
