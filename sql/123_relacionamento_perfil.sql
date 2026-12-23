-- Tempo de casa, número de instituições e perfil, só com as adesões até o corte. O perfil vem
-- da linha de menor adesão (empate: menor UF, depois menor profissão; vazios por último). A
-- ordem dos textos é fixa ("C") para não depender da localidade do banco.
-- Adesão NULL (data não informada, AD-013) não satisfaz o JOIN.
CREATE TABLE relacionamento_perfil AS
SELECT DISTINCT ON (p.corte, p.codigo_investidor)
  p.corte, p.codigo_investidor,
  p.corte - i.data_adesao AS dias_desde_adesao,
  (count(i.data_adesao) OVER (PARTITION BY p.corte, p.codigo_investidor))::integer
    AS n_instituicoes,
  i.uf, i.profissao
FROM populacao AS p
LEFT JOIN (
  SELECT
    codigo_investidor, data_adesao,
    CASE WHEN nullif(pais, '') <> 'BRASIL' THEN 'EX' ELSE nullif(uf, '') END AS uf,
    nullif(profissao, '') AS profissao
  FROM investidores
) AS i ON i.codigo_investidor = p.codigo_investidor AND i.data_adesao <= p.corte
ORDER BY p.corte, p.codigo_investidor, i.data_adesao, i.uf COLLATE "C", i.profissao COLLATE "C";
