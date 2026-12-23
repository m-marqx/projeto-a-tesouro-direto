-- Investidores e abandonos por canal predominante em cada corte de treino. O canal vem de todas
-- as operações dos 12 meses até o corte: prop_homebroker_12m é a fração delas no homebroker, e
-- 0.5 é representado sem erro, então o empate é exato. Validação e teste ficam fora daqui.
SELECT
  corte,
  CASE WHEN prop_homebroker_12m > 0.5 THEN 'homebroker'
       WHEN prop_homebroker_12m < 0.5 THEN 'site'
       ELSE 'misto' END AS canal,
  count(*)              AS n,
  sum(alvo)             AS abandonos
FROM base_modelo
WHERE papel = 'treino'
GROUP BY 1, 2;
