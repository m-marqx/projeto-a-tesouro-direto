# 02 — Variáveis e hipóteses — Design

**Spec**: `.specs/features/02-variaveis-hipoteses/spec.md`
**Status**: Implemented (2026-12-23)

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
    B --> H1[sql/150 canal_predominante] --> T[estatistica.two_proportion_test] --> CSV1[reports/hipotese_canal.csv]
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
| Janelas fixas da T11 da feature 01 | `src/projeto_a/qualidade.py` | Trocar a constante por `cortes.CORTES`, inclusive o fim do alvo de teste (T4) |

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
  - `Corte` (dataclass congelada): `data`, `papel` (`treino` \| `validacao` \| `teste`), `inicio_3m`, `inicio_6m`, `inicio_12m`, `inicio_vencimentos`, `meses_historico_vencimentos`, `fim_alvo`
  - `INICIO_OPERACOES = date(min(ANOS_OPERACOES), 1, 1)`; a carga valida os anos completos antes de registrar esse início
  - `montar_cortes(corte_teste: date, n_treino: int = 3, passo_meses: int = 6, meses_alvo: int = 6, inicio_cobertura: date = INICIO_OPERACOES) -> tuple[Corte, ...]`: escolhe o maior m em {12, …, 17} para o qual `fim_do_mes(c, -m) + 1 dia >= inicio_cobertura` em todos os cortes; usa esse m em todas as linhas. Sem m válido, levanta `CoberturaInsuficiente`
  - `CORTE_TESTE = date(2026, 5, 31)`; `CORTES = montar_cortes(CORTE_TESTE)`; m = 17 no padrão e 16 com teste em 2026-04-30
  - `gravar_cortes(conn) -> None` exige `versao_carga` válida e confere os inícios inclusivos de J_12 e J_m e `max(c.fim_alvo for c in CORTES) <= fim_cobertura`. O limite final vem da carga. A validação ocorre a cada mudança de calendário e precede a primeira escrita
- **Dependencies**: `calendar`, `dataclasses`, `db`, `config.ANOS_OPERACOES`
- **Reuses**: —

### variaveis

- **Purpose**: Construir as tabelas derivadas e expor a lista de variáveis.
- **Location**: `src/projeto_a/variaveis.py`
- **Interfaces**:
  - `FEATURES: tuple[str, ...]` (as 21 colunas da spec), `CATEGORICAS = ("uf", "profissao")`, `PROIBIDAS: frozenset[str]`
  - `checar_colunas(colunas: Iterable[str]) -> None`: levanta `LeakageError`
  - `construir(conn) -> None` valida versão e cobertura antes de escrever. Captura `versao_base`, invalida e confirma a remoção da entrada `base`, chama `gravar_cortes`, depois `110`, `120`, `121`, `122`, `123`, `130` e `140`, cada um numa transação. Ao concluir, verifica as versões e grava `metadados_pipeline['base']` com cópia da carga, datas dos cortes, m, código de compra, `FEATURES` em ordem e `versao_base`. Falha após a invalidação deixa a entrada ausente
  - `exigir_base_atual(conn)` compara a carga atual e a gravada na base, confere `versao_carga`, `versao_base`, as janelas e as colunas, nessa ordem. Falha pede `carregar` ou `variaveis` conforme a primeira divergência (AD-010). Hipóteses, treino e avaliação usam essa guarda antes de consultar linhas
  - `ler_base(conn, papeis: Sequence[str]) -> pd.DataFrame`: lê `base_modelo` ordenada por (`corte`, `codigo_investidor`), com as numéricas em `float64` (o psycopg devolve `numeric` como `Decimal`) e `uf` e `profissao` como texto; o agrupamento de categorias raras fica na feature 03
  - `gravar_populacao(conn, caminho: Path) -> None` consulta contagens dos cinco cortes. Agrega alvos somente para treino e validação, inclusive os dos sem cadastro. Colunas de controle por linha: `estado_alvo` (`pendente` no teste e `disponivel` nos demais), `suprimido_pf` e `suprimido_sem_cadastro`. Para cada grupo com menos de 100 códigos distintos, suprimir métricas e contagem de abandonos. As contagens de população e exclusões independem dos alvos
  - `completar_populacao_teste(conn, pontuacao, caminho)` recebe de AVA-01 a população de teste já lida com os alvos. Calcula separadamente o agregado dos sem cadastro com a mesma regra de compra, sem pontuar esses códigos. Substitui só a linha de teste no CSV temporário, com `estado_alvo = avaliado` e as mesmas supressões. Não expor esta operação como comando independente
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
- **Interface** — `rodar(conn, reports: Path) -> list[Path]` chama `exigir_base_atual`, calcula `corte_principal = max(c.data for c in CORTES if c.papel == 'treino')` e obtém o único corte de validação. `150` e `160` são consultas, não criam tabelas. `150` agrega `base_modelo` só nos cortes de treino e classifica o canal por `prop_homebroker_12m` (acima, abaixo ou igual a 0,5). `160` devolve a coorte, uma linha por investidor. Executa os dois passando `:inicio_cobertura`, `:fim_entrada_km` (corte principal) e `:fim_observacao_km` (validação). Considera só eventos até a censura. Nenhuma data de hipótese fica literal no SQL.
- **Saídas públicas** — Aplicar `privacidade.suprimir_grupo` por código distinto na escrita. Para canais, registrar `suprimido_homebroker` e `suprimido_site`. Havendo supressão, omitir as taxas afetadas e diferença, IC, z, p e h. Se `misto` e os canais suprimidos somam de 1 a 99 investidores no corte, suprimir os dois canais (AD-014). Na coorte, aplicar `agrupar_raros` e recontar. Só grupos finais com pelo menos 100 investidores entram em `tabela_km` e `logrank`. Representar um grupo final pequeno por uma única linha com nome, `suprimido = true` e campos numéricos vazios. Com menos de dois grupos elegíveis, omitir estatística, graus de liberdade e p. As funções estatísticas puras continuam testáveis com exemplos pequenos.
- **Dependencies**: `estatistica`, `sobrevivencia`, `db`, `cortes`
- **Reuses**: —

---

## Data Models

```sql
-- sql/100_cortes.sql
CREATE TABLE IF NOT EXISTS cortes (
  corte date PRIMARY KEY, papel text NOT NULL CHECK (papel IN ('treino','validacao','teste')),
  inicio_3m date NOT NULL, inicio_6m date NOT NULL, inicio_12m date NOT NULL,
  inicio_vencimentos date NOT NULL,
  meses_historico_vencimentos smallint NOT NULL CHECK (meses_historico_vencimentos BETWEEN 12 AND 17),
  fim_alvo date NOT NULL);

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

As variáveis usam agregação condicional numa passada só, por exemplo `count(DISTINCT o.data_operacao) FILTER (WHERE o.tipo_operacao = :compra AND o.data_operacao > c.inicio_3m)`, sobre `populacao p JOIN cortes c USING (corte) JOIN operacoes o ON o.codigo_investidor = p.codigo_investidor AND o.data_operacao > c.inicio_vencimentos AND o.data_operacao <= c.corte`. **Todo SQL de variável tem `o.data_operacao <= c.corte` no `JOIN`**; o alvo é o único lugar com `> c.corte`. As agregações de 12 meses também filtram `> c.inicio_12m`, pois m pode ser maior que 12.

Em `121_diversidade_saidas_canal.sql`, restringir a compras de J_12 e calcular `p = greatest(o.valor_operacao, 0)` por linha. Para cada família, usar `coalesce(sum(p) FILTER (WHERE familia = :familia) / nullif(sum(p), 0), 0)`. A soma positiva é exclusiva das participações. `valor_compras_12m` continua a soma líquida.

`base_modelo`: `corte date, papel text, codigo_investidor text, alvo smallint` + as 21 colunas de `FEATURES` (`integer` para contagens e dias, `numeric(18,2)` para valores, `double precision` para frações, `text` para `uf` e `profissao`), com `PRIMARY KEY (corte, codigo_investidor)`.

`auditoria_cortes`: `corte, codigo_investidor, genero, faixa_etaria, regiao`, com a mesma chave e fora da `base_modelo`. A região sai da `uf` do perfil. Gênero e idade vêm da linha de menor adesão ≤ corte (empate: valor informado primeiro); sem essa linha, `NULL`, `ignorada` e `Ignorada`.

No perfil, texto vazio vale como `NULL`: país vazio mantém a UF, e no empate de adesão os vazios ficam por último. A ordem dos textos usa `COLLATE "C"`.

`sql/111_compradores_fora.sql` é a consulta das contagens de `pj` e sem cadastro de `populacao_cortes.csv`. Recebe os papéis em que pode calcular o alvo: `variaveis` nunca passa `teste`.

Coorte do Kaplan-Meier (resultado de sql/160, sem tabela): `codigo_investidor, grupo, duracao_dias, evento`.

**Relationships**: `base_modelo` e `auditoria_cortes` ligam por (`corte`, `codigo_investidor`); só a feature 03 faz essa junção, e só para a auditoria.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `operacoes` ou `entidades` vazias (carga não rodou) | `variaveis` para antes do primeiro SQL com `CargaError("rode carregar antes")` | Código 1 com a instrução |
| Carga desatualizada ou intervalo incompleto | Antes de invalidar a base, conferir AD-010 e os dois extremos de cobertura. `CoberturaInsuficiente` identifica datas disponíveis e exigidas | Refazer a carga ou ajustar cortes. Não consumir a base anterior com outro calendário |
| Coluna proibida na lista de variáveis | `LeakageError` em `checar_colunas`, chamado sobre as colunas do X antes de treinar e de pontuar (feature 03) | O treino não começa |
| Canal com menos de 100 códigos ou poucos grupos de sobrevivência | Suprimir taxas afetadas e comparação por canal. Log-rank usa só grupos elegíveis | CSV com sinalização de supressão e valores ausentes |
| Falha num SQL | Rollback daquele arquivo; tabela anterior intacta, entrada `base` ausente | Código 1 com o nome do SQL; refazer `variaveis` antes de treinar |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| Censura à esquerda: a base começa em 2023-01-01 | `sql/122_vencimentos.sql`, `sql/123_relacionamento_perfil.sql` | Variáveis com escala diferente entre cortes | J_m comum e coberta: 17 meses no padrão, 16 no recuo; tempo de casa pela adesão; coorte do Kaplan-Meier só com adesão após o início da cobertura |
| Posições anteriores a J_m não entram no valor a vencer | `sql/122_vencimentos.sql` | Subestima vencimentos de investidores antigos | Publicar m efetivo no README; a variável é comparável entre cortes da mesma execução |
| UF e profissão são da data da extração | `sql/123_relacionamento_perfil.sql` | Mudança de UF depois do corte entra no modelo | Aceito pelo PRD como "perfil estável"; citado nas limitações |
| Janelas com aritmética de mês do SQL erram fins de mês | Todos os `sql/1xx` | Janelas um dia mais curtas | Nenhuma conta de data no SQL: as datas vêm prontas da tabela `cortes` |
| Vazamento por descuido num `JOIN` | `sql/12x` | Métrica inflada | Teste de truncamento (VAZ-01) com controle positivo (VAZ-02) |
| Desempenho do `JOIN` operações × cortes | `sql/12x` | Execução lenta | Índice (`codigo_investidor`, `data_operacao`); cada operação casa com no máximo 3 cortes em J_m, pois m ≤ 17 |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Uma tabela por grupo de variáveis | `rfv`, `diversidade_saidas_canal`, `vencimentos`, `relacionamento_perfil`, unidas em `base_modelo` | Cada SQL é pequeno, testável e depurável sozinho |
| p-valor sem SciPy | `math.erfc` | Uma linha da biblioteca padrão |
| Classe da entidade fora do truncamento | `entidades` é calculada uma vez com o cadastro inteiro (AD-006, item 4) | PF ou PJ é atributo fixo, não comportamento |
| IC do Kaplan-Meier | O padrão do lifelines (Greenwood exponencial, "log-log") | Conferido rodando o lifelines 0.30.3: o IC do exemplo da spec bate com a fórmula |
