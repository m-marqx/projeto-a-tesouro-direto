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
  arquivo_origem    text NOT NULL
);

-- Mesma fórmula de projeto_a.amostra.bucket (AD-007).
CREATE OR REPLACE FUNCTION bucket_amostra(codigo text) RETURNS integer
LANGUAGE sql IMMUTABLE AS $$
  SELECT (('x' || substr(md5('projeto-a:' || codigo), 1, 8))::bit(32)::bigint % 10000)::int
$$;
