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
- **Status**: active, exceto onde o banco local roda (PostgreSQL nativo, sem Docker), substituído por AD-012

### AD-003
- **Decision**: O ponto de entrada real é `python -m projeto_a <comando>`, com os comandos `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste`, `figuras` e `all`. O `Makefile` é um invólucro fino: cada alvo só chama `uv run python -m projeto_a <comando>`, e `make all` cumpre o RNF01 em Linux, macOS e CI.
- **Reason**: O PRD pede `make all`, mas esta máquina Windows não tem `make`.
- **Trade-off**: Dois pontos de entrada. O Makefile não tem lógica própria, então não diverge da CLI.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active
- **Nota (2026-12-24)**: a feature 05 acrescentou os comandos `sensibilidade` e `atualizar`, com alvos no `Makefile`. Os dois ficam fora de `all`, que continua com as sete etapas.

### AD-004
- **Decision**: O calendário de cortes vive num único lugar (`src/projeto_a/cortes.py`) e é gravado na tabela `cortes`. Os cortes são fins de mês numa grade semestral. Uma janela de k meses vai de `fim_do_mes(corte − k meses)`, exclusive, até o corte, inclusive. O histórico tem 12 meses e o alvo cobre `(corte, fim_do_mes(corte + 6 meses)]`.

  | Corte | Papel | Histórico (exclusive, inclusive] | Alvo (exclusive, inclusive] |
  | --- | --- | --- | --- |
  | 2023-12-31 | treino | (2022-12-31, 2023-12-31] | (2023-12-31, 2024-06-30] |
  | 2024-06-30 | treino | (2023-06-30, 2024-06-30] | (2024-06-30, 2024-12-31] |
  | 2024-12-31 | treino | (2023-12-31, 2024-12-31] | (2024-12-31, 2025-06-30] |
  | 2025-06-30 | validação | (2024-06-30, 2025-06-30] | (2025-06-30, 2025-12-31] |
  | 2025-12-31 | teste | (2024-12-31, 2025-12-31] | (2025-12-31, 2026-06-30] |

- **Revisão (2026-12-23)**: O corte de teste passou de 2026-05-31 para 2025-12-31, por decisão do usuário. O arquivo de operações de 2026 não tem nenhuma linha em julho, e o mês estava dentro do alvo do teste: quem só comprou nele contava como abandono. Os cortes anteriores iam de 2024-05-31 a 2026-05-31, com m = 17; a primeira avaliação usa esse calendário e continua em `reports/teste_registro.json`. A QUA-02 passou a parar a carga quando falta um mês inteiro entre o início do histórico e o fim do alvo de teste.
- **Limite da revisão**: Cinco dos seis meses do novo alvo de teste, de janeiro a maio de 2026, faziam parte do alvo da validação antiga, já usado para escolher e calibrar o modelo da primeira avaliação. O sexto, junho de 2026, estava no alvo do primeiro teste. Nenhum mês do novo teste é inédito, e o README precisa dizer isso e citar as duas avaliações.
- **Reason**: O PRD fixava o corte de teste em 31/05/2026 e exige que os alvos do treino terminem até o corte de validação e que o alvo da validação termine no corte de teste. Aritmética de mês do PostgreSQL erra fins de mês (`2024-11-30 + 6 meses = 2025-05-30`), então as datas são calculadas em Python e passadas prontas ao SQL.
- **Trade-off**: Se a base de operações não chegar ao fim do alvo de teste, o recuo de um mês muda `CORTE_TESTE` e todas as datas derivadas, inclusive teste principal por canal, entrada/censura do Kaplan-Meier e estabilidade. O histórico de vencimentos usa o maior m entre 12 e 17 coberto em todos os cortes: com início em 2023-01-01, m = 12 no padrão, o mínimo aceito. Um corte de teste em 2025-11-30 ou antes não tem histórico suficiente. O mesmo m vale para todos os cortes; sem 12 meses completos, a construção para antes de escrever. O início de cobertura vem dos anos completos carregados, não da primeira operação observada na amostra. A carga registra também `fim_cobertura`, a data máxima validada em QUA-02. Revalidar ambos os limites antes de cada construção. Mesmo uma carga aprovada para um corte pode não cobrir o alvo do corte seguinte.
- **Scope**: features 01, 02, 03, 05
- **Date**: 2026-12-20, revista em 2026-12-23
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
  4. A classe da entidade (pessoa física ou pessoa jurídica, AD-013) é um atributo fixo, calculado uma vez com o cadastro inteiro.
  5. Um teste automatizado de invariância por truncamento roda no CI.
- **Reason**: RNF03 e a tabela de riscos do PRD. O cadastro é uma foto do dia da extração; segundo os metadados, "Investidores Ativos" são os que "atualmente possuem investimentos".
- **Trade-off**: Usar a data de adesão vai além do "só UF e profissão" do PRD (premissa a confirmar na feature 02). O motivo: com operações só a partir de 2023, o "tempo desde a primeira compra" fica censurado e muda de escala entre os cortes.
- **Scope**: features 02, 03, 05
- **Date**: 2026-12-20
- **Status**: active

### AD-007
- **Decision**: A amostra é definida por `bucket(codigo) = int(md5("projeto-a:" + codigo).hexdigest()[:8], 16) % 10000`. Um código entra quando `bucket < 100 × pct`, com `pct = 10` por padrão. A função SQL equivalente tem teste de paridade com a função Python. Modelagem e análises usam só códigos da amostra que existem no cadastro e são pessoas físicas, conforme AD-013.
- **Reason**: RF02 do PRD. O `md5` é estável entre versões e máquinas, ao contrário do `hashtext` do PostgreSQL. Com limiar sobre o mesmo bucket, a amostra de 10% fica contida na de 20%.
- **Trade-off**: Códigos sem cadastro ficam fora do modelo. A feature 02 informa a taxa por corte elegível conforme AD-008. No teste, esse agregado só é divulgado na avaliação registrada.
- **Scope**: todas as features
- **Date**: 2026-12-20
- **Status**: active

### AD-008
- **Decision**: O repositório nasce privado e só fica público na etapa 4. Nenhum dado em nível de investidor, arquivo bruto ou modelo treinado entra no git; `reports/` guarda só agregados, e grupos com menos de 100 investidores têm as métricas suprimidas. Os fixtures de teste são sintéticos, gerados por código. O README traz o aviso da ODbL (seção 4.3), e os scripts públicos cumprem a seção 4.6(b), que aceita oferecer "the method of making the alterations" em vez da base derivada.
- **Aplicação** — Contar códigos distintos no grupo final após qualquer união de categorias. Abaixo de 100, omitir métricas do grupo em CSVs, figuras, notebooks, README, logs e Handoff. Não reconstruir resultados suprimidos; a regra contra o recálculo por subtração está em AD-014. Contagens de cobertura independentes do alvo podem aparecer onde previstas. A auditoria mantém a regra mais estrita de exibir apenas identificação e indicador de supressão. Omitir comparações por canal com alguma taxa suprimida. Recontar `outros` antes do Kaplan-Meier e restringir o log-rank aos grupos elegíveis. Exemplos sintéticos de funções puras continuam válidos.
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

### AD-010
- **Decision** — A carga reconcilia as origens e registra manifesto efetivo, pct, sal, início e fim da cobertura e `versao_carga`. A base copia essa proveniência e acrescenta cortes, janelas, FEATURES, código de compra e `versao_base`. Cada etapa valida os insumos antes de invalidar seus metadados e só os publica no sucesso. O treino preserva as versões efetivas e acrescenta `versao_modelagem`, configurações, sementes e calibradores dos três modelos, escolhido e concorrente em `models/manifest_modelos.json`. O registro guarda o contexto e referências numéricas separadas (`atol=1e-4`, `rtol=0`). Alterações nos dados, inclusive só no teste, ou em qualquer modelo avaliado exigem nova entrada explícita.

  | Versão | Arquivos de cálculo incluídos | Primeira etapa a refazer |
  | --- | --- | --- |
  | `versao_carga` | `config.py`, `amostra.py`, `db.py`, `carga.py`, `qualidade.py`, SQL `0xx` | `carregar` |
  | `versao_base` | `cortes.py`, `variaveis.py`, SQL `100` a `140` | `variaveis` |
  | `versao_modelagem` | `modelos.py`, `avaliacao.py`, `treino.py`, `avaliacao_teste.py` | `treinar` |

  `versoes.py` calcula para cada etapa o sha256 do conjunto acima mais `versoes.py`, `privacidade.py`, `.python-version` e `uv.lock`. Usar módulos de `src/projeto_a/` e arquivos de `sql/` com caminho relativo em ordem, separadores de caminho `/`, UTF-8 e quebras LF. Codificar a lista de pares (caminho, sha256 do conteúdo normalizado) em JSON canônico. CLI, figuras, testes, configuração de pytest, notebooks e documentação ficam fora. Os parâmetros efetivos entram no contexto pelos valores. Capturar a versão no início da etapa e conferir no fim. Comparar as versões persistidas com as locais na ordem da tabela antes de consumir cada produto. Se faltar ou divergir alguma, exigir reconstrução a partir da primeira afetada, mesmo com `--nova-avaliacao`.
- **Reason**: Corrige a revisão de 2026-12-21: métricas iguais não identificam os dados nem todos os modelos de uma avaliação. O manifest bruto pode ser atualizado antes da carga e não prova o conteúdo do banco.
- **Trade-off**: Manifest dos modelos local e metadados agregados adicionais no banco/registro; uma carga ou construção parcial deve ser refeita antes de continuar. Commits só de documentação não mudam a identidade, mas ficam registrados como informação da execução.
- **Scope**: features 01 a 05
- **Date**: 2026-12-21
- **Status**: active

### AD-011
- **Decision**: Cada feature é executada com o nível de esforço do modelo (`effort`) abaixo. Os níveis valem para o Claude Opus 5.6.

  | Feature | Esforço | Exceções por tarefa |
  | --- | --- | --- |
  | 01-dados-amostra | `medium` | `high` em T6, T9 e T12 |
  | 02-variaveis-hipoteses | `high` | `medium` em T1–T3 e T13–T14 |
  | 03-modelos-avaliacao | `high` | `medium` em T1–T4; testar `xhigh` só na T9 |
  | 04-readme-publicacao | `medium` | `high` em T2–T3; `low` na T7 |
  | 05-opcionais | `high` no design e nas tasks | Na implementação: `high` na carga mensal e na sensibilidade, `medium` na API |

- **Reason**: A documentação do Opus 5.6 manda começar em `medium` e subir quando o ganho de qualidade compensa o custo. O nível sobe só onde um erro sutil passaria por um teste ingênuo: vazamento, fronteiras de janela, identidade das versões, promoção atômica e o registro do teste único. A T9 da feature 03 protege esse registro, e expor o resultado do teste antes da hora não tem volta.
- **Trade-off**: Os níveis são um julgamento a partir das tarefas, sem comparação medida. Se o Verifier continuar achando lacunas, subir um nível. Trocar de nível no meio da conversa pode invalidar o cache do prompt, então a troca fica para a mudança de fase. Outro modelo exige rever a tabela.
- **Scope**: features 01 a 05
- **Date**: 2026-12-22
- **Status**: active

### AD-012
- **Decision**: Nesta máquina, o banco local do projeto roda no contêiner Docker `projeto-a-db` (imagem `postgres:17`), publicado só em `127.0.0.1:5434`, com os dados no volume nomeado `projeto-a-pgdata`, `--shm-size 1g` e `--restart unless-stopped`. Substitui em AD-002 apenas o trecho que punha o banco local no PostgreSQL 17 nativo, sem Docker. O resto de AD-002 continua valendo: `DATABASE_URL` é o único acesso ao banco, o código não sabe que existe um contêiner e o CI segue com o serviço `postgres:17`. O repositório não ganha arquivo Compose; quem clonar usa qualquer PostgreSQL 16 ou mais recente.
- **Reason**: O usuário pediu o Docker em 2026-12-22. A máquina tem Docker, ao contrário do que AD-002 registrava, e o contêiner usa a mesma versão principal do CI, separado do PostgreSQL nativo (porta 5432) e dos bancos de outros projetos.
- **Trade-off**: Os dados ficam no disco virtual do Docker, em `C:`, que cresce com a carga e não encolhe sozinho. Conferir o espaço livre em `C:` antes da carga real. O `psql` é usado por `docker exec projeto-a-db psql`.
- **Scope**: todas as features
- **Date**: 2026-12-22
- **Status**: active

### AD-013
- **Decision**: Um código é pessoa jurídica (`pj`) só se alguma linha dele no cadastro tem, juntas, adesão em 1900, gênero `N` e profissão "Não se aplica". Todos os outros são pessoa física (`pf`), e a classe `caridade` deixa de existir. Em `investidores`, a adesão em 1900 vira `NULL`: é data não informada. Substitui a leitura dos metadados em AD-006 (item 4) e AD-007, que excluía todo código com adesão em 1900 ou gênero `N`.
- **Reason**: Decisão do usuário em 2026-12-22, depois da carga real. Na amostra de 10%, 24.539 códigos com gênero `N` sem 1900 têm profissão e adesão em 2025 ou 2026 (74% estudantes), e cerca de 63 mil códigos com 1900 têm gênero M ou F, profissão e, quase todos, outra adesão com data real. Os dois grupos parecem pessoas com um campo não informado. Nas linhas de 1900, gênero `N` e "Não se aplica" aparecem sempre juntos. A regra antiga tirava da população 2,5% dos códigos com operações.
- **Trade-off**: Empresas e instituições de caridade ficam na mesma classe, porque os dados não as separam. Quase todos os códigos `pj` têm idade preenchida, o que não se explica. Uma instituição com data não informada não conta em `n_instituicoes` nem no tempo de casa, porque não se sabe se veio antes do corte.
- **Scope**: features 01, 02, 03, 05
- **Date**: 2026-12-22
- **Status**: active

### AD-014
- **Decision**: Um relatório não pode permitir recalcular por subtração a taxa de um grupo pequeno. O *resto* é o número de investidores do total publicado cuja taxa não é publicada: grupos suprimidos, `misto` e pessoas sem valor na dimensão. A regra vale quando o resto tem de 1 a 99 investidores.
  1. `auditoria.csv`, por dimensão: `positivos` fica vazio em todos os grupos e as taxas saem com 3 casas. Antes de publicar, o código refaz o ataque: calcula o intervalo de positivos do resto, o de selecionados no top 20% e o da soma das probabilidades previstas que os valores arredondados e os totais do corte permitem. Se um deles não vai de 0 ao tamanho do resto, usa 2 casas; se ainda não vai, deixa as taxas vazias. `diferenca` vem dos valores arredondados e `relevante`, dos exatos.
  2. `hipotese_canal.csv`, por corte de treino: as taxas dos dois canais e as estatísticas de comparação do corte ficam vazias, com as duas marcas de supressão. As contagens ficam.
- **Reason**: Decisão do usuário em 2026-12-23, que no mesmo dia incluiu os selecionados e a probabilidade média prevista, publicada para o corte inteiro em `calibracao.csv`. Com o total de abandonos publicado em `populacao_cortes.csv` e as taxas dos outros grupos, sobrava a taxa do grupo suprimido. Uma condição fixa, como 0,0005 × n ≥ resto, não basta: se os arredondamentos vão todos para o mesmo lado, o intervalo possível pode começar no tamanho do resto e revelar o grupo inteiro.
- **Trade-off**: Menos casas, ou nenhuma taxa, na dimensão atingida. No corte de teste a região `Ignorada` tem menos de 100 investidores, então a auditoria por região sai arredondada. No canal nada muda com a amostra de 10%: o menor `misto` dos treinos passa de 700. A verificação cobre os positivos, os selecionados e a probabilidade média do resto, cada um com a sua coluna. Em 1.500 simulações com 250 mil investidores, cinco grupos (55%, 17%, 15%, 9% e 4%) e resto sorteado de 1 a 99, a conta da probabilidade elevou de 5,4% para 7,1% as dimensões que saem com 2 casas. O cruzamento das taxas com o recall e com `captura.csv` fica fora dela. Em 299 simulações com dados sintéticos, 250 mil investidores e um resto pequeno, ele estreitou o intervalo de positivos em 1, o de selecionados em 1 e o de positivos dentro do top 20% em 5. Com 80 mil investidores, este último estreitou em quase metade. O que o PR-AUC revela não foi analisado. Em `calibracao.csv`, um único decil suprimido sai por subtração da linha `todos`, mas só se o corte de teste tem menos de 1.000 investidores. Não há regra para esses casos. O tamanho de um único grupo suprimido também sai por subtração dos `n` publicados, e um exemplo dos testes da auditoria usa um tamanho real. O usuário aceitou isso em 2026-12-23: é uma contagem, sem taxa.
- **Scope**: features 02, 03
- **Date**: 2026-12-23
- **Status**: active

### AD-015
- **Decision**: Depois da avaliação registrada, código novo não altera os arquivos de cálculo da tabela de AD-010, `versoes.py`, `privacidade.py`, `uv.lock` nem `.python-version`. Ele importa o que existe. SQL novo usa prefixos fora de `0xx` e de `100` a `140`. Uma dependência nova que o pipeline não usa entra num projeto `uv` próprio, com seu `uv.lock`. Antes de cada commit, conferir que as três versões ainda são as da última entrada de `reports/teste_registro.json`.
- **Reason**: Qualquer mudança nesses arquivos invalida a carga, a base ou os modelos, e reproduzir o teste passaria a exigir `--nova-avaliacao`. O FastAPI da feature 05 é o primeiro caso.
- **Trade-off**: Uso de duas funções privadas de `treino.py`, de uma troca temporária de constante em `carga.py` e de um segundo projeto no CI. Uma correção real nesses arquivos continua possível, com nova avaliação registrada e citada no README.
- **Scope**: feature 05 e extensões posteriores
- **Date**: 2026-12-23
- **Status**: active desde 2026-12-24, com a aprovação do design 05

## Primeira revisão das specs — 2026-12-21

Os nove achados foram incorporados às specs, designs e tarefas correspondentes, a pedido do usuário. Os casos abaixo são critérios para a implementação futura; ainda não existe código do pipeline para executá-los. As datas e os valores de m seguem o primeiro calendário; o atual está em AD-004.

1. **Valores negativos** — logística usa `signed_log1p` nos cinco valores monetários e `log1p` só em contagens/dias; testes incluem −2, −1, 0, positivos e ausência (feature 03, MOD-01/T5).
2. **Identidade da avaliação** — proveniência efetiva, amostra, calendário, versão e os três modelos; métricas com tolerância separada, registro anterior preservado na reprodução (AD-010; feature 03, AVA-01/T9).
3. **Cobertura histórica após recuo** — J_m comum, 17 meses no padrão e 16 no recuo; falta de J_12 impede construção (feature 02, COR-03/T1/T4/T8).
4. **Datas das hipóteses** — corte principal, entrada e censura derivam de `CORTES`; teste integrado com calendário recuado ignora eventos posteriores à censura (feature 02, HIP-03/HIP-04/T12).
5. **Atualização de mesmo tamanho** — download verifica versão e conteúdo local contra o manifest anterior; metadados novos só acompanham bytes verificados (feature 01, ING-02/ING-04/T6).
6. **Grade de boosting** — parâmetros recebidos são passados explicitamente e os quatro pares são conferidos por `get_params` (feature 03, MOD-01/T5).
7. **Título desconhecido** — QUA-04 na staging, antes do `DELETE`/`INSERT`, usando a mesma função SQL da tipagem e preservando `NOT NULL` (feature 01, QUA-04/T9/T11).
8. **Sensibilidade do alvo** — na mesma população e corte, alvos e taxas satisfazem 3m ≥ 6m ≥ 12m; compra no mês 9 produz `(1, 1, 0)` (feature 05, OPC-01/OPC-03).
9. **Teste de vazamento no treino** — inspeção das linhas de ajuste e mutação dos alvos de validação, separando modelos-base de escolha/calibrador (feature 03, MOD-01/T6).

## Segunda revisão das specs — 2026-12-21

Os 13 achados foram tratados nos critérios abaixo. São verificações previstas para o pipeline futuro. As datas seguem o primeiro calendário; o atual está em AD-004.

| Achado | Correção e verificação |
| --- | --- |
| 1. Cobertura do alvo | 01 QUA-02 e 02 COR-03/T4 guardam o limite final e impedem avançar de abril para maio sem novembro completo. |
| 2. Origens obsoletas | 01 ING-08/T12 compara o lote substituto com uma carga limpa, inclusive após interrupção. |
| 3. Versões reais | AD-010, 01 T12, 02 T10 e 03 T8–T9 verificam a versão na origem e antes do consumo. |
| 4. Saídas misturadas | 04 EXE-01/T2–T3 isolam a execução e protegem as saídas publicadas. O registro de AVA-01 é durável e separado. |
| 5. Grupos pequenos | AD-008, 01 T11, 02 T5/T12, 03 T3/T10 e 04 T1/T5 cobrem supressão e os limites de 99 e 100. |
| 6. Exposição do alvo | 02 ALV-03/T5/T13–T14 e 03 AVA-01/T10 reservam os agregados do teste à avaliação registrada. |
| 7. Recência vencedora | 03 MOD-03/AVA-03 e 04 DOC-01 identificam o concorrente na validação e fixam três pares distintos. |
| 8. Composição | 02 VAR-01/T7 usa apenas parcelas positivas nas participações e preserva os totais líquidos. |
| 9. Calibração | 03 MOD-04/T10 e 04 DOC-04 registram o desvio do teste sem ajustar nele. |
| 10. Categorias raras | 03 MOD-01/T4/T6 conta códigos distintos por categoria apenas nos treinos elegíveis. |
| 11. Ordem dos artefatos | 02 T13 antecede os notebooks da T14. 04 T4 gera os artefatos reais antes do README, clone e publicação. |
| 12. Atualização mensal | 05 OPC-05/06 distingue cache e lote aplicado, retoma falhas e cobre a virada de ano. |
| 13. Sensibilidade | 05 OPC-01 a OPC-04 registra a sobreposição descritiva e confronta seis referências pré-calibração. |

Os dois cabeçalhos foram conferidos nos ZIPs de 2026 e transcritos no design 01. A T7 usa as quatro referências de bucket. A duração da carga fica fora do CSV determinístico. O teste de ponta a ponta da 04 exige manifesto sintético e verifica os hashes.

## Handoff

- **Feature**: `.specs/features/05-opcionais`, T1 a T14 feitas, com o CI verde. Faltam unir o pull request 7 (https://github.com/m-marqx/projeto-a-tesouro-direto/pull/7) e a T7 da feature 04 (publicação).
- **Phase / Task** — Features 01 (T1 a T13), 02 (T1 a T14) e 03 (T1 a T12) feitas, com a carga, a base, os modelos e a avaliação reais a 10% (banco local no contêiner de AD-012). Feature 04: T1 a T6 feitas, T7 aberta. Feature 05: T1 a T14 feitas em 2026-12-24.
- **Completed** — Feature 01: download com retomada, carga, amostra, limpeza, checagens, CLI e CI. Feature 02: calendário de cortes, população e alvo, 21 variáveis, auditoria, teste de vazamento, teste por canal, Kaplan-Meier e dois notebooks que leem só os CSVs. Feature 03: três modelos, escolha e recalibração na validação, avaliação do teste com registro (duas entradas), captura, calibração, estabilidade, importância, auditoria e o notebook `03_resultados.ipynb`. Verificador independente em `validation.md`. Feature 04: cinco figuras só a partir dos CSVs, comando `all` com publicação em conjunto e recuperação após queda, teste ponta a ponta no CI, README, licença MIT e reprodução num clone novo. Feature 05: comandos `sensibilidade` e `atualizar`, tabela `mensal.risco_atual`, agenda opcional do pg_cron, API local de risco em `api/` e as seções do README sobre eles.
- **Carga real (2026-12-22)**:
  - 14 ZIPs, 1,68 GB; o download levou 28 minutos e o portal cortou 3 arquivos, retomados sem perda.
  - `carregar --pct 10` levou 253 s, e 351 s na repetição (meta: 20 minutos). Manifesto, relatório e conteúdo das tabelas saíram idênticos nas duas.
  - QUA-01 aprovada: `C` tem o maior preço em 98,07% de 20.155 pares. QUA-02 aprovada: cobertura de 2023-01-01 a 2026-11-30. QUA-04 aprovada: nenhum título desconhecido.
  - Ligação com o cadastro: 97,16% de 613.184 códigos com operações; entre 96,5% e 96,7% dos compradores de cada histórico.
  - Nenhuma linha com data, número ou domínio inválido, e nenhum código de investidor vazio nos 14 arquivos. O preço do Tesouro Selic vem zerado em todas as operações (QUA-05): usar o valor da operação.
  - Classe refeita com AD-013 e carga repetida em 2026-12-22: `pf` 3.674.489 e `pj` 12.418 códigos. No relatório, só as contagens por classe mudaram.
- **Features 02 e 03, segunda avaliação (2026-12-23, corte 2025-12-31; situação atual)**, valores de `reports/`:
  - População por corte: 165.972, 178.491 e 214.759 (treino), 230.898 (validação) e 228.457 (teste). Abandono: 64,44%, 60,77%, 64,81%, 64,79% e 58,80%.
  - Canal, corte principal (2024-12-31): homebroker 65,51% e site 44,00%; diferença de 21,50 p.p., IC de 95% [20,31; 22,69], h 0,44.
  - Escolhido e concorrente da recência: `logistica`, sem recalibração. PR-AUC na validação: 0,8751, contra 0,8336 da `recencia` e 0,8777 do melhor, `hgb_31_0.05`.
  - Teste: PR-AUC de 0,8309 na `logistica` contra 0,7642 na `recencia`; diferença de 0,0667, IC de 95% [0,0647; 0,0688]. Captura com 10% dos contatos: 15,49% contra 14,25%.
  - Calibração: agora o modelo superestima o abandono. Prevê 62,0% no teste inteiro e o observado é 58,8%. Auditoria: 7 dos 13 grupos publicados são relevantes.
  - Os meses do alvo do teste já tinham sido usados na primeira avaliação. O teste não é inédito, e as duas avaliações não se comparam direto.
- **Feature 02, execução real (2026-12-23, amostra de 10%; primeira avaliação, corte 2026-05-31; histórico)**:
  - Tempos: `carregar` 295 s, `variaveis` 62 s e `hipoteses` 37 s. O relatório de qualidade saiu idêntico ao da carga anterior.
  - `base_modelo` tem 1.087.068 linhas. População por corte: 175.668, 191.915, 230.190 (treino), 239.654 (validação) e 249.641 (teste, alvo pendente).
  - Taxa de abandono: 62,90%, 59,74% e 65,79% nos treinos; 61,35% na validação. Entre os compradores sem cadastro: 50,17%, 45,70%, 51,73% e 47,88%.
  - Canal, corte principal (2025-05-31): homebroker 66,29% e site 51,93%; diferença de 14,36 p.p., IC de 95% [13,26; 15,46], h 0,29. O sentido é o mesmo nos outros dois treinos (21,32 e 19,52 p.p.).
  - Kaplan-Meier: 103.971 novos investidores em 5 grupos. Sem nova compra em 180 dias: Selic 47,4%, vários títulos 47,3%, IPCA+ 55,4%, prefixado 63,8% e NTN-B1 77,4%. Log-rank 4.061,7 com 4 graus de liberdade; o p fica abaixo do menor número representável e sai como 0,0.
  - Nenhum grupo suprimido nos dados reais: o menor grupo de canal tem 797 investidores (`misto`, 2024-05-31), e os três grupos de cada corte somam a população.
  - Os sete nomes de título aparecem em todos os anos de 2023 a 2026: não há renomeação que afete `n_tipos_titulo_12m` ou `valor_a_vencer_6m`.
- **Feature 03, escolha do modelo (2026-12-23, registrada antes de consultar o teste; primeira avaliação, corte 2026-05-31; histórico)**:
  - `treinar` rodou uma vez na base real, em 38 s, com pico de 2,1 GB de memória.
  - Escolhido: `logistica`. Concorrente da recência: `logistica`. O escolhido foi recalibrado na validação.
  - PR-AUC na validação: `logistica` 0,8635, `recencia` 0,8178 e o melhor, `hgb_15_0.05`, 0,8675. A diferença de 0,0040 para o melhor está dentro da tolerância de 0,005, e a regra fica com o mais simples.
  - Impressão do contexto: `4a7a0d60238a46bfd51ace06a2d309d3bbe82c505660f185296049388c9048f1`. A do registro do teste precisa ser igual.
- **Feature 03, avaliação do teste (2026-12-23; primeira avaliação, corte 2026-05-31; histórico)**:
  - Tempo de 256 s e pico de 0,8 GB. O registro tem uma entrada completa, com a mesma impressão gravada acima. Nenhum modelo, parâmetro ou limite mudou depois.
  - Resultado principal: PR-AUC de 0,8689 na `logistica` contra 0,8149 na `recencia`; diferença de 0,0540, IC de 95% [0,0524; 0,0557]. A taxa de abandono do teste é 65,03%, e a dos sem cadastro, 53,40%.
  - ROC-AUC 0,8101 contra 0,7437; Brier 0,1634 contra 0,1882. Os IC das duas diferenças excluem zero.
  - Captura com 10% dos contatos: 14,36% (lift 1,44, teto 15,38%) contra 13,21% da recência. Com 20%: 28,10% (lift 1,41, teto 30,75%) contra 26,33%.
  - `hgb_15_0.05` ficou 0,0036 de PR-AUC acima da `logistica` no teste, IC [0,0030; 0,0041]. A escolha segue a regra da validação e não muda.
- **Limitações da feature 03 para o README (primeira avaliação, corte 2026-05-31; histórico; as atuais estão no README)**:
  - Calibração: o modelo subestima o abandono. Prevê 60,0% no teste inteiro e o observado é 65,0%. O desvio passa de 0,05 nos decis 2 a 6, com máximo de 0,088 no decil 3. A decisão de recalibrar usou a validação, com taxa de 61,3%. Usar a probabilidade para ordenar, não para prever o número de abandonos.
  - Auditoria: 11 dos 13 grupos publicados são relevantes. Uma parte vem do desvio geral de calibração, próximo do limite de 0,05. A captura com 20% dos contatos difere muito entre os grupos: 17,4% em F e 32,1% em M; 10,3% em ≥60 e 43,1% em <25.
  - A região `Ignorada` é suprimida. A dimensão região sai com 3 casas e sem a contagem de positivos (AD-014).
  - O teste é um só corte: o IC cobre a variação entre investidores, não entre semestres.
  - Variáveis: 19 das 21 trazem informação nestes dados. As outras duas valem 0 nas 837.427 linhas de treino e validação. `valor_a_vencer_6m` exige a compra, nos 17 meses antes do corte, de um título que vence nos 6 meses depois dele, e nenhuma compra desses cortes cai na janela: o menor intervalo entre compra e vencimento nos dados é de 696 dias. `part_outros_12m` depende de título desconhecido, e não há nenhum (QUA-04). Não é erro de cálculo. Retirar ou redefinir as duas mudaria `versao_base` e exigiria outra avaliação do teste, então elas ficam como estão.
  - Estabilidade: a vantagem de PR-AUC sobre a recência aparece nos quatro cortes comparados. O ROC-AUC caiu da validação para o teste, de 0,8213 para 0,8101 na `logistica` e de 0,7673 para 0,7437 na `recencia`.
- **Ensaio em tamanho real antes da T12 (dados inventados, schema temporário, pastas fora do repositório)**:
  - Com 597.773 linhas de treino, 239.654 de validação e 249.641 de teste: `treinar` em 30 s e 31 s, pico de 2,2 GB; `avaliar-teste` em 249 s, pico de 0,8 GB. O `validacao.csv` saiu idêntico nas duas vezes. A repetição de `avaliar-teste` (242 s) terminou sem erro e não mudou nenhum dos 13 arquivos.
  - Um segundo ensaio usou cópias das linhas reais de treino e validação num schema temporário, com a validação no papel do teste. Nenhuma linha real do teste foi lida. Serviu para passar grupos e valores reais por `avaliar-teste` antes da execução única. As cópias foram apagadas.
- **Feature 04, execução real e reprodução da primeira avaliação (2026-12-23, corte 2026-05-31; histórico)**:
  - T4: `all --sem-download` nos ZIPs da avaliação, sem `--nova-avaliacao`, em 642,0 s sem o download (meta: 1 hora). Os 13 CSVs, o registro e os modelos saíram idênticos, byte a byte, aos da feature 03. Cinco figuras, `tempos.csv` e `manifest_dados.json` versionados.
  - T6: clone de `feat/04-readme-publicacao` no commit `6868a24`, e não do `main`, que só tem a feature 01. Antes de rodar, o clone já tinha as cinco figuras e todos os relatórios citados no README, sem `data/` nem `models/`. Os ZIPs e o `manifest.json` foram copiados desta máquina; `baixar` conferiu que o portal ainda lista os mesmos 14 arquivos e os reaproveitou. O download completo não foi repetido.
  - T6: banco novo e vazio, `projeto_a_t6`, no mesmo contêiner. Comando rodado: `uv run python -m projeto_a all`, que é o que o alvo `make all` chama. O `make` em si não foi rodado, porque não existe nesta máquina.
  - T6: código 0 e 613,9 s sem o download. Impressão `4a7a0d60238a…` e contexto iguais aos do registro, que não mudou. `validacao.csv` e `metricas_teste.csv` dentro de `atol=1e-4`, `rtol=0`, com as mesmas chaves, contagens e ausências. Normalizadas as quebras de linha, todos os arquivos de `reports/` são idênticos aos versionados, menos `tempos.csv`. `modelos.joblib` também é idêntico.
  - Falta julho de 2026 no arquivo de operações da fonte, dentro do alvo do teste. São 1.730.044 linhas em junho, nenhuma em julho e 1.556.629 em agosto. O README traz isso como limitação e não estima o efeito.
  - Cópia de segurança de `models/` e `reports/` anterior à T4 em `D:\backup-projeto-a-feature04`. O banco da T6 foi apagado; a pasta do clone, `D:\projeto-a-clone-t6` (2,1 GB, com os ZIPs), ainda precisa ser apagada.
  - Verificador independente: PASS, com três lacunas Minor já corrigidas (`validation.md`). As 10 mutações que tinham sobrevivido e as três ponta a ponta morrem. Gate com 801 passed e 1 skipped.
  - O Docker travou durante essa verificação e foi reiniciado com autorização do usuário. O banco real está intacto. A causa não foi apurada.
- **Feature 04, segunda avaliação (2026-12-23, corte 2025-12-31; situação atual)**:
  - README e testes em `0d23e8a`; os três notebooks refeitos em `e8a314b`, lendo só `reports/*.csv`. CI verde em `e8a314b`.
  - T6 repetida: clone de `feat/04-readme-publicacao` em `e8a314b`, banco novo e vazio, ZIPs copiados desta máquina e reaproveitados por `baixar`. Comando `uv run python -m projeto_a all`, sem `--nova-avaliacao`; o `make` não existe nesta máquina. Código 0 e 585,6 s sem o download.
  - T6 repetida: registro intacto, com duas entradas; contexto e impressão `3afba6c77d16…` iguais aos da última. Normalizadas as quebras de linha, tudo em `reports/` é idêntico, menos `tempos.csv`. Os dois arquivos de `models/` também são idênticos.
  - Verificador independente repetido em `d4d2f3a`: PASS, com seis lacunas Minor ou cosméticas, corrigidas em `9587a4f` (`validation.md`). As correções foram conferidas pelo autor, e não pelo verificador. Gate com 807 passed e 1 skipped.
- **Feature 05, sensibilidade da janela (2026-12-24)**:
  - `sensibilidade` na base real em 67 s, com código 0. Os seis candidatos com alvos de 3, 6 e 12 meses, medidos em 230.898 investidores da validação. Abandono: 72,73%, 64,79% e 54,78%.
  - PR-AUC da `logistica` contra a `recencia`: 0,9194 e 0,8925 (3 meses), 0,8751 e 0,8336 (6 meses), 0,8140 e 0,7385 (12 meses). Análise descritiva: nenhuma decisão muda.
  - As seis linhas de 6 meses saíram iguais às de `validacao.csv` nas seis casas. O registro do teste, `models/`, `data/raw` e os outros arquivos de `reports/` mantiveram o sha256.
- **Feature 05, carga mensal (2026-12-24)**:
  - Primeira execução real de `atualizar`: código 0 em 268 s, corte de 2026-11-30, com os 14 ZIPs copiados de `data/raw` para `data/mensal` e confirmados no portal, sem download. Gravou 279.460 investidores em `mensal.risco_atual`, 27.946 por decil, com probabilidade média de 0,6524 (0,1141 no decil 1 e 0,9381 no decil 10) e a impressão `3afba6c77d16…`. O log avisou da lacuna de julho de 2026.
  - Segunda execução: código 0 em 8 s, sem nenhuma escrita (mesmo `xmin` e conteúdo em `risco_atual` e `ultimo_lote_aplicado`).
  - Antes e depois das duas: as 30 tabelas de `public` e `corte_2026_05` com a mesma contagem e o mesmo hash, e os 38 arquivos de `models/`, `reports/` e `data/raw` com o mesmo sha256, inclusive o registro do teste.
  - Disco: 53 GB livres em `C:` e 25 GB em `D:` antes; 48 GB e 24 GB depois. O banco passou de 9,1 GB para 12 GB.
  - Não conferido com dados reais: a virada para 2027 e um download de arquivo novo, que só existem nos testes com o portal falso.
  - pg_cron conferido à mão num contêiner descartável, com imagem derivada de `postgres:17` mais `postgresql-17-cron`, outra porta e dados sintéticos: `sql/900_agenda.sql` aplicado duas vezes deixou um só job em `cron.job`. Com o horário trocado para o minuto seguinte, o job terminou com `succeeded` em `cron.job_run_details`, refez as 120 linhas de `base_modelo` e não mudou `risco_atual` nem `ultimo_lote_aplicado` (mesmo `xmin` e conteúdo). O contêiner e a imagem foram apagados. O `projeto-a-db` continua sem o pg_cron.
  - Verificador independente: PASS na segunda rodada, em `8ddd868` (`validation.md`). A primeira achou uma frase errada no README e testes que faltavam, sem defeito no código: 21 de 72 mutações sobreviveram. Corrigido, e as 21 e mais cinco novas morrem. Gate com 933 passed e 1 skipped. Depois dela, `9ac0cbf` reforçou só o teste da trava ocupada, sem nova rodada do verificador. O ensaio do pg_cron e os tempos da carga real foram conferidos só pelo autor.
- **Feature 05, API de risco (2026-12-24)**:
  - Em 2026-12-24 o usuário decidiu a questão em aberto do PRD: o projeto entrega a API além do relatório.
  - `GET /risco/{codigo}` em `api/`, projeto `uv` próprio, com 18 testes num schema temporário. O `uv.lock` da raiz tem o mesmo hash de antes. O CI ganhou dois passos e ficou verde em `1ffe1ee`, no Linux: 934 passed e 1 skipped na raiz e 18 passed na API (https://github.com/m-marqx/projeto-a-tesouro-direto/actions/runs/51631156131).
  - Conferido à mão com o comando do README: escuta só em `127.0.0.1`, 200 para um código real, com os mesmos valores da tabela, 404 para um ausente e 422 para um inválido. O log do servidor não trouxe o código, por causa do `--no-access-log`. O servidor foi parado, e a porta ficou fechada.
  - Antes e depois: os mesmos sha256 em `reports/`, `models/` e `data/`, e as mesmas contagens e `xmin` nas tabelas reais.
  - Verificador independente: PASS na terceira rodada, em `741f8c0` (`validation.md`, "Fase 4"). As duas primeiras acharam só testes que faltavam: 8 de 45 mutações sobreviveram na primeira e 3 de 8 novas na segunda, e todas morrem agora. Gate com 934 passed e 1 skipped na raiz e 18 passed na API.
  - Com a suíte dividida em partes paralelas, uma execução teve uma falha em `test_avaliar_teste.py`: erro 10048 do Windows ao abrir a conexão com o banco. A repetição inteira passou. A causa não foi provada.
  - O `TestClient` avisa que o uso com `httpx` está obsoleto e sugere `httpx2`. Ficou o `httpx`, como diz o design; as versões estão fixadas em `api/uv.lock`.
- **In-progress**: nada.
- **Next step**: duas decisões do usuário. (1) Unir o pull request 7, de `feat/05-opcionais` para o `main`, aberto em 2026-12-24 com o CI verde. (2) T7 da feature 04: tornar o repositório público, com um "sim" explícito no chat. As features 02 a 04 estão no `main`, com o CI de `5d980f6` verde (https://github.com/m-marqx/projeto-a-tesouro-direto/actions/runs/51514676577). Em 2026-12-24 o usuário mandou executar a feature 05 antes da publicação: spec, design, tasks e AD-015 aprovados. Rotina mensal: rodar `atualizar` depois que o portal publicar dezembro, com o corte de 2026-12-31. Alterar `mensal.py`, `congelado.py`, `download.py` ou os SQL 300 a 399 muda a versão do código mensal, e a execução seguinte refaz o lote. Os commits citados no registro têm tags anotadas no GitHub: `avaliacao-1` (`456c001`) e `avaliacao-2` (`c213082`). Não apagar as tags. O README ainda aponta para a branch `feat/04-readme-publicacao`, então ela também fica. **Não alterar `uv.lock`, `.python-version`, `versoes.py`, `privacidade.py` nem os arquivos de cálculo da tabela de AD-010 sem necessidade.** Uma dependência nova na raiz muda `uv.lock` e com isso as três versões; por isso o FastAPI ficou no projeto `api/`, com seu próprio `uv.lock`. A base e os modelos teriam de ser refeitos, e `avaliar-teste` recusaria repetir a avaliação sem `--nova-avaliacao`. Os modelos ficam só nesta máquina, em `models/`, fora do git. Alterar `qualidade.py` obriga a refazer `carregar` e `variaveis` (cerca de 6 minutos); alterar `cortes.py`, `variaveis.py` ou os SQL 100 a 140, só `variaveis` (cerca de 1 minuto). Se o calendário mudar, refazer também `carregar`, para atualizar as janelas de `qualidade_carga.csv`. O alvo do teste só pode ser agregado na avaliação registrada.
- **Blockers / pendências**:
  1. Feature 05: nenhum item aberto; o pull request 7 espera o usuário. O contêiner de AD-012 é Linux, mas a imagem `postgres:17` não traz o pg_cron: a spec foi corrigida.
  2. As premissas com `Confirmed? = n` continuam à espera do usuário. Contagens abaixo de 100 por classe e nas checagens técnicas por arquivo são publicadas, como prevê o design 01.
  3. O ZIP do cadastro de 2021 é de 2026-05-03 e os outros 13 são de 2026-12-05. O efeito nos campos de situação de 2021 não foi medido; eles não entram no modelo (AD-006).
  4. APIs da feature 03 conferidas rodando scikit-learn 1.10.0 e lifelines 0.30.3 em 2026-12-21: `categorical_features="from_dtype"` é o padrão do boosting, que recusa categórica com mais de 255 valores (daí o `RareGrouper`); `shuffle` e `random_state` do `TargetEncoder` estão obsoletos; os valores de referência do log-rank e do IC do Kaplan-Meier na spec 02 saíram dessa execução.
  5. Limitação dos dados para o README: todas as 6.842.508 linhas do cadastro têm país `BRASIL`. A UF `EX` e a região `Exterior` existem no código, mas ficam vazias; os dados não identificam investidores do exterior.
  6. `m` usa o ano inicial configurado, e não o início de cobertura registrado na carga; hoje os dois são 2023-01-01. `CORTE_TESTE` em 2025-11-30 ou antes falha já na importação. Uma execução que falha deixa em `reports/` o CSV anterior.
  7. O repositório não tem `.gitattributes`. `sha256_metricas` foi calculado com quebras LF; um checkout no Windows com `core.autocrlf=true` pode gravar CRLF e dar outro hash. O código não compara esse hash com o arquivo, mas uma conferência na feature 04 precisa normalizar as quebras.
  8. **Julho de 2026 não existe na fonte** (achado em 2026-12-23). O CSV de operações de 2026, lido direto do ZIP e sem amostra, tem 1,73 milhão de linhas em junho, nenhuma em julho e 1,56 milhão em agosto. Resolvido para o experimento no mesmo dia: AD-004 terminou o alvo do teste em 2026-06-30, a QUA-02 passou a parar num mês vazio dentro das janelas, e a segunda avaliação está no registro (`c213082`). Em aberto: a causa é desconhecida, e o portal não tinha arquivo corrigido nem aviso (mesmo tamanho e `last_modified` do manifesto). O mês continua no histórico da carga mensal da feature 05 até o corte de 2027-06-30. O README já descreve a segunda avaliação (`0d23e8a`).
  9. O schema `corte_2026_05`, com a base da primeira avaliação, pode ser refeito: em 2026-12-24, `carregar` e `variaveis` no commit `456c001`, com os mesmos ZIPs e num banco separado, deram as 15 tabelas iguais (contagem e hash do conteúdo), em cerca de 5 minutos. Isso depende dos ZIPs de `data/raw`. Apagar o schema libera espaço para novas cargas dentro do disco do Docker, mas não em `C:`: para isso é preciso compactar o disco com o Docker parado.
- **Uncommitted files**: none
- **Branch**: `feat/05-opcionais`, criada de `main` em `5d980f6` e enviada em 2026-12-24, com o pull request 7 aberto para o `main`. O `main` tem as features 01 a 04. O pull request 5 (`feat/04-main-linear`) entrou por rebase, que troca os hashes. O pull request 4 (`feat/04-readme-publicacao`) foi fechado sem merge, substituído pelo 5. Os pull requests 1, 2 e 3 estão unidos. As correções de documentos posteriores entraram pelo pull request 6 (`docs/pendencias-pos-feature-04`).
