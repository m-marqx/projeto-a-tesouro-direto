-- Agenda, no próprio banco, só o recálculo das variáveis mensais: dia 10, às 9h no fuso de
-- `cron.timezone` (GMT por padrão). Aplicar à mão, uma vez, depois do primeiro `atualizar`. Exige o
-- pg_cron, e aplicar de novo só troca o agendamento. O risco publicado não muda por aqui.
SELECT cron.schedule('projeto-a-recalculo-mensal', '0 9 10 * *', 'CALL mensal.recalcular_variaveis()');
