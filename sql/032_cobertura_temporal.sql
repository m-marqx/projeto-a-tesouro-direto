-- QUA-02: última data coberta pelas operações e os meses de :inicio a :fim sem nenhuma delas.
SELECT
  (SELECT max(data_operacao) FROM operacoes) AS fim_cobertura,
  ARRAY(
    SELECT generate_series(CAST(:inicio AS timestamp), CAST(:fim AS timestamp), '1 month')::date
    EXCEPT
    SELECT DISTINCT date_trunc('month', data_operacao)::date FROM operacoes
    ORDER BY 1
  ) AS meses_vazios;
