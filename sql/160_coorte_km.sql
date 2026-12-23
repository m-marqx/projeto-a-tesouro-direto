-- Coorte do Kaplan-Meier: pessoas físicas que aderiram depois do início da cobertura e fizeram
-- a primeira compra até :fim_entrada_km. Uma linha por investidor: grupo (família da primeira
-- compra), dias até a próxima compra em outra data e evento; sem ela até :fim_observacao_km,
-- censura nessa data. Quem tem alguma adesão não informada (NULL) fica fora: ela pode ser antiga.
WITH novos AS (
  SELECT codigo_investidor
  FROM investidores
  JOIN entidades USING (codigo_investidor)
  WHERE classe = 'pf'
  GROUP BY codigo_investidor
  HAVING min(data_adesao) >= :inicio_cobertura AND bool_and(data_adesao IS NOT NULL)
), compras AS (
  SELECT
    codigo_investidor, data_operacao, familia,
    min(data_operacao) OVER (PARTITION BY codigo_investidor) AS primeira
  FROM operacoes
  JOIN novos USING (codigo_investidor)
  WHERE tipo_operacao = :compra AND data_operacao <= :fim_observacao_km
), resumo AS (
  SELECT
    codigo_investidor, primeira,
    min(familia) FILTER (WHERE data_operacao = primeira)             AS familia,
    count(DISTINCT familia) FILTER (WHERE data_operacao = primeira)  AS n_familias,
    min(data_operacao) FILTER (WHERE data_operacao > primeira)       AS proxima
  FROM compras
  GROUP BY codigo_investidor, primeira
)
SELECT
  codigo_investidor,
  CASE WHEN n_familias > 1 THEN 'multiplos' ELSE familia END  AS grupo,
  coalesce(proxima, :fim_observacao_km) - primeira            AS duracao_dias,
  (proxima IS NOT NULL)::integer                              AS evento
FROM resumo
WHERE primeira BETWEEN :inicio_cobertura AND :fim_entrada_km
ORDER BY codigo_investidor COLLATE "C";
