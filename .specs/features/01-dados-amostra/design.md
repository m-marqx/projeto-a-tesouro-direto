# 01 — Dados e amostra — Design

**Spec**: `.specs/features/01-dados-amostra/spec.md`
**Status**: Draft

---

## Architecture Overview

Lote linear em dois comandos. `baixar` só fala com o portal e o disco. `carregar` só fala com o disco e o PostgreSQL. O trabalho de tipagem, amostra, limpeza e checagem fica em SQL versionado.

```mermaid
graph TD
    A[API CKAN package_show] -->|lista de recursos ZIP| B[download.py]
    B --> C[data/raw/*.zip + manifest.json]
    C -->|zipfile, sem extrair| D[db.copiar_zip: COPY FROM STDIN]
    D --> E[stg_operacoes / stg_investidores<br/>UNLOGGED, só texto]
    E -->|sql/010, sql/011: tipar + amostra + família| F[operacoes / investidores_bruto]
    F -->|sql/020: duplicatas + classe| G[investidores / entidades]
    G -->|sql/03x: checagens| H[qualidade.py]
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
  - `RAW_DIR` e `REPORTS_DIR` (`data/raw` e `reports` por padrão; sobrescritos por `PROJETO_A_RAW_DIR` e `PROJETO_A_REPORTS_DIR`)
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
  - `baixar(recurso: Recurso, destino: Path, tentativas: int = 3) -> Path`: pula se o arquivo existe com `size` igual; grava em `<nome>.part`, confere o tamanho e renomeia
  - `gravar_manifest(itens: list[ItemManifest], caminho: Path) -> None`: JSON ordenado por nome, com sha256
- **Dependencies**: `urllib.request`, `json`, `hashlib`
- **Reuses**: padrão `.part` do projeto-a-reclamacoes

### db

- **Purpose**: Conexão, execução de SQL versionado e `COPY` de ZIP.
- **Location**: `src/projeto_a/db.py`
- **Interfaces**:
  - `criar_engine(url: str | None = None) -> Engine`
  - `executar_sql(conn: Connection, arquivo: str, params: Mapping[str, object] | None = None) -> None`: lê `sql/<arquivo>` e executa com parâmetros nomeados
  - `copiar_zip(raw_conn, caminho_zip: Path, tabela: str, colunas_esperadas: list[str]) -> int`: abre o único CSV do ZIP, confere o cabeçalho (linha 1, decodificada em UTF-8 estrita) e envia os bytes por `cursor.copy("COPY <tabela> FROM STDIN (FORMAT csv, DELIMITER ';', HEADER true, ENCODING 'UTF8')")` em blocos de 1 MiB; devolve as linhas copiadas
- **Dependencies**: SQLAlchemy, psycopg 3, `zipfile`
- **Reuses**: —

### carga

- **Purpose**: Orquestrar o comando `carregar`.
- **Location**: `src/projeto_a/carga.py`
- **Interfaces**:
  - `carregar(pct: int = PCT_PADRAO) -> Path`: executa `001_schema.sql`; para cada ZIP do manifest, numa transação: `TRUNCATE` da staging, `copiar_zip`, `DELETE` por `arquivo_origem` e `010`/`011` com `{arquivo, pct}`; depois `020_limpar_cadastro.sql`, `ANALYZE` e as checagens; devolve o caminho do relatório
- **Dependencies**: `db`, `qualidade`, `config`
- **Reuses**: carga idempotente por `arquivo_origem` (projeto-a-reclamacoes)

### qualidade

- **Purpose**: Checagens QUA-01 a QUA-06 e o relatório da carga.
- **Location**: `src/projeto_a/qualidade.py` + `sql/031_*.sql` a `sql/036_*.sql`
- **Interfaces**:
  - `checar_codigo_compra(conn) -> LinhaRelatorio`: levanta `ChecagemFalhou` com fração e pares
  - `checar_cobertura_temporal(conn, fim_alvo_teste: date) -> LinhaRelatorio`
  - `cobertura_ligacao(conn, janelas: list[tuple[date, date]]) -> list[LinhaRelatorio]`
  - `checar_familias(conn) -> LinhaRelatorio`, `fracao_selic_preco_zero(conn) -> LinhaRelatorio`
  - `gravar_relatorio(linhas: list[LinhaRelatorio], caminho: Path) -> None`: CSV `checagem, chave, valor, detalhe`
- **Dependencies**: `db`; as janelas de histórico vêm de `cortes.py` (feature 02). Até lá, a T11 usa a tabela de AD-004 como constante e a feature 02 troca pela função
- **Reuses**: —

### cli

- **Purpose**: `python -m projeto_a <comando>`.
- **Location**: `src/projeto_a/__main__.py`
- **Interfaces**: subcomandos do `argparse` de AD-003. Nesta feature, `baixar` e `carregar [--pct N]` funcionam e os outros saem com código 2 e a mensagem "ainda não implementado". Erros conhecidos (`ConfigError`, `PortalError`, `ChecagemFalhou`, `CargaError`) viram mensagem de uma linha e código 1.
- **Dependencies**: todos os anteriores
- **Reuses**: —

---

## Data Models

```sql
-- sql/001_schema.sql (idempotente)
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
  situacao_conta char(1), operou_12m char(1), arquivo_origem text NOT NULL);

-- sql/020_limpar_cadastro.sql recria as duas tabelas abaixo
-- investidores: investidores_bruto sem duplicatas exatas (sem arquivo_origem)
-- entidades(codigo_investidor text PRIMARY KEY, classe text CHECK (classe IN ('pf','pj','caridade')))

CREATE OR REPLACE FUNCTION bucket_amostra(codigo text) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$
  SELECT (('x' || substr(md5('projeto-a:' || codigo), 1, 8))::bit(32)::bigint % 10000)::int
$$;
```

**Família do título** (em `sql/010_tipar_operacoes.sql`, por `CASE` sobre `lower(tipo_titulo)`): contém `selic` → `selic`; `prefixado` → `prefixado`; `ipca` → `ipca`; `ntn-b1`, `renda` ou `educa` → `ntnb1`; `igp` → `outros`; senão `NULL`, e a QUA-04 para a carga.

**Relationships**: `operacoes.codigo_investidor` liga com `investidores.codigo_investidor` (1 para N: uma linha por instituição) e com `entidades` (1 para 1). Não há chave estrangeira: códigos sem cadastro existem e são medidos (QUA-03).

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `DATABASE_URL` ausente | `ConfigError` antes de qualquer trabalho | Mensagem de uma linha com a instrução do `.env.example`; código 1 |
| API do CKAN fora do ar ou `success = false` | `PortalError(url, status)`; arquivos existentes intactos | Código 1 com URL e status |
| Tamanho baixado ≠ `size` | Apaga o `.part` e repete até 3 vezes | Depois da terceira falha, código 1 com o nome do recurso |
| Cabeçalho inesperado, ZIP sem exatamente um CSV, UTF-8 inválido | `CargaError` antes ou durante o `COPY`; a transação do arquivo faz rollback | Código 1 com o arquivo e o detalhe |
| Data ou número inválido numa linha | Linha fica fora; contagem por arquivo e coluna no relatório | Nenhum; o número aparece no relatório |
| Premissa violada (QUA-01, QUA-02, QUA-04) | `ChecagemFalhou`; os dados carregados ficam para diagnóstico | Código 1 com a fração, a data ou os nomes |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| O portal responde 206 a `Range`, mas envia o arquivo inteiro | Portal (conferido em 2026-12-20) | Retomada impossível; download interrompido recomeça do zero | Download inteiro, checagem de tamanho, 3 tentativas, pular o que já está certo |
| O texto dos metadados contradiz os dados sobre o código de compra | Metadados das operações, seção "Operações no Tesouro Direto" | Alvo e variáveis invertidos | AD-005 + QUA-01 a cada carga |
| Nomes de título mudam entre anos ("NTN-B1" em 2023) | Arquivos de operações | Família errada ou nula | `CASE` por padrão + QUA-04 para a carga |
| O cadastro de 2021 e o GZ completo têm `last_modified` 2026-05-03; os demais, 2026-12-05 | API do CKAN | Campos de situação diferentes entre anos | Esses campos não entram no modelo (AD-006); o manifest registra as datas |
| Volume: cerca de 1 GB de CSV por ano de operações | `carga.py` | Carga lenta | Staging `UNLOGGED`, `TRUNCATE` por arquivo, filtro da amostra no `INSERT ... SELECT`, `ANALYZE` ao fim |
| Testes de integração precisam de um PostgreSQL | CI e máquina local | Testes não rodam sem banco | Serviço `postgres:17` no CI; localmente o PostgreSQL 17 nativo com schema temporário por sessão |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Como enviar o CSV ao banco | `cursor.copy(...)` do psycopg 3 com `copy.write(bytes)` em blocos, lendo o membro do ZIP | Sem extrair ~1 GB para o disco; API conferida no Context7 (`/psycopg/psycopg`, "Copy block-by-block with Copy.write()") |
| Hash da amostra | `md5` com sal, primeiros 8 dígitos hex | Estável entre versões; o `hashtext` do PostgreSQL não garante isso |
| Cliente HTTP | `urllib.request` | Um GET de JSON e downloads em blocos não justificam dependência nova |
| Família do título | `CASE` em SQL, sem cópia em Python | Uma única implementação, testada na integração |
| Código do investidor | `text` | Metadados: "campo de texto, 10 posições" |
