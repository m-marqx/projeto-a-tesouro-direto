-- QUA-04: títulos da staging, na amostra, que nenhuma família reconhece.
SELECT DISTINCT coalesce(tipo_titulo, '(vazio)') AS titulo
FROM stg_operacoes
WHERE bucket_amostra(codigo_investidor) < 100 * :pct
  AND familia_titulo(tipo_titulo) IS NULL
ORDER BY titulo;
