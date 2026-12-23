-- Recência, frequência (dias distintos com compra) e valor das compras até o corte.
CREATE TABLE rfv AS
SELECT
  p.corte, p.codigo_investidor,
  p.corte - max(o.data_operacao) AS dias_desde_ultima_compra,
  (count(DISTINCT o.data_operacao) FILTER (WHERE o.data_operacao > c.inicio_3m))::integer
    AS n_dias_compra_3m,
  (count(DISTINCT o.data_operacao) FILTER (WHERE o.data_operacao > c.inicio_6m))::integer
    AS n_dias_compra_6m,
  count(DISTINCT o.data_operacao)::integer AS n_dias_compra_12m,
  coalesce(sum(o.valor_operacao) FILTER (WHERE o.data_operacao > c.inicio_3m), 0)::numeric(18, 2)
    AS valor_compras_3m,
  coalesce(sum(o.valor_operacao) FILTER (WHERE o.data_operacao > c.inicio_6m), 0)::numeric(18, 2)
    AS valor_compras_6m,
  sum(o.valor_operacao)::numeric(18, 2) AS valor_compras_12m
FROM populacao AS p
JOIN cortes AS c USING (corte)
JOIN operacoes AS o ON o.codigo_investidor = p.codigo_investidor
                   AND o.tipo_operacao = :compra
                   AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
GROUP BY p.corte, p.codigo_investidor;
