-- Compradores do histórico que ficam fora da população, por corte: 'pj' e 'sem_cadastro'.
-- Os abandonos saem só para os sem cadastro e só nos cortes de :papeis (ALV-03): nos demais o
-- alvo nem é calculado.
WITH fora AS (
  SELECT c.corte, c.papel, c.fim_alvo, o.codigo_investidor,
         coalesce(e.classe, 'sem_cadastro') AS grupo
  FROM cortes AS c
  JOIN operacoes AS o ON o.tipo_operacao = :compra
                     AND o.data_operacao > c.inicio_12m AND o.data_operacao <= c.corte
  LEFT JOIN entidades AS e ON e.codigo_investidor = o.codigo_investidor
  WHERE e.classe IS DISTINCT FROM 'pf'
  GROUP BY c.corte, c.papel, c.fim_alvo, o.codigo_investidor, e.classe
)
SELECT
  corte, grupo, count(*) AS n,
  sum(CASE WHEN grupo = 'sem_cadastro' AND papel = ANY(:papeis) THEN (NOT EXISTS (
    SELECT FROM operacoes AS f
    WHERE f.codigo_investidor = fora.codigo_investidor
      AND f.tipo_operacao = :compra
      AND f.data_operacao > fora.corte AND f.data_operacao <= fora.fim_alvo
  ))::int END) AS abandonos
FROM fora
GROUP BY corte, grupo;
