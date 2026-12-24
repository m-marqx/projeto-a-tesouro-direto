# 05 — Opcionais — Design

**Spec**: `.specs/features/05-opcionais/spec.md`
**Status**: T1 a T12 implementadas em 2026-12-24. Em 2026-12-24 o usuário decidiu a favor da API (T13 e T14) (escrito em 2026-12-23; datas refeitas no mesmo dia para o corte de teste em 2025-12-31, AD-004)

As três histórias são independentes. A sensibilidade e a carga mensal dependem só de `congelado.py`. A API depende só da tabela `risco_atual`; o usuário decidiu fazê-la em 2026-12-24.

**Regra que vale para tudo aqui:** nenhum arquivo da tabela de AD-010 é alterado, nem `versoes.py`, `privacidade.py`, `uv.lock` ou `.python-version`. Qualquer mudança neles invalida a carga, a base ou os modelos e obriga a registrar outra avaliação do teste. O código novo importa o existente como está.

---

## Architecture Overview

```mermaid
graph TD
    M[models/ + teste_registro.json] --> CG[congelado.carregar_avaliado<br/>confere versões, impressão e registro concluído]

    subgraph S1[Sensibilidade]
      B[(base_modelo<br/>treino + validação)] --> SE[sensibilidade.py]
      PX[sql/200 proxima_compra] --> SE
      SE -->|seis linhas de 6 meses<br/>iguais a validacao.csv| CSV[reports/sensibilidade_janela.csv]
    end
    CG --> SE

    subgraph S2[Carga mensal, schema mensal]
      P[Portal] --> D["data/mensal/ + manifest.json"]
      D --> ID{lote já aplicado<br/>e saída íntegra?}
      ID -->|sim| FIM[código 0, sem escrita]
      ID -->|não| L[carga.py: operacoes, investidores, entidades]
      L --> CO[conferir_cobertura]
      CO --> PR[recalcular_variaveis<br/>sql/300 + sql/120 a 130]
      PR --> PT[pontuar]
      PT -->|uma transação| R[(risco_atual<br/>ultimo_lote_aplicado)]
      CR[pg_cron: sql/900] -.->|só recalcula| PR
    end
    CG --> ID
    CG --> PT

    subgraph S3["API, projeto uv em api/"]
      R --> API["GET /risco/{codigo}"]
    end
```

---

## Verificado antes de escrever (2026-12-23)

Um protótipo descartável rodou com dados sintéticos em schemas temporários, já apagados. Foi repetido com o corte de teste em 2025-12-31.

| Afirmação | Resultado |
| --------- | --------- |
| O schema próprio reaproveita o SQL sem cópia | No corte de teste, as 21 variáveis do cálculo mensal saíram iguais às de `base_modelo` nas 692 linhas. O schema `public` não ganhou tabelas |
| O procedimento montado com os arquivos SQL pode ser repetido | Três `CALL` na mesma sessão, e um de fora com o nome qualificado, funcionaram |
| A trava é reentrante para o dono e recusa os outros | A conexão que tem a trava chamou o procedimento; a outra recebeu o erro |
| `validar_lote` aceita 2027 só com a troca temporária de `carga.ANOS_OPERACOES` | Sem a troca: "inesperados: de 2027". Com ela: lote aceito |
| Uma consulta basta para os três alvos | O alvo de 6 meses saiu igual ao de `base_modelo` em todas as linhas, e as seis linhas de 6 meses reproduziram a validação |
| Um projeto `uv` dentro de `api/` tem `uv.lock` próprio | O `uv.lock` da raiz manteve o hash |

Os dados reais mostraram três fatos que mudam o design:

1. **Não há operação em fim de semana nem em feriado bancário.** Em 16 dos 46 meses com dados, a última operação é anterior ao último dia do mês, em até 3 dias. Exigir `max(data_operacao) ≥ corte` recusaria esses meses, inclusive o corte de 2027-01-31 da spec, que cai num domingo.
2. **Julho de 2026 não existe na fonte.** O CSV de operações de 2026 passa de junho para agosto na base inteira, e não só na amostra. Os cortes do experimento já terminam antes dele (AD-004), então a sensibilidade não é afetada. O histórico da carga mensal é.
3. **O `projeto-a-db` não tem o pg_cron.** A imagem `postgres:17` é Linux, mas não traz a extensão.

---

## Approaches Considered

### Isolamento da carga mensal

| Abordagem | A favor | Contra |
| --------- | ------- | ------ |
| **A. Schema `mensal` pelo `search_path` (escolhida)** | Os arquivos SQL e `carga.py` funcionam sem mudança; os testes já usam esse mecanismo | Ocupa mais cerca de 5 GB no mesmo banco |
| B. Tabelas com sufixo `_mensal` | Um só schema | Copia cerca de dez arquivos SQL, que passam a divergir |
| C. Outro banco | Isolamento total | Duas URLs para configurar; o modelo e a base histórica ficam em bancos diferentes |

### Dependência do FastAPI

| Abordagem | A favor | Contra |
| --------- | ------- | ------ |
| **A. Projeto `uv` próprio em `api/` (escolhida)** | O `uv.lock` da raiz não muda; a API não instala o scikit-learn | Um passo a mais no CI |
| B. Dependência ou grupo opcional na raiz | Um só projeto | Muda `uv.lock` e as três versões de AD-010: refazer tudo e registrar outra avaliação |
| C. `http.server` da biblioteca padrão | Nenhuma dependência | A spec pede FastAPI e `TestClient`; a validação e a documentação seriam escritas à mão |

### Alvos de 3, 6 e 12 meses

| Abordagem | A favor | Contra |
| --------- | ------- | ------ |
| **A. Uma consulta com a próxima compra (escolhida)** | Sem tabela temporária; a ordem 3m ≥ 6m ≥ 12m vale por construção | Os rótulos saem em Python |
| B. Rodar `sql/110` três vezes | Usa o SQL da feature 02 | Três populações iguais e uma tabela `cortes` temporária por janela |

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --------- | -------- | ---------- |
| `carregar_modelos`, `ler_registro`, `ler_referencia`, `conferir_reproducao`, `COLUNAS_VALIDACAO` | `src/projeto_a/avaliacao_teste.py` | Importar. `carregar_modelos` já confere as três versões e a impressão |
| `_entrada_concluida` | `src/projeto_a/publicacao.py:50` | Tornar pública (`entrada_concluida`). O arquivo está fora de AD-010 |
| `ajustar`, `entradas`, `_descrever`, `_medir`, `gravar_tabela` | `src/projeto_a/treino.py` | Importar, inclusive as duas privadas. Torná-las públicas mudaria `versao_modelagem` |
| `CANDIDATOS`, `ranking` | `src/projeto_a/modelos.py` | Mesmos candidatos, sementes e pré-processamento |
| `montar_cortes`, `fim_do_mes`, `Corte` | `src/projeto_a/cortes.py` | Calendário das janelas e corte mensal |
| `ler_base`, `checar_colunas`, `exigir_base_atual`, `TABELAS`, `FEATURES` | `src/projeto_a/variaveis.py` | Leitura, proteção contra vazamento e lista de arquivos SQL |
| `carregar_operacoes`, `carregar_investidores`, `reconciliar_origens`, `limpar_cadastro`, `validar_lote` | `src/projeto_a/carga.py` | Recebem o engine ou a conexão, então servem ao schema mensal |
| `checar_codigo_compra` | `src/projeto_a/qualidade.py` | AD-005 manda conferir o código de compra a cada carga |
| `baixar_bases`, `selecionar` | `src/projeto_a/download.py` | Ganham o parâmetro `anos`. O arquivo está fora de AD-010 |
| `ordenar`, `bucket` | `avaliacao.py`, `amostra.py` | Ordem do decil com o mesmo desempate da captura |
| `versao_etapa` | `src/projeto_a/versoes.py` | Versão do código mensal, com a etapa registrada em tempo de execução por `mensal.py` |

### Integration Points

| System | Integration Method |
| ------ | ------------------ |
| PostgreSQL | Mesma `DATABASE_URL`. O schema `mensal` entra por `options=-csearch_path=mensal`, como no conftest |
| Portal CKAN | `baixar_bases`, com cache em `data/mensal/`, ao lado de `RAW_DIR` |
| pg_cron | `cron.schedule(nome, horário, comando)`. Com o mesmo nome, atualiza o agendamento existente (Context7, `/citusdata/pg_cron`) |
| FastAPI | `Path(pattern=...)` para o 422 e `TestClient`, que exige `httpx` (Context7, `/websites/fastapi_tiangolo`) |
| `uv` | `uv run --project api` e `--env-file .env` (conferidos no `uv` 0.8.22) |

---

## Components

### congelado

- **Purpose**: Entregar os modelos congelados só se a avaliação deles foi concluída.
- **Location**: `src/projeto_a/congelado.py`
- **Interfaces**:
  - `Avaliado`: `NamedTuple` com `metadados`, `contexto`, `impressao`, `modelos` e `calibrado`
  - `carregar_avaliado(conn: Connection, models_dir: Path, reports_dir: Path) -> Avaliado` chama `exigir_base_atual` e `carregar_modelos` e exige que a última entrada do registro tenha a mesma impressão e esteja concluída. Caso contrário, levanta `VersaoError` pedindo `avaliar-teste`. Nunca grava no registro
- **Dependencies**: `variaveis`, `avaliacao_teste`, `publicacao`
- **Reuses**: `entrada_concluida`

### sensibilidade

- **Purpose**: Comando `sensibilidade` (OPC-01 a OPC-04).
- **Location**: `src/projeto_a/sensibilidade.py`, `sql/200_proxima_compra.sql`
- **Interfaces**:
  - `JANELAS = (3, 6, 12)`
  - `Janela`: `meses`, `validacao`, `treinos` (só os elegíveis) e `sobrepoe_teste`. O `fim_alvo` está em cada `Corte`
  - `montar_janelas(corte_teste: date, inicio_cobertura: date) -> tuple[Janela, ...]` usa `montar_cortes(..., meses_alvo=k)`. Um treino é elegível quando o fim do seu alvo é ≤ corte de validação. `sobrepoe_teste` é verdadeiro quando o fim do alvo da validação é posterior ao corte de teste. As duas janelas têm início exclusivo, então terminar exatamente no corte de teste não sobrepõe
  - `sql/200_proxima_compra.sql` recebe `:cortes`, `:limites` e `:compra` e devolve, por corte e código de `populacao`, a primeira compra em `(corte, limite]`. O limite de cada corte é o maior fim de alvo entre as janelas em que ele é usado. No padrão, 2024-12-31 vai só até 2025-06-30, porque não serve à janela de 12 meses. O corte de teste nunca entra na lista
  - `rotular(base, proximas, janela) -> pd.DataFrame`: linhas dos treinos elegíveis e da validação com `alvo = 1` quando não há compra até o fim do alvo. As 21 variáveis vêm de `base` sem recálculo
  - `comparar_janelas(base, proximas, janelas, seed=SEED) -> pd.DataFrame`: 18 linhas. Para cada janela, ajusta os seis candidatos e mede a validação, sem calibrador e sem escolha. Nenhum modelo sai da função
  - `rodar_sensibilidade(conn, models_dir, reports_dir) -> list[Path]`, nesta ordem: `carregar_avaliado`; `ler_base(["treino", "validacao"])`; a consulta 200; `comparar_janelas`; conferência das seis linhas de 6 meses contra `validacao.csv`; nova chamada a `exigir_base_atual`, que precisa devolver os mesmos metadados; `gravar_tabela`, que troca o arquivo inteiro ou nada
- **Dependencies**: `congelado`, `treino`, `cortes`, `variaveis`
- **Reuses**: a consulta 200 é o único SQL novo

A cobertura da janela de 12 meses (OPC-04) não ganha checagem nova. O fim do alvo de 12 meses na validação é sempre o fim do alvo de 6 meses no teste, porque os cortes estão a 6 meses um do outro. `exigir_base_atual` já recusa uma carga que não chega a essa data, com código 1 e as datas na mensagem. Um teste unitário fixa a igualdade nos dois calendários de AD-004: o atual e o da primeira avaliação, com teste em 2026-05-31. No atual, a data é 2026-06-30.

`conferir_reproducao` traz uma mensagem que sugere `--nova-avaliacao`, conselho errado aqui. `rodar_sensibilidade` captura `DivergenciaReproducao` e levanta outra, dizendo que as linhas de 6 meses não reproduzem `validacao.csv` e que nada foi publicado.

### mensal

- **Purpose**: Comando `atualizar` (OPC-05 a OPC-07).
- **Location**: `src/projeto_a/mensal.py`, `sql/300_populacao_mensal.sql`, `sql/310_risco_atual.sql`
- **Interfaces**:
  - `SCHEMA = "mensal"`, lido a cada chamada para os testes poderem trocá-lo. `criar_engine_mensal() -> Engine` acrescenta o `search_path` à `DATABASE_URL`
  - `corte_mensal(hoje: date, m: int) -> Corte`: último dia do mês anterior, com as janelas de AD-004 e o `m` do contexto dos modelos. O papel gravado é `teste`, porque o `CHECK` de `sql/100_cortes.sql` não tem um papel mensal. Ele não significa avaliação
  - `validar_lote_mensal(raw_dir: Path, anos: tuple[int, ...]) -> list[ItemManifest]` troca `carga.ANOS_OPERACOES` durante a chamada a `validar_lote` e o restaura em `finally`. É o mesmo recurso que `rodar_etapa` usa com `config.REPORTS_DIR` (`src/projeto_a/__main__.py:104`)
  - `carregar_lote(engine, raw_dir, manifesto, pct) -> None`: `sql/001`, um arquivo por transação, reconciliação, cadastro e `ANALYZE`. Um ano sem nenhuma operação válida é erro, como em `carregar`
  - `conferir_cobertura(conn, corte: Corte) -> None`: ver "Regra de cobertura"
  - `criar_procedimento(conn) -> None` monta `recalcular_variaveis()` com `sql/300` no lugar de `sql/110`, mais os arquivos `120` a `130` de `variaveis.TABELAS`. Troca `:compra` pelo literal e fixa `SET search_path`. `sql/140` fica fora: a auditoria não é usada aqui
  - `pontuar(base, avaliado: Avaliado) -> pd.DataFrame`, função pura. Seleciona `FEATURES` direto e nunca lê `alvo`, que é todo nulo: `treino.entradas` falharia ao convertê-lo. Chama `checar_colunas`, usa o calibrador na probabilidade quando existe e ordena pelo `ranking` do modelo sem calibrador, com o bucket como desempate. O decil 10 é o de maior risco, como o `bin` de `calibracao.csv`
  - `identidade(manifesto, corte, avaliado) -> dict`: ver Data Models
  - `lote_vigente(conn, identidade) -> bool`: as tabelas existem, a identidade é igual e a contagem e o md5 de `risco_atual` conferem com os gravados
  - `publicar_lote(conn, risco, identidade) -> None`: apaga e insere em `risco_atual` e em `ultimo_lote_aplicado` numa só transação. Usa `DELETE`, porque `TRUNCATE` bloquearia a leitura da API
  - `atualizar(hoje: date) -> None`
- **Dependencies**: `congelado`, `download`, `carga`, `qualidade`, `variaveis`, `avaliacao`
- **Reuses**: só a população é SQL novo entre as variáveis. `sql/300` repete a regra de `sql/110` com `NULL` no alvo, porque o 110 leria operações depois do corte

Ordem de `atualizar`:

1. `carregar_avaliado` na base histórica, só leitura. Um modelo incompatível para tudo antes de qualquer escrita ou download.
2. Criar o schema se faltar e pegar a trava `pg_try_advisory_lock(hashtext(current_schema()))`. Sem a trava, código 1. Ela vem antes do download porque o cache também é compartilhado.
3. Baixar para `data/mensal/` com os anos de 2023 até o ano do corte e validar o lote.
4. Calcular a identidade. Se `lote_vigente`, registrar no log e terminar com código 0.
5. `carregar_lote`, `checar_codigo_compra` e `conferir_cobertura`.
6. Gravar a linha de `cortes`, criar o procedimento e chamá-lo na conexão que tem a trava.
7. `ler_base(["teste"])`, `pontuar`, conferir que a versão do código mensal não mudou e `publicar_lote`.
8. `engine.dispose()` em `finally`. A trava é da sessão do banco e sobreviveria num pool aberto.

Uma falha em qualquer ponto antes do passo 7 deixa `risco_atual` e `ultimo_lote_aplicado` como estavam. A repetição refaz a carga inteira, que substitui cada arquivo pela origem, e não precisa saber onde parou.

#### Regra de cobertura

`conferir_cobertura` reaproveita `sql/032_cobertura_temporal.sql`, da QUA-02, com o primeiro dia do histórico e o corte. Ele devolve a última data das operações e os meses sem nenhuma. Na base real, com o corte de 2026-11-30, devolveu só julho de 2026. A função `checar_cobertura_temporal` não serve aqui: ela exige operação na data exata do fim e não aceita lacuna conhecida.

- **Fim**: a última operação não pode ser anterior ao corte em mais de 4 dias. O maior intervalo observado é de 3 dias. O pior caso previsto é um mês que termina na terça de Carnaval, como fevereiro de 2028: 4 dias.
- **Histórico**: todo mês da janela precisa ter operações. Um mês vazio fora de `LACUNAS_CONHECIDAS` para com `CoberturaInsuficiente`, que cita o mês.
- **Lacuna conhecida**: julho de 2026 está em `LACUNAS_CONHECIDAS` e gera um aviso no log. Sem essa exceção, `atualizar` só voltaria a funcionar no corte de 2027-07-31, quando julho sai do histórico de 12 meses.

### agenda

- **Purpose**: Agendar no banco só o recálculo auxiliar (OPC-07).
- **Location**: `sql/900_agenda.sql`
- **Interfaces**: um comando, `SELECT cron.schedule('projeto-a-recalculo-mensal', '0 9 10 * *', 'CALL mensal.recalcular_variaveis()')`. O procedimento pega a mesma trava com `pg_try_advisory_xact_lock` e falha se `atualizar` estiver em curso. Ele não toca em `risco_atual` nem em `ultimo_lote_aplicado`
- **Dependencies**: PostgreSQL em Linux com `shared_preload_libraries = 'pg_cron'`, `cron.database_name` igual ao banco do projeto e `CREATE EXTENSION pg_cron`
- **Reuses**: o mesmo procedimento que `atualizar` chama, então não há uma segunda versão do cálculo

O arquivo é aplicado à mão, uma vez, depois do primeiro `atualizar`. O README descreve a coordenação: `atualizar` no agendador do sistema, todo dia 10, e o pg_cron algumas horas depois. O portal atualizou os arquivos no dia 5 de dezembro de 2026.

### risco_api

- **Purpose**: `GET /risco/{codigo}` (OPC-08 a OPC-11).
- **Location**: `api/pyproject.toml`, `api/uv.lock`, `api/risco_api.py`, `api/test_risco_api.py`
- **Interfaces**:
  - `Risco` (Pydantic): `codigo`, `corte`, `probabilidade`, `decil`, `versao_modelo`
  - `criar_app(engine: Engine | None = None) -> FastAPI`. Sem argumento, lê `DATABASE_URL` do ambiente e usa o schema `mensal`, `pool_pre_ping=True` e `connect_timeout` de 3 segundos
  - Execução: `uv run --project api --env-file .env uvicorn --app-dir api --factory risco_api:criar_app --no-access-log`, que por padrão atende só em `127.0.0.1`. Sem o `--no-access-log`, o log do uvicorn guardaria os códigos consultados (AD-008)
- **Dependencies**: `fastapi`, `uvicorn`, `sqlalchemy`, `psycopg[binary]`; no desenvolvimento, `pytest` e `httpx`
- **Reuses**: `sql/310_risco_atual.sql` nos testes, para a tabela sintética ter o DDL real. A API não importa `projeto_a`

O código aceita `^[0-9]{1,12}$`. `\d` aceitaria algarismos de outros alfabetos. O 404 tem sempre a mesma mensagem, qualquer que seja o motivo. Qualquer `SQLAlchemyError` vira 503 com texto fixo, inclusive quando `risco_atual` ainda não existe.

### CLI

- `sensibilidade` e `atualizar` entram em `COMANDOS` e no `Makefile`. Ficam fora de `ETAPAS`: `all` não muda. Os erros já estão em `ERROS_CONHECIDOS`, então saem com código 1 e uma linha.

---

## Data Models

### `reports/sensibilidade_janela.csv`

`janela_meses, modelo, cortes_de_treino, n, taxa_base, pr_auc, roc_auc, brier, captura_10, fim_alvo, sobrepoe_teste`. São 18 linhas, por janela crescente e na ordem de `CANDIDATOS`, com seis casas decimais. `fim_alvo` é o da validação.

### Schema `mensal`

As tabelas de `sql/001`, `sql/020` e das variáveis têm os mesmos nomes e colunas do schema histórico. Só duas são novas:

```sql
CREATE TABLE IF NOT EXISTS risco_atual (
  codigo_investidor text PRIMARY KEY,
  corte             date NOT NULL,
  probabilidade     float8 NOT NULL CHECK (probabilidade BETWEEN 0 AND 1),
  decil             smallint NOT NULL CHECK (decil BETWEEN 1 AND 10),
  impressao         text NOT NULL
);

CREATE TABLE IF NOT EXISTS ultimo_lote_aplicado (
  unico      boolean PRIMARY KEY DEFAULT true CHECK (unico), -- no máximo uma linha
  identidade jsonb NOT NULL,
  n          integer NOT NULL,
  soma       text NOT NULL -- md5 de risco_atual em ordem de código
);
```

`identidade` contém:

- `dados`: lista ordenada de `[dataset, id, sha256]` do lote verificado
- `corte`
- `amostra`: `pct` e `sal` do contexto dos modelos
- `versao_mensal`: `versao_etapa("mensal")`, com `download.py`, `congelado.py`, `mensal.py` e `sql/3xx`
- `impressao`: a da avaliação de origem, que já inclui m, variáveis, código de compra e as três versões de AD-010

O manifesto em `data/mensal/` serve só ao download. A decisão de pular usa o banco.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| Registro ausente, incompleto ou de outro contexto | `VersaoError` antes de ajustar, baixar ou escrever | Código 1 pedindo a etapa a refazer |
| Seis linhas de 6 meses fora da tolerância | `DivergenciaReproducao` com mensagem própria | Código 1; o CSV anterior fica |
| Carga histórica não cobre o alvo de 12 meses | `CoberturaInsuficiente` de `exigir_base_atual` | Código 1 com as datas |
| Portal fora do ar | `PortalError` ou `DownloadError` | Código 1; `risco_atual` intacta |
| Portal ainda sem o mês do corte | `CoberturaInsuficiente` com a última operação e o corte | Código 1; repetir depois da publicação |
| Mês sem operações no histórico | Aviso se for lacuna conhecida; senão `CoberturaInsuficiente` | Código 1 citando o mês |
| Falha entre as duas escritas da publicação | A transação desfaz as duas | O lote anterior continua vigente |
| Outra execução em curso | `CargaError` em `atualizar`; exceção no procedimento | Código 1, ou falha registrada pelo pg_cron |
| `risco_atual` alterada à mão ou apagada | `lote_vigente` falso | `atualizar` recalcula |
| API com banco fora ou sem `risco_atual` | 503 com texto fixo | Nenhum dado de conexão na resposta |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| Alterar por engano um arquivo da identidade | `src/projeto_a/versoes.py:9` | A avaliação registrada deixa de ser reproduzível sem `--nova-avaliacao` | Toda tarefa com código roda a checagem de identidade de `tasks.md` antes do commit |
| Julho de 2026 ausente na fonte: carga mensal | `mensal.conferir_cobertura` | As variáveis contam menos compras, então o risco tende a sair maior até o corte de 2027-06-30 | Aviso no log e nota no README. Se o portal corrigir o arquivo, o sha256 muda e `atualizar` recalcula |
| Mês publicado pela metade | `mensal.conferir_cobertura` | Um arquivo extraído até 4 dias antes do fim do mês passaria | Aceito: o portal publica depois do fechamento. O maior intervalo entre execuções é de um mês |
| QUA-02 exige operação na data exata do fim do alvo ou depois | `src/projeto_a/qualidade.py:75` | O calendário atual passa. Um corte futuro com alvo terminando em fim de semana seria recusado se a base parasse naquele mês | Fora desta feature: corrigir muda `versao_carga`. A regra mensal não repete o erro |
| Importar `_medir` e `_descrever` | `src/projeto_a/treino.py:78`, `:86` | Nome privado pode mudar | As seis referências de 6 meses quebram se o cálculo mudar |
| Trocar `carga.ANOS_OPERACOES` em tempo de execução | `src/projeto_a/carga.py:158`, `:165` | Estado global durante a chamada | Troca só em volta de `validar_lote`, com `finally`; teste confere a restauração também após erro |
| Disco | `C:` (volume do Docker) e `D:` | A carga mensal pede cerca de 5 GB em `C:` e 1,7 GB em `D:`. Em 2026-12-23 havia 22 GB e 25 GB livres, com a base da primeira avaliação ainda guardada no schema `corte_2026_05` (5,2 GB) | Conferir antes da execução real. Apagar esse schema é decisão do usuário |
| pg_cron ausente no CI e no `projeto-a-db` | `sql/900_agenda.sql` | O agendamento real não tem teste automático | Lacuna declarada na matriz de testes. O procedimento é testado por `CALL`; o agendamento, à mão num contêiner descartável |
| Risco individual servido sem autenticação | `api/risco_api.py` | Exposição se sair da máquina | Fora do escopo por decisão da spec. O padrão é `127.0.0.1`, e o README avisa para não publicar |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Base histórica como pré-requisito de `atualizar` | `carregar_avaliado` exige a base atual no mesmo banco | Uma só verificação para as duas histórias, com a identidade completa. O custo: recarregar o histórico com outros dados bloqueia a rotina até uma nova avaliação |
| Versão do código mensal | `mensal.py` registra a etapa em `versoes.ETAPAS` ao ser importado | Usa o cálculo existente sem editar `versoes.py` |
| Quem monta o procedimento | Python, a partir dos arquivos SQL | Copiar o SQL para um `CREATE PROCEDURE` versionado criaria uma segunda fonte |
| Decil 10 = maior risco | Mesma direção de `calibracao.csv` | Evita duas convenções no projeto |
| `versao_modelo` na API | A impressão da avaliação de origem | Leva da resposta ao registro do teste |
| Sem `--corte` nem `--sem-download` em `atualizar` | `hoje` é parâmetro só da função | Não foram pedidos. Os testes passam a data; o portal falso cobre o download |

> A regra de não alterar os arquivos de AD-010 e a de dependências novas em projeto `uv` próprio valem para o projeto inteiro. Estão em AD-015, em `.specs/STATE.md`, ativa desde 2026-12-24.
