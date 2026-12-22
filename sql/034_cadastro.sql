-- Contagens do cadastro limpo para o relatório.
SELECT
  (SELECT count(*) FROM investidores_bruto) - (SELECT count(*) FROM investidores)
                                              AS duplicatas_removidas,
  count(*) FILTER (WHERE classe = 'pf')       AS pf,
  count(*) FILTER (WHERE classe = 'pj')       AS pj,
  count(*) FILTER (WHERE classe = 'caridade') AS caridade
FROM entidades;
