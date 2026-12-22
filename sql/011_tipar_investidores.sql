-- Converte a staging de um arquivo do cadastro, insere as linhas válidas da amostra e devolve as
-- contagens. Idade "00*" é erro conhecido do cadastro e vira NULL; idade vazia também fica NULL.
WITH amostra AS (
  SELECT
    codigo_investidor,
    data_br(data_adesao) AS data_adesao,
    estado_civil, genero, profissao,
    CASE WHEN idade ~ '^\d{1,3}$' AND idade !~ '^00' THEN idade::smallint END AS idade,
    coalesce(idade ~ '^00', false)          AS idade_00,
    coalesce(idade !~ '^(00.*|\d{1,3})$', false) AS idade_invalida,
    uf, cidade, pais, situacao_conta, operou_12m,
    md5(s::text)::uuid AS linha_md5
  FROM stg_investidores AS s
  WHERE bucket_amostra(codigo_investidor) < 100 * :pct
), inserida AS (
  INSERT INTO investidores_bruto (
    codigo_investidor, data_adesao, estado_civil, genero, profissao, idade, uf, cidade, pais,
    situacao_conta, operou_12m, linha_md5, arquivo_origem)
  SELECT
    codigo_investidor, data_adesao, estado_civil, genero, profissao, idade, uf, cidade, pais,
    situacao_conta, operou_12m, linha_md5, :arquivo
  FROM amostra
  WHERE data_adesao IS NOT NULL AND NOT idade_invalida
  RETURNING 1
)
SELECT
  (SELECT count(*) FROM inserida)             AS carregadas,
  count(*) FILTER (WHERE data_adesao IS NULL) AS data_adesao,
  count(*) FILTER (WHERE idade_invalida)      AS idade,
  count(*) FILTER (WHERE idade_00)            AS idade_00
FROM amostra;
