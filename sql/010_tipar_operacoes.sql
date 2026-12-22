-- Converte a staging de um arquivo de operações, insere as linhas válidas da amostra e devolve
-- as contagens. As contagens por coluna consideram só a amostra; uma linha com dois campos
-- inválidos conta nas duas colunas.
WITH amostra AS (
  SELECT
    codigo_investidor,
    data_br(data_operacao)              AS data_operacao,
    tipo_titulo,
    familia_titulo(tipo_titulo)         AS familia,
    data_br(vencimento_titulo)          AS vencimento,
    numero_br(quantidade)               AS quantidade,
    numero_br(valor_titulo)             AS valor_titulo,
    numero_br(valor_operacao)           AS valor_operacao,
    CASE WHEN tipo_operacao IN ('C', 'V', 'R', 'D') THEN tipo_operacao END AS tipo_operacao,
    CASE WHEN rtrim(canal_operacao, E'\r') IN ('S', 'H')
         THEN rtrim(canal_operacao, E'\r') END                             AS canal
  FROM stg_operacoes
  WHERE bucket_amostra(codigo_investidor) < 100 * :pct
), inserida AS (
  INSERT INTO operacoes (
    codigo_investidor, data_operacao, tipo_titulo, familia, vencimento, quantidade,
    valor_titulo, valor_operacao, tipo_operacao, canal, arquivo_origem)
  SELECT
    codigo_investidor, data_operacao, tipo_titulo, familia, vencimento, quantidade,
    valor_titulo, valor_operacao, tipo_operacao, canal, :arquivo
  FROM amostra
  WHERE num_nulls(data_operacao, vencimento, quantidade, valor_titulo, valor_operacao,
                  tipo_operacao, canal) = 0
  RETURNING valor_operacao
)
SELECT
  (SELECT count(*) FROM inserida)                           AS carregadas,
  (SELECT count(*) FROM inserida WHERE valor_operacao <= 0) AS valor_nao_positivo,
  count(*) FILTER (WHERE data_operacao IS NULL)             AS data_operacao,
  count(*) FILTER (WHERE vencimento IS NULL)                AS vencimento,
  count(*) FILTER (WHERE quantidade IS NULL)                AS quantidade,
  count(*) FILTER (WHERE valor_titulo IS NULL)              AS valor_titulo,
  count(*) FILTER (WHERE valor_operacao IS NULL)            AS valor_operacao,
  count(*) FILTER (WHERE tipo_operacao IS NULL)             AS tipo_operacao,
  count(*) FILTER (WHERE canal IS NULL)                     AS canal
FROM amostra;
