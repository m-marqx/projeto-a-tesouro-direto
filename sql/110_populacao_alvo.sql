-- População e alvo de cada corte: pessoas físicas com alguma compra nos 12 meses até o corte.
-- alvo = 1 quando não há compra em (corte, fim_alvo]. Este é o único SQL da base que lê
-- operações depois do corte.
CREATE TABLE populacao AS
SELECT
  c.corte, c.papel, o.codigo_investidor,
  CASE WHEN EXISTS (
    SELECT FROM operacoes AS f
    WHERE f.codigo_investidor = o.codigo_investidor
      AND f.tipo_operacao = :compra
      AND f.data_operacao > c.corte AND f.data_operacao <= c.fim_alvo
  ) THEN 0 ELSE 1 END::smallint AS alvo
FROM cortes AS c
JOIN operacoes AS o ON o.tipo_operacao = :compra
                   AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
JOIN entidades AS e ON e.codigo_investidor = o.codigo_investidor AND e.classe = 'pf'
GROUP BY c.corte, c.papel, c.fim_alvo, o.codigo_investidor;
