-- Calendário dos cortes (AD-004). As datas vêm prontas de projeto_a.cortes: nenhum SQL calcula
-- janela. Os inícios são exclusive; corte e fim_alvo são inclusive.
CREATE TABLE IF NOT EXISTS cortes (
  corte                       date PRIMARY KEY,
  papel                       text NOT NULL CHECK (papel IN ('treino', 'validacao', 'teste')),
  inicio_3m                   date NOT NULL,
  inicio_6m                   date NOT NULL,
  inicio_12m                  date NOT NULL,
  inicio_vencimentos          date NOT NULL,
  meses_historico_vencimentos smallint NOT NULL
    CHECK (meses_historico_vencimentos BETWEEN 12 AND 17),
  fim_alvo                    date NOT NULL
);
