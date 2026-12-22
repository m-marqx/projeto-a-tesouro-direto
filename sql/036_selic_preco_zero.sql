-- QUA-05: fração das operações do Tesouro Selic com Valor do Título igual a zero.
SELECT count(*) FILTER (WHERE valor_titulo = 0)::float8 / nullif(count(*), 0)
FROM operacoes
WHERE familia = 'selic';
