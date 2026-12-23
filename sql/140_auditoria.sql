-- Atributos usados só na auditoria (AD-006). Nunca entram em base_modelo.
-- Região sai da UF do perfil. Gênero e idade vêm da linha de menor adesão até o corte (empate:
-- valor informado primeiro). A idade é a da extração, a maior adesão do cadastro: desconta os
-- anos completos entre o corte e ela.
CREATE TABLE auditoria_cortes AS
WITH extracao AS (
  SELECT max(data_adesao) AS data FROM investidores
), perfil AS (
  SELECT DISTINCT ON (p.corte, p.codigo_investidor)
    p.corte, p.codigo_investidor, p.uf, i.genero,
    i.idade - extract(year FROM age(extracao.data, p.corte)) AS idade
  FROM relacionamento_perfil AS p
  CROSS JOIN extracao
  LEFT JOIN (
    SELECT codigo_investidor, data_adesao, idade,
           CASE WHEN genero IN ('M', 'F') THEN genero END AS genero
    FROM investidores
  ) AS i ON i.codigo_investidor = p.codigo_investidor AND i.data_adesao <= p.corte
  ORDER BY p.corte, p.codigo_investidor, i.data_adesao, i.genero, i.idade
)
SELECT
  corte, codigo_investidor, genero,
  CASE
    WHEN idade IS NULL THEN 'ignorada'
    WHEN idade < 25 THEN '<25'
    WHEN idade < 35 THEN '25–34'
    WHEN idade < 45 THEN '35–44'
    WHEN idade < 60 THEN '45–59'
    ELSE '≥60'
  END AS faixa_etaria,
  CASE
    WHEN uf IN ('AC', 'AM', 'AP', 'PA', 'RO', 'RR', 'TO') THEN 'Norte'
    WHEN uf IN ('AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE') THEN 'Nordeste'
    WHEN uf IN ('DF', 'GO', 'MS', 'MT') THEN 'Centro-Oeste'
    WHEN uf IN ('ES', 'MG', 'RJ', 'SP') THEN 'Sudeste'
    WHEN uf IN ('PR', 'RS', 'SC') THEN 'Sul'
    WHEN uf = 'EX' THEN 'Exterior'
    ELSE 'Ignorada'
  END AS regiao
FROM perfil;
