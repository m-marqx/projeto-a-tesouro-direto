-- Saída de `atualizar`: o risco de cada investidor no corte mensal e a identidade do lote que o
-- produziu. As duas mudam sempre na mesma transação.
CREATE TABLE IF NOT EXISTS risco_atual (
  codigo_investidor text PRIMARY KEY,
  corte             date NOT NULL,
  probabilidade     float8 NOT NULL CHECK (probabilidade BETWEEN 0 AND 1),
  decil             smallint NOT NULL CHECK (decil BETWEEN 1 AND 10), -- 10 = maior risco
  impressao         text NOT NULL
);

CREATE TABLE IF NOT EXISTS ultimo_lote_aplicado (
  unico      boolean PRIMARY KEY DEFAULT true CHECK (unico), -- no máximo uma linha
  identidade jsonb NOT NULL,
  n          integer NOT NULL,
  soma       text NOT NULL -- md5 de risco_atual em ordem de código
);
