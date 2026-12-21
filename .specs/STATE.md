# STATE

## Decisions

### AD-001
- **Decision**: Python 3.12 (fixado em `.python-version`), dependências fixadas com `uv` (`pyproject.toml` + `uv.lock`), pacote em `src/projeto_a/` e CLI única `python -m projeto_a <comando>`. Bibliotecas: pandas, NumPy, scikit-learn, lifelines, SQLAlchemy com psycopg 3 e matplotlib. Testes com pytest (marcador `integration` para os que usam PostgreSQL), lint e formatação com ruff (regras `ANN` para exigir tipagem nas funções públicas) e CI no GitHub Actions.
- **Reason**: Stack do PRD, reprodutibilidade (RNF01) e qualidade de código (RNF04). É a mesma convenção do projeto-b.
- **Trade-off**: Quem clonar precisa do `uv`. Esta máquina tem Python 3.14; o `uv` baixa o 3.12 sozinho. Não há mypy: a tipagem é exigida, mas não verificada por um checador de tipos.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-002
- **Decision**: PostgreSQL 16 ou mais recente é o único banco, acessado só por `DATABASE_URL`. Localmente roda o PostgreSQL 17 nativo já instalado nesta máquina, sem Docker. No CI roda o serviço `postgres:17`. O caminho dos dados é arquivo bruto → tabelas de staging `UNLOGGED` só com texto → tabelas tipadas. População, alvo e variáveis saem de SQL versionado em `sql/`, parametrizado pela tabela `cortes`. O Python orquestra, modela e avalia.
- **Reason**: O PRD põe o trabalho pesado no PostgreSQL (SQL é parte do portfólio). Esta máquina não tem Docker nem `psql` no PATH, mas tem o PostgreSQL 17 em `C:\Program Files\PostgreSQL\17`.
- **Trade-off**: Sem Docker Compose, cada pessoa instala o PostgreSQL. O pg_cron (RF15, opcional) não roda no Windows e exigiria Linux ou Docker.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-003
- **Decision**: O ponto de entrada real é `python -m projeto_a <comando>`, com os comandos `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste`, `figuras` e `all`. O `Makefile` é um invólucro fino: cada alvo só chama `uv run python -m projeto_a <comando>`, e `make all` cumpre o RNF01 em Linux, macOS e CI.
- **Reason**: O PRD pede `make all`, mas esta máquina Windows não tem `make`.
- **Trade-off**: Dois pontos de entrada. O Makefile não tem lógica própria, então não diverge da CLI.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-004
- **Decision**: O calendário de cortes vive num único lugar (`src/projeto_a/cortes.py`) e é gravado na tabela `cortes`. Os cortes são fins de mês numa grade semestral. Uma janela de k meses vai de `fim_do_mes(corte − k meses)`, exclusive, até o corte, inclusive. O histórico tem 12 meses e o alvo cobre `(corte, fim_do_mes(corte + 6 meses)]`.

  | Corte | Papel | Histórico (exclusive, inclusive] | Alvo (exclusive, inclusive] |
  | --- | --- | --- | --- |
  | 2024-05-31 | treino | (2023-05-31, 2024-05-31] | (2024-05-31, 2024-11-30] |
  | 2024-11-30 | treino | (2023-11-30, 2024-11-30] | (2024-11-30, 2025-05-31] |
  | 2025-05-31 | treino | (2024-05-31, 2025-05-31] | (2025-05-31, 2025-11-30] |
  | 2025-11-30 | validação | (2024-11-30, 2025-11-30] | (2025-11-30, 2026-05-31] |
  | 2026-05-31 | teste | (2025-05-31, 2026-05-31] | (2026-05-31, 2026-11-30] |

- **Reason**: O PRD fixa o corte de teste em 31/05/2026 e exige que os alvos do treino terminem até o corte de validação e que o alvo da validação termine no corte de teste. Aritmética de mês do PostgreSQL erra fins de mês (`2024-11-30 + 6 meses = 2025-05-30`), então as datas são calculadas em Python e passadas prontas ao SQL.
- **Trade-off**: Se a base de operações não chegar a 30/11/2026, todos os cortes recuam um mês (premissa do PRD). A mudança é feita numa constante.
- **Scope**: features 02, 03, 05
- **Date**: 2026-12-20
- **Status**: active

### AD-005
- **Decision**: Compra do investidor é `Tipo da Operacao = 'C'`. `V` é a venda antecipada do investidor (recompra pelo Tesouro), `R` é retirada e `D` é depósito. O código fica numa constante (`CODIGO_COMPRA = "C"`) e a carga confere essa escolha a cada execução com o teste de preço do mesmo dia (feature 01, QUA-01).
- **Reason**: Os metadados descrevem as operações do ponto de vista do Tesouro ("venda, quando o título é vendido para o investidor"), o que faria de `V` a compra. Os dados dizem o contrário. Numa leitura de 2,2 milhões de linhas do arquivo de 2023, havia 3.045 pares (data, título, vencimento) fora do Tesouro Selic com operações `C` e `V`. Em 3.003 deles (98,6%) o preço unitário médio de `C` era maior, e o investidor compra pelo preço mais alto (a taxa de compra é menor que a de venda). Valores de `C` logo abaixo de quantias redondas (R$ 49.982,94; R$ 14.997,83; R$ 4.986,94) reforçam a leitura.
- **Trade-off**: Contraria a leitura literal dos metadados. O README precisa explicar a escolha e mostrar o resultado da checagem.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-006
- **Decision**: Regras contra vazamento:
  1. Toda variável de comportamento usa só operações com `data_operacao ≤ corte`.
  2. Do cadastro, o modelo usa UF, profissão e a data de adesão filtrada por `data_adesao ≤ corte`. A data de adesão serve para contar instituições e medir o tempo de casa.
  3. Situação da conta, "operou 12 meses", idade, gênero, estado civil, cidade e país nunca entram no modelo. Gênero, idade e região servem só à auditoria.
  4. A classe da entidade (pessoa física, pessoa jurídica ou instituição de caridade) é um atributo fixo, calculado uma vez com o cadastro inteiro.
  5. Um teste automatizado de invariância por truncamento roda no CI.
- **Reason**: RNF03 e a tabela de riscos do PRD. O cadastro é uma foto do dia da extração; segundo os metadados, "Investidores Ativos" são os que "atualmente possuem investimentos".
- **Trade-off**: Usar a data de adesão vai além do "só UF e profissão" do PRD (premissa a confirmar na feature 02). O motivo: com operações só a partir de 2023, o "tempo desde a primeira compra" fica censurado e muda de escala entre os cortes.
- **Scope**: features 02, 03, 05
- **Date**: 2026-12-20
- **Status**: active

### AD-007
- **Decision**: A amostra é definida por `bucket(codigo) = int(md5("projeto-a:" + codigo).hexdigest()[:8], 16) % 10000`. Um código entra quando `bucket < 100 × pct`, com `pct = 10` por padrão. A função SQL equivalente tem teste de paridade com a função Python. Modelagem e análises usam só códigos da amostra que existem no cadastro e são pessoas físicas, isto é, sem linha com adesão em 1900 (pessoa jurídica, segundo os metadados) e sem gênero `N` (instituição de caridade, segundo os metadados).
- **Reason**: RF02 do PRD. O `md5` é estável entre versões e máquinas, ao contrário do `hashtext` do PostgreSQL. Com limiar sobre o mesmo bucket, a amostra de 10% fica contida na de 20%.
- **Trade-off**: Códigos sem cadastro ficam fora do modelo; a feature 02 publica a taxa de abandono deles para medir o viés.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-008
- **Decision**: O repositório nasce privado e só fica público na etapa 4. Nenhum dado em nível de investidor, arquivo bruto ou modelo treinado entra no git; `reports/` guarda só agregados, e grupos com menos de 100 investidores têm as métricas suprimidas. Os fixtures de teste são sintéticos, gerados por código. O README traz o aviso da ODbL (seção 4.3), e os scripts públicos cumprem a seção 4.6(b), que aceita oferecer "the method of making the alterations" em vez da base derivada.
- **Reason**: Privacidade e licença do PRD. O texto da ODbL foi conferido em 2026-12-20, e o PRD prevê o repositório público na etapa 4.
- **Trade-off**: Quem clonar baixa cerca de 1,7 GB de ZIPs. A visibilidade precisa ser confirmada pelo usuário: no projeto-b ele escolheu público desde o início.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-009
- **Decision**: As funções de avaliação são escritas do zero em `src/projeto_a/estatistica.py` e `src/projeto_a/avaliacao.py`, com as interfaces especificadas no design do projeto-a-reclamacoes: `two_proportion_test`, `paired_bootstrap`, `capture_at_k`, `calibration_table`, `needs_recalibration`, `recalibrar` e `group_audit`.
- **Reason**: O script `projeto_a_reclamacoes.py`, ponto de partida no PRD, não existe. Não está nesta máquina, e o repositório `m-marqx/projeto-a-reclamacoes` só tem specs, no branch `docs/specs-projeto-a`.
- **Trade-off**: Mais código na etapa 3, coberto por testes unitários com casos conhecidos.
- **Scope**: features 02, 03
- **Date**: 2026-12-20
- **Status**: active

## Handoff

- **Feature**: `.specs/features/01-dados-amostra` (primeira a executar)
- **Phase / Task**: Especificação concluída para as features 01 a 05, tudo em Draft: spec, design e tasks das features 01 a 03; spec e tasks da 04; só spec da 05. Nenhuma task executada.
- **Completed**: none
- **In-progress** (file:line): none
- **Next step**: O usuário revisa as specs e aprova (ou corrige) as premissas marcadas com `Confirmed? = n`, a começar por AD-005, AD-006, AD-008 e as quatro questões em aberto do PRD. Depois, executar `01-dados-amostra/tasks.md` a partir da T1 com a skill tlc-spec-driven (janela de execução a partir de 2026-12-27).
- **Blockers**: Nenhum. Pendências: (1) a cobertura da base de operações até 2026-11-30 não foi conferida; a carga confere (QUA-02). (2) APIs da feature 03 conferidas rodando scikit-learn 1.10.0 e lifelines 0.30.3 em 2026-12-21: `categorical_features="from_dtype"` é o padrão do boosting, que recusa categórica com mais de 255 valores (daí o `RareGrouper`); `shuffle` e `random_state` do `TargetEncoder` estão obsoletos; os valores de referência do log-rank e do IC do Kaplan-Meier na spec 02 saíram dessa execução.
- **Uncommitted files**: none
- **Branch**: main
