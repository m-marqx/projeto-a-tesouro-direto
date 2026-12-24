-- Primeira compra de cada investidor da população em (corte, limite], ou NULL. Um limite por
-- corte, o maior fim de alvo em que ele é usado: nada depois dele é lido.
SELECT
  p.corte, p.codigo_investidor,
  min(o.data_operacao) AS proxima_compra
FROM unnest(CAST(:cortes AS date[]), CAST(:limites AS date[])) AS l (corte, limite)
JOIN populacao AS p USING (corte)
LEFT JOIN operacoes AS o ON o.codigo_investidor = p.codigo_investidor
                        AND o.tipo_operacao = :compra
                        AND o.data_operacao > l.corte AND o.data_operacao <= l.limite
GROUP BY p.corte, p.codigo_investidor;
