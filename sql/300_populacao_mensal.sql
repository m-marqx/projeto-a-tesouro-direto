-- População do corte mensal: a mesma regra de sql/110, sem o alvo. O 110 leria operações depois
-- do corte, que aqui ainda não terminaram de acontecer.
CREATE TABLE populacao AS
SELECT
  c.corte, c.papel, o.codigo_investidor,
  NULL::smallint AS alvo
FROM cortes AS c
JOIN operacoes AS o ON o.tipo_operacao = :compra
                   AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
JOIN entidades AS e ON e.codigo_investidor = o.codigo_investidor AND e.classe = 'pf'
GROUP BY c.corte, c.papel, o.codigo_investidor;
