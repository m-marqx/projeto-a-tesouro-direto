-- Contagens do cadastro limpo e códigos amostrados em cada base, para o relatório.
SELECT
  (SELECT count(DISTINCT codigo_investidor) FROM operacoes) AS codigos_operacoes,
  count(*)                                    AS codigos_cadastro,
  (SELECT count(*) FROM investidores_bruto) - (SELECT count(*) FROM investidores)
                                              AS duplicatas_removidas,
  count(*) FILTER (WHERE classe = 'pf')       AS pf,
  count(*) FILTER (WHERE classe = 'pj')       AS pj,
  count(*) FILTER (WHERE classe = 'caridade') AS caridade
FROM entidades;
