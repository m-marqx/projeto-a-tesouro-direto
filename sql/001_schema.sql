-- Schema das duas bases. Idempotente: roda no início de toda carga.

CREATE TABLE IF NOT EXISTS metadados_pipeline (
  etapa    text PRIMARY KEY CHECK (etapa IN ('carga', 'base')),
  conteudo jsonb NOT NULL
);

-- Staging só com texto, na mesma ordem das colunas dos CSVs de origem.
CREATE UNLOGGED TABLE IF NOT EXISTS stg_operacoes (
  codigo_investidor text,
  data_operacao     text,
  tipo_titulo       text,
  vencimento_titulo text,
  quantidade        text,
  valor_titulo      text,
  valor_operacao    text,
  tipo_operacao     text,
  canal_operacao    text
);

CREATE UNLOGGED TABLE IF NOT EXISTS stg_investidores (
  codigo_investidor text,
  data_adesao       text,
  estado_civil      text,
  genero            text,
  profissao         text,
  idade             text,
  uf                text,
  cidade            text,
  pais              text,
  situacao_conta    text,
  operou_12m        text
);

CREATE TABLE IF NOT EXISTS operacoes (
  codigo_investidor text NOT NULL,
  data_operacao     date NOT NULL,
  tipo_titulo       text NOT NULL,
  familia           text NOT NULL
    CHECK (familia IN ('selic', 'prefixado', 'ipca', 'ntnb1', 'outros')),
  vencimento        date NOT NULL,
  quantidade        numeric(18, 2) NOT NULL,
  valor_titulo      numeric(18, 2) NOT NULL, -- zero no Tesouro Selic: não usar para valores
  valor_operacao    numeric(18, 2) NOT NULL,
  tipo_operacao     char(1) NOT NULL CHECK (tipo_operacao IN ('C', 'V', 'R', 'D')),
  canal             char(1) NOT NULL CHECK (canal IN ('S', 'H')),
  arquivo_origem    text NOT NULL
);
CREATE INDEX IF NOT EXISTS operacoes_codigo_data ON operacoes (codigo_investidor, data_operacao);

CREATE TABLE IF NOT EXISTS investidores_bruto (
  codigo_investidor text NOT NULL,
  data_adesao       date NOT NULL,
  estado_civil      text,
  genero            char(1),
  profissao         text,
  idade             smallint,
  uf                text,
  cidade            text,
  pais              text,
  situacao_conta    char(1),
  operou_12m        char(1),
  linha_md5         uuid NOT NULL, -- texto de origem das 11 colunas, para achar duplicatas exatas
  arquivo_origem    text NOT NULL
);

-- Mesma fórmula de projeto_a.amostra.bucket (AD-007).
CREATE OR REPLACE FUNCTION bucket_amostra(codigo text) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$
  SELECT (('x' || substr(md5('projeto-a:' || codigo), 1, 8))::bit(32)::bigint % 10000)::int
$$;

-- Conversões do formato de origem. Valor inválido vira NULL, para ser contado sem parar a carga.
CREATE OR REPLACE FUNCTION data_br(valor text) RETURNS date
LANGUAGE sql STABLE AS $$
  SELECT CASE
    WHEN valor ~ '^\d{2}/\d{2}/\d{4}$'
     AND pg_input_is_valid(right(valor, 4) || '-' || substr(valor, 4, 2) || '-' || left(valor, 2), 'date')
    THEN (right(valor, 4) || '-' || substr(valor, 4, 2) || '-' || left(valor, 2))::date
  END
$$;

-- Até 15 dígitos inteiros: cabe em numeric(18, 2) mesmo depois do arredondamento.
CREATE OR REPLACE FUNCTION numero_br(valor text) RETURNS numeric
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN valor ~ '^-?\d{1,15}(,\d+)?$' THEN replace(valor, ',', '.')::numeric END
$$;

-- Família do título pelo nome, que muda entre os anos. NULL: título desconhecido (QUA-04).
CREATE OR REPLACE FUNCTION familia_titulo(nome text) RETURNS text
LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE
    WHEN lower(nome) LIKE '%selic%' THEN 'selic'
    WHEN lower(nome) LIKE '%prefixado%' THEN 'prefixado'
    WHEN lower(nome) LIKE '%ipca%' THEN 'ipca'
    WHEN lower(nome) ~ 'ntn-b1|renda|educa' THEN 'ntnb1'
    WHEN lower(nome) LIKE '%igp%' THEN 'outros'
  END
$$;
