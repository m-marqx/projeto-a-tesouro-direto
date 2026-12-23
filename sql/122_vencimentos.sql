-- Valor a vencer na janela do alvo: compras menos saídas de cada (título, vencimento) no
-- histórico de vencimentos, com piso zero por título. O vencimento é conhecido desde a compra;
-- as operações continuam limitadas ao corte.
CREATE TABLE vencimentos AS
WITH posicoes AS (
  SELECT
    p.corte, p.codigo_investidor,
    greatest(sum(CASE WHEN o.tipo_operacao = :compra THEN o.valor_operacao
                      ELSE -o.valor_operacao END), 0) AS valor
  FROM populacao AS p
  JOIN cortes AS c USING (corte)
  JOIN operacoes AS o ON o.codigo_investidor = p.codigo_investidor
                     AND (o.tipo_operacao = :compra OR o.tipo_operacao IN ('V', 'R'))
                     AND o.data_operacao > c.inicio_vencimentos AND o.data_operacao <= c.corte
                     AND o.vencimento > c.corte AND o.vencimento <= c.fim_alvo
  GROUP BY p.corte, p.codigo_investidor, o.tipo_titulo, o.vencimento
)
SELECT
  p.corte, p.codigo_investidor,
  coalesce(sum(v.valor), 0)::numeric(18, 2) AS valor_a_vencer_6m
FROM populacao AS p
LEFT JOIN posicoes AS v USING (corte, codigo_investidor)
GROUP BY p.corte, p.codigo_investidor;
