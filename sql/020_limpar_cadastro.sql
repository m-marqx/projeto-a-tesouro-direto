-- Recria o cadastro limpo e a classe de cada código a partir de investidores_bruto.
DROP TABLE IF EXISTS investidores, entidades;

-- Uma linha por instituição: só saem as linhas com o mesmo texto de origem nas 11 colunas.
-- Linhas que a tipagem iguala (idade "00*" e vazia, por exemplo) ficam.
-- Adesão em 1900 é data não informada e vira NULL (AD-013).
CREATE TABLE investidores AS
SELECT DISTINCT ON (linha_md5)
  codigo_investidor,
  CASE WHEN extract(year FROM data_adesao) <> 1900 THEN data_adesao END AS data_adesao,
  estado_civil, genero, profissao, idade, uf, cidade, pais,
  situacao_conta, operou_12m
FROM investidores_bruto;
CREATE INDEX investidores_codigo ON investidores (codigo_investidor);

CREATE TABLE entidades (
  codigo_investidor text PRIMARY KEY,
  classe            text NOT NULL CHECK (classe IN ('pf', 'pj'))
);
-- Pessoa jurídica exige os três sinais na mesma linha: sozinhos, a data de 1900 e o gênero N são
-- campos não informados de pessoas físicas (AD-013).
INSERT INTO entidades
SELECT
  codigo_investidor,
  CASE
    WHEN bool_or(
      extract(year FROM data_adesao) = 1900 AND genero = 'N' AND profissao = 'Não se aplica'
    ) THEN 'pj'
    ELSE 'pf'
  END
FROM investidores_bruto
GROUP BY codigo_investidor;
