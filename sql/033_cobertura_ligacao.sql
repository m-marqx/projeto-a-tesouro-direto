-- QUA-03: códigos distintos com operações e quantos deles têm cadastro. Com :inicio e :fim, só
-- os compradores da janela (inicio, fim]; com os dois nulos, todos os códigos com operações.
SELECT count(*) AS codigos, count(e.codigo_investidor) AS ligados
FROM (
  SELECT DISTINCT codigo_investidor
  FROM operacoes
  WHERE CAST(:inicio AS date) IS NULL
     OR (tipo_operacao = :compra AND data_operacao > :inicio AND data_operacao <= :fim)
) AS o
LEFT JOIN entidades AS e USING (codigo_investidor);
