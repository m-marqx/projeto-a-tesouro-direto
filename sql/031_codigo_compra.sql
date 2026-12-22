-- QUA-01: no mesmo dia e título, o investidor compra mais caro do que vende (AD-005). Conta os
-- pares com C e V e em quantos deles o preço médio do código de compra é o maior.
WITH pares AS (
  SELECT
    avg(valor_titulo) FILTER (WHERE tipo_operacao = :compra)  AS preco_compra,
    avg(valor_titulo) FILTER (WHERE tipo_operacao <> :compra) AS preco_venda
  FROM operacoes
  WHERE familia <> 'selic' AND tipo_operacao IN ('C', 'V')
  GROUP BY data_operacao, tipo_titulo, vencimento
)
SELECT
  count(*)                                            AS pares,
  count(*) FILTER (WHERE preco_compra > preco_venda)  AS compra_mais_cara
FROM pares
WHERE preco_compra IS NOT NULL AND preco_venda IS NOT NULL;
