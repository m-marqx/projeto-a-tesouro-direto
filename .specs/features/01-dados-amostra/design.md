# 01 — Dados e amostra — Design

**Spec**: `.specs/features/01-dados-amostra/spec.md`
**Status**: Implemented (2026-12-22)

---

## Architecture Overview

Lote linear em dois comandos. `baixar` só fala com o portal e o disco. `carregar` só fala com o disco e o PostgreSQL. O trabalho de tipagem, amostra, limpeza e checagem fica em SQL versionado.

```mermaid
graph TD
    A[API CKAN package_show] -->|lista de recursos ZIP| B[download.py]
    B --> C[data/raw/*.zip + manifest.json]
    C -->|zipfile, sem extrair| D[db.copiar_zip: COPY FROM STDIN]
    D --> E[stg_operacoes / stg_investidores<br/>UNLOGGED, só texto]
    E -->|QUA-04 antes de inserir, SQL 010/011| F[operacoes / investidores_bruto]
    F --> R[Reconciliar origens com o manifesto de cada base]
    R -->|sql/020: duplicatas + classe| G[investidores / entidades]
    R -->|sql/03x: checagens| H[qualidade.py]
    G --> H
    H --> I[reports/qualidade_carga.csv]
    H -->|premissa violada| X[para com código ≠ 0]
```

---

## Code Reuse Analysis

### Existing Components to Leverage

O repositório está vazio. O reaproveitamento é de desenho, não de código.

| Component | Location | How to Use |
| --------- | -------- | ---------- |
| Convenção uv + CLI + pytest `integration` + CI | projeto-b, AD-006 (`D:\repositorios\projeto-b\.specs\STATE.md`) | Mesmo layout e mesmos comandos (AD-001) |
| Download em `.part` + renomear; leitura de ZIP sem extrair; carga idempotente por `arquivo_origem`; `get_database_url()` | Design do projeto-a-reclamacoes (branch `docs/specs-projeto-a`, `.specs/features/projeto-a/design.md`) | Mesmas interfaces, adaptadas aos ZIPs do Tesouro |
| `projeto_a_reclamacoes.py` | **Não existe** (AD-009) | — |

### Integration Points

| System | Integration Method |
| ------ | ------------------ |
| Tesouro Transparente (CKAN) | `GET https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=<dataset>`; download pela `url` de cada recurso; `urllib.request` da biblioteca padrão |
| PostgreSQL ≥ 16 | SQLAlchemy `create_engine(DATABASE_URL)` com driver psycopg 3; `COPY` pela conexão bruta (`engine.raw_connection()`) |

---

## Components

### config

- **Purpose**: Constantes e caminhos do projeto num lugar só.
- **Location**: `src/projeto_a/config.py`
- **Interfaces**:
  - `DATASET_CADASTRO`, `DATASET_OPERACOES`, `ANOS_OPERACOES = (2023, 2024, 2025, 2026)`, `SEED = 42`, `SAL_AMOSTRA = "projeto-a"`, `PCT_PADRAO = 10`, `CODIGO_COMPRA = "C"`
  - `RAW_DIR`, `REPORTS_DIR` e `MODELS_DIR` (`data/raw`, `reports` e `models` por padrão, sobrescritos por `PROJETO_A_RAW_DIR`, `PROJETO_A_REPORTS_DIR` e `PROJETO_A_MODELS_DIR`)
  - `get_database_url() -> str`: lê `DATABASE_URL` (também de `.env`); se ausente, levanta `ConfigError` com a instrução de copiar `.env.example`
- **Dependencies**: biblioteca padrão
- **Reuses**: `get_database_url` do design do projeto-a-reclamacoes

### amostra

- **Purpose**: Bucket estável por código (AMO-01).
- **Location**: `src/projeto_a/amostra.py`
- **Interfaces**:
  - `bucket(codigo: str) -> int`: `int(md5(f"{SAL_AMOSTRA}:{codigo}".encode()).hexdigest()[:8], 16) % 10000`
  - `na_amostra(codigo: str, pct: int) -> bool`
  - `validar_pct(pct: int) -> int`: levanta `ValueError` fora de 1 a 100
- **Dependencies**: `hashlib`
- **Reuses**: —

### download

- **Purpose**: Listar recursos no CKAN, baixar ZIPs com checagem de tamanho e escrever o manifest.
- **Location**: `src/projeto_a/download.py`
- **Interfaces**:
  - `listar_recursos(dataset_id: str) -> list[Recurso]`: `Recurso(id, nome, formato, url, size, last_modified)`; levanta `PortalError(url, status)`
  - `selecionar(recursos: list[Recurso], base: Literal["cadastro", "operacoes"]) -> list[Recurso]`: só formato ZIP; para operações, só nomes que terminam num ano de `ANOS_OPERACOES`
  - `baixar(recurso: Recurso, destino: Path, anterior: ItemManifest | None = None, tentativas: int = 3) -> Path`: reutiliza só se id, URL, tamanho e `last_modified` preenchido coincidirem com a entrada anterior e tamanho/sha256 locais forem os registrados. Caso contrário grava em `<nome>.part`, retoma cortes com `Range` e `If-Range` (ETag), confere tamanho e CRC e substitui o destino somente após sucesso; falha preserva o arquivo anterior. `tentativas` limita as seguidas sem avanço e, em separado, os recomeços do zero no total, com pausa de 5 s entre elas. Um `.part` de execução anterior é descartado
  - `gravar_manifest(itens: list[ItemManifest], caminho: Path) -> None`: JSON ordenado por nome, com sha256, substituído atomicamente após verificar todos os recursos; sem mudança de conteúdo ou versão, o manifest é idêntico
  - `baixar_bases(raw_dir: Path = RAW_DIR) -> Path`: lista as duas bases antes de baixar qualquer arquivo, chama `baixar` para cada recurso com a entrada do manifest anterior e só no fim grava o manifest. O nome do ZIP em disco é o último trecho da URL, porque no portal o ZIP e o CSV têm o mesmo nome de recurso
- **Dependencies**: `urllib.request`, `json`, `hashlib`
- **Reuses**: padrão `.part` do projeto-a-reclamacoes

### db

- **Purpose**: Conexão, execução de SQL versionado e `COPY` de ZIP.
- **Location**: `src/projeto_a/db.py`
- **Interfaces**:
  - `criar_engine(url: str | None = None) -> Engine`
  - `executar_sql(conn: Connection, arquivo: str, params: Mapping[str, object] | None = None) -> CursorResult`: lê `sql/<arquivo>`, executa com parâmetros nomeados e devolve o resultado, que as checagens leem. Com parâmetros, o arquivo só pode ter um comando (limite do protocolo do psycopg 3)
  - `copiar_zip(raw_conn, caminho_zip: Path, tabela: str, colunas_esperadas: list[str]) -> int` abre o único CSV, decodifica a primeira linha em UTF-8 estrita, retira apenas o terminador de linha e compara a lista ordenada antes de enviar os bytes. Reabre o membro ou repõe a primeira linha no fluxo para `COPY ... FROM STDIN (FORMAT csv, DELIMITER ';', HEADER true, ENCODING 'UTF8')` em blocos de 1 MiB. Usa a conexão da transação do arquivo e devolve as linhas copiadas.
- **Dependencies**: SQLAlchemy, psycopg 3, `zipfile`
- **Reuses**: —

### Cabeçalhos de origem

Primeiras linhas conferidas nos ZIPs de 2026 do Tesouro Transparente em 21/12/2026. Usar as listas resultantes de `split(";")` como constantes em `db.py`. O gerador sintético usa esses nomes e a staging mantém a mesma ordem.

[Investidores](https://www.tesourotransparente.gov.br/ckan/dataset/48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741/resource/5a3a3d17-8ecd-4d8d-9ad5-3d16be6010bd)

```csv
Codigo do Investidor;Data de Adesao;Estado Civil;Genero;Profissao;Idade;UF do Investidor;Cidade do Investidor;Pais do Investidor;Situacao da Conta;Operou 12 Meses
```

[Operações](https://www.tesourotransparente.gov.br/ckan/dataset/78739a33-4d2f-4e35-88fd-65f1ccbe81c4/resource/d19f4f5f-f3b2-4381-9571-4d2a13c0ae87)

```csv
Codigo do Investidor;Data da Operacao;Tipo Titulo;Vencimento do Titulo;Quantidade;Valor do Titulo;Valor da Operacao;Tipo da Operacao;Canal da Operacao
```

### carga

- **Purpose**: Orquestrar o comando `carregar`.
- **Location**: `src/projeto_a/carga.py`
- **Interfaces**:
  - `carregar(pct: int = PCT_PADRAO) -> Path` valida `pct`, manifesto, origens e hashes antes de escrever. Exigir um recurso por período de operações e de cadastro (até 2017 e cada ano de 2018 ao último ano do cadastro listado, que não pode ser anterior ao último de `ANOS_OPERACOES`), sem lacunas ou nomes repetidos por base. Capturar `versao_carga` e executar `001_schema.sql`. Apagar e confirmar as entradas `carga` e `base`.
  - Para cada ZIP, numa transação, limpar a staging, chamar `copiar_zip` e, para operações, `checar_familias(conn, pct)`. Só então executar `DELETE` por `arquivo_origem` e `010`/`011` com `{arquivo, pct}`. Falha faz rollback do arquivo.
  - Após todos os ZIPs, `reconciliar_origens(conn, manifesto)` exclui em cada tabela as linhas cuja origem não pertence à lista atual daquela base. Consultar as origens presentes no banco, inclusive sem metadados anteriores. Executar `020_limpar_cadastro.sql`, `ANALYZE`, checagens e relatório sobre esse resultado. Publicar os metadados somente no sucesso e devolver o caminho do relatório.
- **Dependencies**: `db`, `qualidade`, `config`
- **Reuses**: carga idempotente por `arquivo_origem` (projeto-a-reclamacoes)

### qualidade

- **Purpose**: Checagens QUA-01 a QUA-06 e o relatório da carga.
- **Location**: `src/projeto_a/qualidade.py` + `sql/031_*.sql` a `sql/036_*.sql`
- **Interfaces**:
  - `checar_codigo_compra(conn) -> LinhaRelatorio`: levanta `ChecagemFalhou` com fração e pares
  - `checar_cobertura_temporal(conn, inicio: date, fim_alvo_teste: date) -> date` confere também que nenhum mês entre os dois limites está sem operações; retorna a data máxima validada para o relatório e `fim_cobertura` ou levanta `ChecagemFalhou`
  - `cobertura_ligacao(conn, janelas: list[tuple[date, date]]) -> list[LinhaRelatorio]`
  - `checar_familias(conn, arquivo: str, pct: int) -> LinhaRelatorio`: `sql/035_familias.sql` consulta a staging com o filtro da amostra e `familia_titulo(tipo_titulo) IS NULL`, antes de qualquer escrita na tabela tipada; levanta `ChecagemFalhou` com o arquivo e os nomes
  - `fracao_selic_preco_zero(conn) -> LinhaRelatorio`
  - `conferir_carga(conn, pct: int) -> tuple[list[LinhaRelatorio], date]`: roda as checagens do fim da carga e devolve as linhas (com `pct`, sal e data máxima) e o fim da cobertura
  - `gravar_relatorio(linhas: list[LinhaRelatorio], caminho: Path) -> None` grava `checagem, chave, valor, detalhe` em ordem fixa. Aplica AD-008 às métricas por grupo de investidores. O tempo vai para o log e, na feature 04, para `tempos.csv`.
- **Dependencies**: `db`; as janelas de histórico vêm de `cortes.py` (feature 02). Até lá, a T11 usa a tabela de AD-004 como constante e a feature 02 troca pela função
- **Reuses**: —

### cli

- **Purpose**: `python -m projeto_a <comando>`.
- **Location**: `src/projeto_a/__main__.py`
- **Interfaces**: subcomandos do `argparse` de AD-003. Nesta feature, `baixar` e `carregar [--pct N]` funcionam e os outros saem com código 2 e a mensagem "ainda não implementado". Erros conhecidos (`ConfigError`, `PortalError`, `DownloadError`, `ChecagemFalhou`, `CargaError`, `VersaoError`, erros de disco e do banco) viram mensagem de uma linha e código 1. Só a primeira linha do erro é impressa: o `DETAIL` do PostgreSQL pode trazer a linha do investidor (AD-008).
- **Dependencies**: todos os anteriores
- **Reuses**: —

---

## Data Models

```sql
-- sql/001_schema.sql (idempotente)
CREATE TABLE IF NOT EXISTS metadados_pipeline (
  etapa text PRIMARY KEY CHECK (etapa IN ('carga', 'base')),
  conteudo jsonb NOT NULL);

CREATE UNLOGGED TABLE IF NOT EXISTS stg_operacoes (
  codigo_investidor text, data_operacao text, tipo_titulo text, vencimento_titulo text,
  quantidade text, valor_titulo text, valor_operacao text, tipo_operacao text, canal_operacao text);

CREATE UNLOGGED TABLE IF NOT EXISTS stg_investidores (
  codigo_investidor text, data_adesao text, estado_civil text, genero text, profissao text,
  idade text, uf text, cidade text, pais text, situacao_conta text, operou_12m text);

CREATE TABLE IF NOT EXISTS operacoes (
  codigo_investidor text NOT NULL,
  data_operacao     date NOT NULL,
  tipo_titulo       text NOT NULL,
  familia           text NOT NULL CHECK (familia IN ('selic','prefixado','ipca','ntnb1','outros')),
  vencimento        date NOT NULL,
  quantidade        numeric(18,2) NOT NULL,
  valor_titulo      numeric(18,2) NOT NULL,   -- zero no Tesouro Selic: não usar para valores
  valor_operacao    numeric(18,2) NOT NULL,
  tipo_operacao     char(1) NOT NULL CHECK (tipo_operacao IN ('C','V','R','D')),
  canal             char(1) NOT NULL CHECK (canal IN ('S','H')),
  arquivo_origem    text NOT NULL);
CREATE INDEX IF NOT EXISTS operacoes_codigo_data ON operacoes (codigo_investidor, data_operacao);

CREATE TABLE IF NOT EXISTS investidores_bruto (
  codigo_investidor text NOT NULL, data_adesao date NOT NULL, estado_civil text, genero char(1),
  profissao text, idade smallint, uf text, cidade text, pais text,
  situacao_conta char(1), operou_12m char(1),
  linha_md5 uuid NOT NULL,  -- md5 do texto de origem das 11 colunas
  arquivo_origem text NOT NULL);

-- sql/020_limpar_cadastro.sql recria as duas tabelas abaixo
-- investidores: investidores_bruto sem duplicatas exatas (sem linha_md5 e arquivo_origem); adesão em 1900 vira NULL
-- entidades(codigo_investidor text PRIMARY KEY, classe text CHECK (classe IN ('pf','pj')))

CREATE OR REPLACE FUNCTION bucket_amostra(codigo text) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$
  SELECT (('x' || substr(md5('projeto-a:' || codigo), 1, 8))::bit(32)::bigint % 10000)::int
$$;
```

**Família do título**: função SQL única `familia_titulo(nome text) RETURNS text`, `IMMUTABLE`, definida em `sql/001_schema.sql`. Por `CASE` sobre `lower(nome)`: contém `selic` → `selic`; `prefixado` → `prefixado`; `ipca` → `ipca`; `ntn-b1`, `renda` ou `educa` → `ntnb1`; `igp` → `outros`; senão `NULL`. Tanto a QUA-04 na staging quanto `010_tipar_operacoes.sql` usam essa função. A checagem acontece antes do `DELETE`/`INSERT`, mantendo a restrição `NOT NULL` da tabela final.

**Conversões e contagens** — `001_schema.sql` define `data_br` e `numero_br`, que devolvem `NULL` para valor inválido (com `pg_input_is_valid`, do PostgreSQL 16). `010_tipar_operacoes.sql` converte, insere e devolve as contagens num só comando. As contagens de linhas inválidas (ING-07) e fora do domínio (QUA-06) consideram só os códigos da amostra, como a QUA-04, e uma linha com dois campos inválidos conta nas duas colunas. A staging é esvaziada no fim da transação de cada arquivo.

**Idade no cadastro** — idade que começa com `00` ou vazia vira `NULL` e a linha fica; outra idade que não seja um número de até 3 dígitos é número inválido (ING-07) e a linha sai. As duplicatas exatas (LIM-01) são comparadas pelo texto de origem das 11 colunas, guardado como md5 da linha da staging em `investidores_bruto.linha_md5`. Assim, linhas que a tipagem iguala (idade `00*` e vazia, `45` e `045`, ou um código de uma letra com e sem espaço no fim) continuam sendo duas. `linha_md5` não vai para `investidores`.

**Proveniência** — `metadados_pipeline['carga']` guarda o manifesto efetivamente carregado, `pct`, sal, `inicio_cobertura = date(min(ANOS_OPERACOES), 1, 1)`, `fim_cobertura = max(data_operacao)` validado por QUA-02 e `versao_carga`. Não inferir o início pela primeira operação amostrada. Invalidar em transação confirmada antes das mudanças. Nenhuma tentativa parcial devolve validade à carga ou à base.

**Versões por etapa** — `src/projeto_a/versoes.py` expõe `versao_etapa(etapa: str) -> str` e `exigir_versao(etapa, registrada)` com os conjuntos de arquivos de AD-010. Capturar a versão no início e confirmar que continua igual antes de publicar. Versão ausente ou divergente levanta `VersaoError` com o comando a repetir. Os conjuntos das três etapas já estão no módulo: como `versoes.py` entra em todos os hashes, mudá-lo na feature 02 invalidaria a carga.

**Grupos pequenos** — `src/projeto_a/privacidade.py` centraliza `MIN_GRUPO = 100` e `suprimir_grupo(n_investidores: int) -> bool`. Calcular primeiro, suprimir na saída. Na cobertura de ligação usar o número de investidores distintos no denominador. Para grupos pequenos, manter a identificação e marcar o valor como suprimido. Checagens técnicas por arquivo, título e par de preços continuam disponíveis. `LinhaRelatorio.n_investidores` marca as métricas de grupo; o valor bruto fica no objeto e só `gravar_relatorio` decide publicar, então essas linhas não vão para log nem exceção. As contagens de códigos por base (AMO-04) e por classe (LIM-03) são previstas na spec, não dependem do alvo e saem sem supressão.

**Relationships**: `operacoes.codigo_investidor` liga com `investidores.codigo_investidor` (1 para N: uma linha por instituição) e com `entidades` (1 para 1). Não há chave estrangeira: códigos sem cadastro existem e são medidos (QUA-03).

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `DATABASE_URL` ausente | `ConfigError` antes de qualquer trabalho | Mensagem de uma linha com a instrução do `.env.example`; código 1 |
| API do CKAN fora do ar ou `success = false` | `PortalError(url, status)`; arquivos existentes intactos | Código 1 com URL e status |
| Download cortado | Continua do último byte se a versão for a mesma; senão recomeça | Depois de 3 tentativas seguidas sem avançar, ou 3 recomeços, código 1 com o nome do recurso |
| Tamanho baixado ≠ `size` ou CRC errado | Recomeça do zero; conta como tentativa sem progresso | O mesmo |
| Manifest anterior ilegível | `baixar` avisa e baixa tudo de novo; `carregar` para | `carregar` sai com código 1 e a instrução de rodar `baixar` |
| Arquivo de operações sem nenhuma linha válida na amostra | `CargaError`, sem metadados de carga válida | Código 1 com o arquivo |
| Cabeçalho inesperado ou fora de ordem, ZIP corrompido ou sem exatamente um CSV, UTF-8 inválido | `CargaError` antes ou durante o `COPY` e rollback do arquivo | Código 1 com o arquivo e o detalhe, inclusive a primeira posição divergente no cabeçalho |
| Data ou número inválido numa linha | Linha fica fora; contagem por arquivo e coluna no relatório | Nenhum; o número aparece no relatório |
| Título desconhecido (QUA-04) | `ChecagemFalhou` na staging, antes do `DELETE`/`INSERT`; rollback do arquivo | Código 1 com arquivo e nomes; versão anterior daquele arquivo preservada |
| Premissa violada ao fim (QUA-01, QUA-02) | `ChecagemFalhou`; dados ficam para diagnóstico, sem metadados de carga válida | Código 1 com a fração ou a data; etapas seguintes exigem refazer a carga |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| O portal corta transferências depois de cerca de 2 minutos e, em `Range`, só respeita o início | Portal (conferido em 2026-12-22) | Arquivos grandes não chegam num pedido só | Retomada com `If-Range`, checagem de tamanho e CRC; reutilização condicionada à versão e ao sha256 local |
| O texto dos metadados contradiz os dados sobre o código de compra | Metadados das operações, seção "Operações no Tesouro Direto" | Alvo e variáveis invertidos | AD-005 + QUA-01 a cada carga |
| Nomes de título mudam entre anos ("NTN-B1" em 2023) | Arquivos de operações | Família errada ou nula | Função SQL única + QUA-04 na staging antes de inserir |
| O cadastro de 2021 e o GZ completo têm `last_modified` 2026-05-03; os demais, 2026-12-05 | API do CKAN | Campos de situação diferentes entre anos | Esses campos não entram no modelo (AD-006); o manifest registra as datas |
| Volume: cerca de 1 GB de CSV por ano de operações | `carga.py` | Carga lenta | Staging `UNLOGGED`, `TRUNCATE` por arquivo, filtro da amostra no `INSERT ... SELECT`, `ANALYZE` ao fim |
| Testes de integração precisam de um PostgreSQL | CI e máquina local | Testes não rodam sem banco | Serviço `postgres:17` no CI; localmente o contêiner `postgres:17` de AD-012, com schema temporário por sessão |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Como enviar o CSV ao banco | `cursor.copy(...)` do psycopg 3 com `copy.write(bytes)` em blocos, lendo o membro do ZIP | Sem extrair ~1 GB para o disco; API conferida no Context7 (`/psycopg/psycopg`, "Copy block-by-block with Copy.write()") |
| Hash da amostra | `md5` com sal, primeiros 8 dígitos hex | Estável entre versões; o `hashtext` do PostgreSQL não garante isso |
| Cliente HTTP | `urllib.request` | Um GET de JSON e downloads em blocos não justificam dependência nova |
| Família do título | `familia_titulo` em SQL, usada pela validação e pela tipagem | Uma única implementação, testada na integração |
| Código do investidor | `text` | Metadados: "campo de texto, 10 posições" |
