# LESSONS — auto-maintained by scripts/lessons.py

> Machine-owned. Do NOT hand-edit. Changes are overwritten on the next `lessons.py` write.
> Canonical state lives in `.specs/lessons.json`. Edit lessons only via the script.
> promote_threshold=2 distinct features · window_days=45 · quarantine_threshold=2

## Confirmed (load these at Specify/Design)

Corroborated across multiple features. Safe to apply as guidance.

### L-003 — Fixe em teste o valor literal das constantes que a spec define.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `config` · harmful: 0
- features: 01-dados-amostra, 02-variaveis-hipoteses
- evidence: validation.md rodada 1, M29 a M31 (config) (+1 more)
- last seen: 2026-12-23T18:05:44Z

### L-009 — Toda consulta que repete uma janela ou um filtro precisa do próprio teste de fronteira.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `sql` · harmful: 0
- features: 02-variaveis-hipoteses, 05-opcionais
- evidence: validation.md rodada 1, 111b a 111h (sql/111) (sql) (+1 more)
- last seen: 2026-12-24T06:16:18Z

### L-011 — Teste cada parâmetro lido dos metadados com um valor diferente do padrão.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `testes` · harmful: 0
- features: 02-variaveis-hipoteses, 05-opcionais
- evidence: validation.md rodada 1, H10 (hipoteses.py:125) (testes) (+1 more)
- last seen: 2026-12-24T06:16:18Z

### L-019 — Num teste de vazamento em log, permita só os números esperados em vez de procurar uma lista de proibidos.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `logs` · harmful: 0
- features: 03-modelos-avaliacao, 05-opcionais
- evidence: validation.md rodada 1, dr06 e dr07 (avaliacao_teste) (logs) (+1 more)
- last seen: 2026-12-24T06:16:19Z

### L-022 — Prenda cada número publicado à frase que o descreve, não só à presença dele no arquivo de origem.
- signal: `surviving_mutant` · recurrence: 2 feature(s) · scope: `docs` · harmful: 0
- features: 04-readme-publicacao, 05-opcionais
- evidence: validation.md, G2 (docs) (+2 more)
- last seen: 2026-12-24T06:16:18Z

## Candidates (under observation — do NOT load as guidance yet)

Seen once or not yet corroborated. Tracked, not trusted.

### L-001 — Teste cada arquivo de estado também ilegível, não só ausente.
- signal: `ac_gap` · recurrence: 1 feature(s) · scope: `download` · harmful: 0
- features: 01-dados-amostra
- evidence: validation.md rodada 1, manifest ilegível (download)
- last seen: 2026-12-22T23:16:52Z

### L-002 — Teste cada tipo de erro conhecido pela linha de comando, com o código de saída, não só na função que o levanta.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `cli` · harmful: 0
- features: 01-dados-amostra
- evidence: validation.md rodada 1, M25 e M26 (cli)
- last seen: 2026-12-22T23:16:52Z

### L-004 — Mensagem de erro não cita conteúdo lido de arquivo de dados, nem o texto da exceção da biblioteca.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `privacidade` · harmful: 0
- features: 01-dados-amostra
- evidence: validation.md rodada 1, carga AC4 (privacidade)
- last seen: 2026-12-22T23:16:52Z

### L-005 — Checagem de cobertura exige linhas em cada partição esperada, não só o valor máximo.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `qualidade` · harmful: 0
- features: 01-dados-amostra
- evidence: validation.md rodada 1, QUA-02 (qualidade)
- last seen: 2026-12-22T23:16:52Z

### L-006 — Teste se um grupo suprimido pode ser recalculado pela diferença entre os totais e as taxas publicados em todos os CSVs.
- signal: `ac_gap` · recurrence: 1 feature(s) · scope: `privacidade` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 1, Canal AC3 e AD-008 (lacuna 1) (privacidade)
- last seen: 2026-12-23T18:05:44Z

### L-007 — Dê valores diferentes a colunas vizinhas no fixture, para que uma troca de colunas mude o resultado.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `sql` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 1, 130b e 130d (sql/130) (sql)
- last seen: 2026-12-23T18:05:44Z

### L-008 — Teste cada chave de agrupamento com um caso em que juntar os grupos muda o total.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `sql` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 1, 122f e 122g (sql/122:16) (sql)
- last seen: 2026-12-23T18:05:45Z

### L-010 — Passe abs=0 ao pytest.approx quando o valor esperado puder ser menor que 1e-12.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 1, H11 (test_hipoteses.py:326) (testes)
- last seen: 2026-12-23T18:05:45Z

### L-012 — Defina na spec de que linha vem cada atributo do cadastro e como desempatar, inclusive com valor vazio.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `cadastro` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 1, Perfil AC1 e AC3 (sql/123:20, sql/140:19) (cadastro)
- last seen: 2026-12-23T18:05:46Z

### L-013 — Teste desempate com vários códigos, porque a ordem das linhas do fixture não é a ordem em que a carga as grava.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 2, 140a (sql/140:19) (testes)
- last seen: 2026-12-23T18:22:09Z

### L-014 — Teste cada campo do desempate com um caso em que só ele difere.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 2, 140h, 140i e 123k (testes)
- last seen: 2026-12-23T18:22:09Z

### L-015 — Rode cada notebook com cópias dos CSVs em que há grupo suprimido, um só grupo elegível e nenhum.
- signal: `ac_gap` · recurrence: 1 feature(s) · scope: `notebooks` · harmful: 0
- features: 02-variaveis-hipoteses
- evidence: validation.md rodada 3, N1 e N2 (HIP-07) (notebooks)
- last seen: 2026-12-23T18:45:23Z

### L-016 — Teste a regra de decisão no ponto em que é usada, com valores em que a regra certa e a errada dão respostas diferentes.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `modelagem` · harmful: 0
- features: 03-modelos-avaliacao
- evidence: validation.md rodada 1, dt12, dt12b e vt02 (treino) (modelagem)
- last seen: 2026-12-23T22:35:23Z

### L-017 — Um comando que não pode ler um conjunto de dados precisa de um teste que observe as consultas dele.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `banco` · harmful: 0
- features: 03-modelos-avaliacao
- evidence: validation.md rodada 1, dt07 (treino) (banco)
- last seen: 2026-12-23T22:35:23Z

### L-018 — Prove um intervalo de confiança refazendo o cálculo com as entradas certas; conter o valor pontual não basta.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `avaliacao` · harmful: 0
- features: 03-modelos-avaliacao
- evidence: validation.md rodada 1, dr40 (avaliacao_teste) (avaliacao)
- last seen: 2026-12-23T22:35:23Z

### L-020 — Ao suprimir um grupo, refaça o ataque por subtração para cada média publicada, não só para as contagens.
- signal: `spec_precision_gap` · recurrence: 1 feature(s) · scope: `privacidade` · harmful: 0
- features: 03-modelos-avaliacao
- evidence: validation.md rodada 1, lacuna 10 (AD-014) (privacidade)
- last seen: 2026-12-23T22:35:24Z

### L-021 — Dê a cada etapa simulada um horário diferente, para o teste saber qual delas foi usada.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 04-readme-publicacao
- evidence: validation.md, G1 (testes)
- last seen: 2026-12-24T01:59:35Z

### L-023 — Um teste parametrizado por uma expressão regular precisa falhar, e não ser pulado, quando ela não acha nada.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 04-readme-publicacao
- evidence: validation.md, L2 (segunda avaliação) (testes)
- last seen: 2026-12-24T03:44:37Z

### L-024 — Teste um limite na chamada que o escolhe, e não só na função que o recebe.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 04-readme-publicacao
- evidence: validation.md, L4 (segunda avaliação) (testes)
- last seen: 2026-12-24T03:44:38Z

### L-025 — Teste cada checagem chamada por um comando com um caso em que só ela falha.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `testes` · harmful: 0
- features: 05-opcionais
- evidence: validation.md, L4: A4 e A5 (mensal.py:301, :292) (testes)
- last seen: 2026-12-24T06:16:19Z

### L-026 — Teste cada restrição de uma tabela com uma linha que só ela recusa.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `sql` · harmful: 0
- features: 05-opcionais
- evidence: validation.md, L5: E1 a E3 (sql/310:4-7) (sql)
- last seen: 2026-12-24T06:16:19Z

### L-027 — Teste a busca por uma chave com um pedaço de uma chave presente, do começo e do fim, e exija não encontrado.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `api` · harmful: 0
- features: 05-opcionais
- evidence: validation.md, fase 4, F1: A10 e A12 (risco_api.py:15) (api)
- last seen: 2026-12-24T07:07:47Z

### L-028 — Prenda em teste a frase inteira de cada aviso ou garantia do README, não só o começo dela.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `docs` · harmful: 0
- features: 05-opcionais
- evidence: validation.md, fase 4, F2: R10 a R15 (README.md:254-263) (docs) (+1 more)
- last seen: 2026-12-24T07:13:40Z

### L-029 — Teste a busca por uma chave também com uma chave ausente que começa ou termina com uma presente.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `api` · harmful: 0
- features: 05-opcionais
- evidence: validation.md, fase 4, F3: N02 (risco_api.py:15) (api)
- last seen: 2026-12-24T07:13:40Z

## Quarantined (failed when applied — ignore)

A confirmed lesson that recurred alongside failure. Kept for the maintainer to review.

_none_
