-- Uma linha por (corte, investidor da população): papel, alvo e as variáveis do modelo, na
-- ordem de projeto_a.variaveis.FEATURES. Nenhuma coluna da auditoria.
CREATE TABLE base_modelo AS
SELECT
  p.corte, p.papel, p.codigo_investidor, p.alvo,
  r.dias_desde_ultima_compra,
  r.n_dias_compra_3m, r.n_dias_compra_6m, r.n_dias_compra_12m,
  r.valor_compras_3m, r.valor_compras_6m, r.valor_compras_12m,
  d.n_tipos_titulo_12m,
  d.part_selic_12m, d.part_prefixado_12m, d.part_ipca_12m, d.part_ntnb1_12m, d.part_outros_12m,
  d.n_dias_saida_12m, d.valor_saidas_12m, d.prop_homebroker_12m,
  v.valor_a_vencer_6m,
  l.dias_desde_adesao, l.n_instituicoes, l.uf, l.profissao
FROM populacao AS p
JOIN rfv AS r USING (corte, codigo_investidor)
JOIN diversidade_saidas_canal AS d USING (corte, codigo_investidor)
JOIN vencimentos AS v USING (corte, codigo_investidor)
JOIN relacionamento_perfil AS l USING (corte, codigo_investidor);
