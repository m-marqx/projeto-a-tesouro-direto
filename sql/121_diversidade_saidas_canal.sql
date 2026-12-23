-- Composição das compras por família, saídas (V e R) e canal nos 12 meses até o corte.
-- As participações usam só a parte positiva de cada compra; os totais preservam o sinal.
CREATE TABLE diversidade_saidas_canal AS
WITH ops AS (
  SELECT
    p.corte, p.codigo_investidor, o.data_operacao, o.tipo_titulo, o.familia, o.canal,
    o.valor_operacao,
    o.tipo_operacao = :compra      AS compra,
    o.tipo_operacao IN ('V', 'R')  AS saida,
    CASE WHEN o.tipo_operacao = :compra THEN greatest(o.valor_operacao, 0) END AS positivo
  FROM populacao AS p
  JOIN cortes AS c USING (corte)
  JOIN operacoes AS o ON o.codigo_investidor = p.codigo_investidor
                     AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
), agregado AS (
  SELECT
    corte, codigo_investidor,
    count(DISTINCT tipo_titulo) FILTER (WHERE compra)     AS n_tipos_titulo,
    nullif(sum(positivo), 0)                              AS total,
    sum(positivo) FILTER (WHERE familia = 'selic')        AS selic,
    sum(positivo) FILTER (WHERE familia = 'prefixado')    AS prefixado,
    sum(positivo) FILTER (WHERE familia = 'ipca')         AS ipca,
    sum(positivo) FILTER (WHERE familia = 'ntnb1')        AS ntnb1,
    sum(positivo) FILTER (WHERE familia = 'outros')       AS outros,
    count(DISTINCT data_operacao) FILTER (WHERE saida)    AS n_dias_saida,
    sum(valor_operacao) FILTER (WHERE saida)              AS valor_saidas,
    count(*) FILTER (WHERE canal = 'H')::float8 / count(*) AS prop_homebroker
  FROM ops
  GROUP BY corte, codigo_investidor
)
SELECT
  corte, codigo_investidor,
  n_tipos_titulo::integer                      AS n_tipos_titulo_12m,
  coalesce(selic / total, 0)::float8           AS part_selic_12m,
  coalesce(prefixado / total, 0)::float8       AS part_prefixado_12m,
  coalesce(ipca / total, 0)::float8            AS part_ipca_12m,
  coalesce(ntnb1 / total, 0)::float8           AS part_ntnb1_12m,
  coalesce(outros / total, 0)::float8          AS part_outros_12m,
  n_dias_saida::integer                        AS n_dias_saida_12m,
  coalesce(valor_saidas, 0)::numeric(18, 2)    AS valor_saidas_12m,
  prop_homebroker                              AS prop_homebroker_12m
FROM agregado;
