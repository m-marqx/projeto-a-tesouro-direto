# 01 — Dados e amostra: download, carga, amostra e qualidade — Specification

**Status**: Implemented (2026-12-22)
**PRD**: Projeto A — risco de abandono no Tesouro Direto (RF01, RF02, RNF01 parcial, RNF04, RNF06; critério de aceite "cobertura da ligação entre cadastro e operações reportada")
**Scope**: Large (fatia vertical: portal → arquivos → PostgreSQL → relatório de qualidade)

## Problem Statement

O modelo depende de duas bases do Tesouro Transparente: o cadastro de investidores desde 2002 e as operações de 2023 a 2026. As duas precisam estar no PostgreSQL, limpas, amostradas de forma reproduzível e com a qualidade medida. Os arquivos têm armadilhas que estragariam o alvo em silêncio:

- o cadastro vem dividido por ano de adesão, com uma linha por instituição;
- o código de compra contradiz o texto dos metadados (AD-005);
- pessoas jurídicas aparecem misturadas às pessoas físicas;
- os nomes dos títulos mudam entre os anos (em 2023 aparece "NTN-B1").

## Goals

- [x] `python -m projeto_a baixar` baixa os ZIPs listados pela API do portal (cadastro de todos os anos; operações de 2023 a 2026) e grava `data/raw/manifest.json`.
- [x] `python -m projeto_a carregar` carrega a amostra de 10% no PostgreSQL em até 20 minutos num notebook, sem contar o download, e grava `reports/qualidade_carga.csv`.
- [x] ruff e pytest (unitários e de integração com PostgreSQL) rodam no CI a cada push.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Cortes, população, alvo e variáveis | Feature 02 |
| Modelos e avaliação | Feature 03 |
| Comando `all`, README final e figuras | Feature 04 |
| Carga mensal incremental (pg_cron) | Feature 05 (RF15) |
| Operações anteriores a 2023 | Recorte do PRD |
| Arquivo Docker Compose | AD-012: o banco local roda num contêiner criado fora do repositório; o código só conhece `DATABASE_URL` |
| Tabelas com dados em nível de investidor fora do banco local | RNF06 e AD-008 |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Script `projeto_a_reclamacoes.py` | Não existe; as funções são escritas do zero (AD-009) | Não está na máquina nem no repositório `projeto-a-reclamacoes` | n |
| Código da compra do investidor | `C`, conferido a cada carga (QUA-01, AD-005) | Teste de preço do mesmo dia em 2023: 3.003 de 3.045 pares a favor de `C`. Na carga real de 2026-12-22, com os 4 anos: 98,07% de 20.155 pares | n |
| Arquivos do cadastro | Os ZIPs anuais ("até 2017", 2018 … 2026), não o GZ "base completa" | O GZ completo foi atualizado em 2026-05-03; os anuais, em 2026-12-05, junto com as operações, menos o de 2021, que também é de 2026-05-03 | n |
| Formato baixado | ZIP (cerca de 5× menor que o CSV), lido com `zipfile` sem extrair para o disco | Cerca de 1,7 GB em vez de cerca de 9 GB | n |
| Download parcial | Com retomada por `Range` e `If-Range` (corrigido em 2026-12-22). O portal ignora o fim do intervalo, mas começa na posição pedida: 118.472.920 bytes de um pedido cortado mais o resto pedido por `Range` deram o ZIP de 176.048.788 bytes do cadastro de 2021, com CRC correto. Desiste após 3 tentativas seguidas sem avançar ou 3 recomeços do zero | A premissa anterior ("sem retomada", de 2026-12-20) estava errada. O portal corta transferências longas: em 2026-12-22, quatro pedidos inteiros desse arquivo caíram depois de cerca de 2 minutos | n |
| Percentual da amostra | 10% (premissa do RNF02); 20% = `carregar --pct 20`, sem novo download | Questão em aberto do PRD | n |
| Pessoa jurídica | `pj` só com adesão em 1900, gênero `N` e profissão "Não se aplica" na mesma linha; os demais são `pf` (AD-013) | Decisão do usuário em 2026-12-22: a carga real contradisse a leitura dos metadados, que excluía pessoas com data ou gênero não informado | y |
| Idade `00*` | Vira `NULL` | Metadados: "apresentam erro no cadastro" | y |
| Duplicatas no cadastro | Remove linhas iguais nas 11 colunas de origem; mantém as que diferem (outra instituição) | Metadados: uma linha por instituição, com o mesmo código | n |
| Codificação e colunas | UTF-8 estrita e cabeçalho na ordem do design, verificada nos dois ZIPs de 2026 | `COPY` associa os campos por posição. Qualquer divergência interrompe a carga com o nome do arquivo | n |
| Cobertura temporal | Esperada até 2026-11-30: o arquivo traz "até o mês anterior" e foi atualizado em 2026-12-05. Conferida na carga real de 2026-12-22: a última operação é de 2026-11-30 (QUA-02). O arquivo de 2026 não tem nenhuma linha em julho (achado em 2026-12-23): o alvo de teste passou a terminar em 2026-06-30 (AD-004) | Premissa do PRD | n |
| Famílias de título | Por padrão de nome, sem diferenciar maiúsculas: `selic`, `prefixado`, `ipca`, `ntnb1` (NTN-B1, RendA+, Educa+) e `outros` (IGP-M). Nome desconhecido para a carga | O arquivo de 2023 usa "NTN-B1" e "Tesouro IGPM+ com Juros Semestrais", diferente dos metadados | n |
| Orçamento de tempo da carga | Até 20 minutos com 10% | Parte da 1 hora do RNF02 | n |
| Banco dos testes | `DATABASE_URL` com um schema temporário por sessão de teste, apagado ao fim | Testes repetíveis sem banco dedicado | n |
| Tipagem | Anotações de tipo nas funções públicas, exigidas pelas regras `ANN` do ruff; sem mypy (AD-001) | PRD: "tipagem e lint com ruff" | n |

**Open questions:** none — all resolved or logged above.

---

## User Stories

### P1: Download reproduzível ⭐ MVP

**User Story**: Como quem reproduz o projeto, quero baixar as bases com um comando e saber exatamente qual versão foi usada, para obter o mesmo resultado.

**Why P1**: Sem os arquivos não há projeto; sem o manifest, a reprodução não é verificável (RNF01).

**Acceptance Criteria**:

1. WHEN `baixar` roda THEN system SHALL consultar `package_show` para os datasets `48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741` (cadastro) e `78739a33-4d2f-4e35-88fd-65f1ccbe81c4` (operações) e selecionar os recursos de formato ZIP: todos os anos do cadastro e os anos de operações listados em `ANOS_OPERACOES = (2023, 2024, 2025, 2026)`.
2. WHEN um arquivo já existe em `data/raw/` THEN system SHALL reutilizá-lo somente se houver entrada no manifest anterior, `id`, URL, `size` e `last_modified` coincidirem com a API, `last_modified` estiver preenchido e o tamanho e sha256 locais coincidirem com essa entrada. Sem essas condições SHALL baixar novamente, inclusive quando só a data de modificação mudou e o tamanho permaneceu igual.
3. WHEN um download é cortado THEN system SHALL continuar do último byte recebido, só se o servidor responder 206 com `Content-Range` na posição pedida e o mesmo ETag; sem isso SHALL recomeçar do zero, sem juntar bytes de duas versões. SHALL aceitar o arquivo só com o `size` exato da API e CRC do ZIP correto. Um erro HTTP mantém os bytes já recebidos, exceto o 416, que recomeça do zero. Após 3 tentativas seguidas sem avançar, ou 3 recomeços no total, SHALL apagar o temporário e sair com código ≠ 0, citando o nome do recurso, com o arquivo e o manifest anteriores intactos.
4. WHEN todos os arquivos estão presentes e verificados THEN system SHALL substituir atomicamente `data/raw/manifest.json` com, por arquivo: dataset, id do recurso, nome, URL, `size`, `last_modified` e sha256. Arquivos reutilizados SHALL manter os metadados verificados; uma falha SHALL preservar o manifest anterior, sem associar metadados novos a bytes antigos.
5. WHEN a API não responde ou devolve `success = false` THEN system SHALL sair com código ≠ 0, citando a URL e o status HTTP, sem apagar arquivos já baixados.

**Independent Test**: Rodar `baixar` duas vezes com os mesmos metadados completos: a segunda não baixa conteúdo e o manifest é idêntico. Alterar o conteúdo e `last_modified` no servidor mantendo o tamanho: a terceira baixa de novo e registra o novo sha256. Manifest ausente, data ausente ou conteúdo local divergente também exigem download.

---

### P1: Carga no PostgreSQL ⭐ MVP

**User Story**: Como analista, quero as duas bases tipadas no PostgreSQL, para calcular variáveis em SQL.

**Why P1**: Todas as features seguintes leem estas tabelas.

**Acceptance Criteria**:

1. WHEN `carregar` roda THEN system SHALL criar o schema (idempotente) e, para cada ZIP, enviar o CSV interno por `COPY ... FROM STDIN` (`FORMAT csv`, delimitador `;`, cabeçalho, UTF-8) para a staging `UNLOGGED` correspondente, sem extrair para o disco.
2. WHEN a staging é convertida para a tabela tipada THEN system SHALL converter datas `DD/MM/YYYY` e números com vírgula decimal e manter só códigos da amostra (AMO-01). Linhas com data ou número inválido SHALL ser contadas por arquivo e coluna em `reports/qualidade_carga.csv` e não carregadas. A contagem cobre só os códigos da amostra.
3. WHEN um arquivo é carregado de novo THEN system SHALL substituir as linhas do mesmo `arquivo_origem` numa transação. Após processar o lote completo, SHALL remover de `operacoes` e `investidores_bruto` as origens ausentes do respectivo conjunto do manifesto, inclusive sobras de tentativas interrompidas. A limpeza do cadastro e as checagens finais usam apenas o lote reconciliado.
4. WHEN nomes, quantidade ou ordem das colunas diferem do cabeçalho esperado THEN system SHALL parar antes do `COPY`, citando arquivo, colunas faltantes e extras e a primeira divergência de posição, mesmo quando os conjuntos de nomes são iguais. Se nenhuma coluna esperada aparece, a primeira linha pode ser de um investidor: SHALL citar só o arquivo (AD-008).
5. WHEN um ZIP está corrompido ou não tem exatamente um CSV THEN system SHALL parar, citando o arquivo.
6. WHEN o CSV não decodifica como UTF-8 THEN system SHALL parar sem inserir nada daquele arquivo, citando o arquivo.
7. WHEN `carregar` inicia THEN system SHALL exigir manifesto, um ZIP por origem esperada sem nomes ambíguos, todos os anos de `ANOS_OPERACOES` e os recursos anuais do cadastro, validando os sha256 antes de alterar dados. Manifesto ausente, lote incompleto ou hash divergente preserva o estado anterior. Após essa validação, SHALL invalidar e confirmar a remoção dos metadados `carga` e `base` antes de mudar dados. Somente após reconciliação e checagens SHALL gravar `metadados_pipeline['carga']` com manifesto efetivo, `pct`, sal, `inicio_cobertura`, `fim_cobertura` e `versao_carga` de AD-010. Falha durante a carga deixa os metadados inválidos.

**Independent Test** — Carregar A e depois B com um ZIP renomeado e uma linha removida. Repetir B e comparar as linhas, contagens, somas e o relatório determinístico com B em banco vazio. Repetir após interromper A no meio.

---

### P1: Amostra reproduzível por hash ⭐ MVP

**User Story**: Como quem reproduz o projeto, quero a mesma amostra de investidores em qualquer máquina, para comparar resultados.

**Why P1**: RF02; com 10% o pipeline cabe no orçamento de tempo (RNF02).

**Acceptance Criteria**:

1. WHEN o bucket de um código é calculado THEN system SHALL usar `int(md5("projeto-a:" + codigo).hexdigest()[:8], 16) % 10000`, e o código SHALL estar na amostra se e só se `bucket < 100 × pct`.
2. WHEN a função SQL de bucket roda sobre os códigos do fixture THEN system SHALL devolver exatamente o mesmo bucket da função Python para todos eles.
3. WHEN as amostras de 10% e 20% são calculadas THEN toda a amostra de 10% SHALL estar contida na de 20%.
4. WHEN `carregar` termina THEN `reports/qualidade_carga.csv` SHALL registrar `pct`, o sal e o número de códigos amostrados em cada base.
5. WHEN `pct` está fora de 1 a 100 THEN system SHALL sair com código ≠ 0 antes de escrever no banco.

**Independent Test**: Teste unitário com códigos e buckets conhecidos, mais o teste de paridade SQL × Python.

---

### P1: Cadastro limpo e classe da entidade ⭐ MVP

**User Story**: Como analista, quero o cadastro sem duplicatas e com as pessoas jurídicas identificadas, para modelar só pessoas físicas.

**Why P1**: "Apenas pessoas físicas" é recorte do PRD, e contar instituições depende das linhas por código.

**Acceptance Criteria**:

1. WHEN o cadastro é limpo THEN system SHALL remover linhas idênticas nas 11 colunas de origem e reportar quantas removeu.
2. WHEN a idade começa com `00` THEN system SHALL gravar `NULL` e reportar a contagem.
3. WHEN alguma linha de um código tem, juntos, ano de adesão 1900, gênero `N` e profissão "Não se aplica" THEN a classe do código SHALL ser `pj`. Nos demais casos SHALL ser `pf`. A adesão em 1900 SHALL virar `NULL` em `investidores`, com a linha mantida. As contagens por classe SHALL ir para o relatório.
4. WHEN um código `pf` tem linhas que diferem (outras instituições) THEN system SHALL manter todas.
5. WHEN a limpeza termina THEN a tabela `entidades` SHALL ter uma linha por código da amostra presente no cadastro, com a classe.

**Independent Test**: Fixture com uma duplicata exata, uma empresa, códigos com só parte dos três sinais e um código com duas instituições. Conferir as classes e o número de linhas.

---

### P1: Checagens de qualidade ⭐ MVP

**User Story**: Como analista, quero que a carga confira as premissas dos dados e pare quando uma delas falhar, para não construir o alvo sobre uma leitura errada.

**Why P1**: Duas premissas do projeto inteiro dependem destes dados: o código de compra (AD-005) e a cobertura até o fim do alvo de teste (AD-004). O PRD também pede a cobertura da ligação.

**Acceptance Criteria**:

1. WHEN a carga termina THEN system SHALL formar os pares (`data_operacao`, `tipo_titulo`, `vencimento`) fora do Tesouro Selic que têm operações `C` e `V` e calcular a fração de pares em que o preço unitário médio de `CODIGO_COMPRA` é maior. WHEN há menos de 100 pares ou a fração é menor que 0,90 THEN system SHALL parar, citando a fração e o número de pares. Caso contrário, SHALL gravar a fração no relatório.
2. WHEN `max(data_operacao)` das operações tipadas é nulo ou menor que o fim do alvo de teste (2026-06-30 no padrão) THEN system SHALL parar, citando a data máxima e a instrução de recuar os cortes (AD-004). WHEN algum mês entre o primeiro dia do histórico dos cortes e o fim do alvo de teste não tem nenhuma operação THEN system SHALL parar, citando os meses vazios; um mês vazio depois do alvo de teste não impede a carga. A partir da feature 02 o limite vem de `CORTES`. No sucesso, SHALL registrar a data máxima observada como `fim_cobertura` e 1º de janeiro do primeiro ano completo carregado como `inicio_cobertura`. WHEN um arquivo de operações não deixa nenhuma linha carregada THEN system SHALL parar, citando o arquivo: o início de cobertura supõe todos os anos carregados. A feature 02 volta a conferir os dois extremos a cada construção.
3. WHEN a carga termina THEN system SHALL calcular códigos amostrados nas operações, quantos têm linha no cadastro e o percentual, no total e entre os compradores de cada histórico de AD-004. Publicar métricas de investidores conforme AD-008. Duração da carga vai para o log, fora de `qualidade_carga.csv`.
4. WHEN a staging de um arquivo de operações contém, nos códigos da amostra, algum `tipo_titulo` sem família THEN system SHALL levantar `ChecagemFalhou` com o arquivo e os nomes desconhecidos antes do `DELETE` ou `INSERT` na tabela tipada. A transação SHALL preservar os dados anteriores daquele arquivo; `operacoes.familia` SHALL continuar `NOT NULL`.
5. WHEN a carga termina THEN system SHALL reportar a fração de operações do Tesouro Selic com Valor do Título igual a zero.
6. WHEN `tipo_operacao` está fora de {C, V, R, D} ou `canal` está fora de {S, H} THEN system SHALL contar essas linhas por arquivo no relatório e não carregá-las.

**Independent Test**: ZIPs sintéticos com preços invertidos, data máxima curta e título desconhecido. Cada caso faz a carga parar com a mensagem esperada; o fixture correto passa.

---

### P1: Fundação do repositório ⭐ MVP

**User Story**: Como avaliador do portfólio, quero um projeto que instala com um comando e roda lint e testes no CI, para confiar no código.

**Why P1**: RNF01, RNF04 e RNF06.

**Acceptance Criteria**:

1. WHEN `uv sync` termina THEN `uv run python -m projeto_a --help` SHALL listar os comandos de AD-003.
2. WHEN `make <alvo>` roda THEN o Makefile SHALL só chamar `uv run python -m projeto_a <comando>`, ou `uv run pytest` e `uv run ruff` nos alvos `test` e `lint`.
3. WHEN há push ou pull request THEN o CI SHALL rodar `ruff check`, `ruff format --check`, os testes unitários e os de integração contra o serviço `postgres:17`.
4. WHEN algum arquivo versionado está em `data/` ou em `models/`, ou tem extensão `.zip`, `.gz` ou `.parquet` THEN um teste unitário SHALL falhar, listando os arquivos.
5. WHEN uma função usa aleatoriedade THEN SHALL receber a semente `SEED = 42` de `config.py`.
6. WHEN alguém clona o repositório THEN `.env.example` SHALL documentar `DATABASE_URL`.

**Independent Test**: CI verde no primeiro push; o teste de política de arquivos falha ao versionar um `.zip` de teste.

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | Cabeçalho, datas, números, domínios de código e canal, `pct` de 1 a 100 (ING-06, ING-10, AMO-05, QUA-06) |
| Failure / partial-failure states | Arquivo temporário renomeado ao fim, retomada, limite de 3 tentativas sem progresso, uma transação por arquivo (ING-03, ING-08) |
| Idempotency / retry / duplicate handling | Reutiliza versões verificadas, reconcilia as origens com o manifesto para cada base e remove duplicata exata (ING-02, ING-08, LIM-01) |
| Auth boundaries & rate limits | N/A: o portal é público e sem autenticação, e os downloads são sequenciais |
| Concurrency / ordering | N/A: o pipeline roda num processo, em sequência |
| Data lifecycle / expiry | O portal revisa dados todo mês; o manifest guarda `last_modified` e sha256, e os ZIPs ficam em `data/raw/` até serem apagados à mão (ING-04) |
| Observability | Log por etapa com contagens e `reports/qualidade_carga.csv` |
| External-dependency failure | Portal ou API fora do ar: código ≠ 0 com a URL, sem apagar o que já existe (ING-05) |
| State-transition integrity | Pré-validação preserva o banco. Após a invalidação, só um lote reconciliado e verificado recebe versão e cobertura válidas (ING-08, QUA-02) |

---

## Edge Cases

- WHEN o mesmo código aparece em dois arquivos anuais do cadastro com linhas idênticas THEN system SHALL tratar como duplicata exata.
- WHEN um código tem uma linha com os três sinais de empresa e outra normal THEN system SHALL classificar como `pj`. Sinais em linhas diferentes não bastam.
- WHEN o Valor da Operação é zero ou negativo THEN system SHALL manter a linha e contar no relatório.
- WHEN o portal lista operações fora de `ANOS_OPERACOES` (por exemplo, 2027) THEN o experimento histórico SHALL ignorá-las. A atualização mensal tem calendário próprio (OPC-05).
- WHEN o disco enche durante o download THEN system SHALL apagar o temporário e sair com código ≠ 0.
- WHEN uma linha do CSV vem com `\r\n` THEN o valor do canal SHALL ser lido sem o `\r`.

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| ING-01 | P1: Download (AC1) | RF01 | Execute | Verified |
| ING-02 | P1: Download (AC2) | RF01, RNF01 | Execute | Verified |
| ING-03 | P1: Download (AC3) | RF01 | Execute | Verified |
| ING-04 | P1: Download (AC4) | RNF01 | Execute | Verified |
| ING-05 | P1: Download (AC5) | RF01 | Execute | Verified |
| ING-06 | P1: Carga (AC1, AC4, AC5) | RF01 | Execute | Verified |
| ING-07 | P1: Carga (AC2) | RF01 | Execute | Verified |
| ING-08 | P1: Carga (AC3, AC7) | RF01, RNF01 | Execute | Verified |
| ING-09 | P1: Carga (AC6) | RF01 | Execute | Verified |
| ING-10 | Edge cases | RF01 | Execute | Verified |
| AMO-01 | P1: Amostra (AC1) | RF02 | Execute | Verified |
| AMO-02 | P1: Amostra (AC2) | RF02, RNF01 | Execute | Verified |
| AMO-03 | P1: Amostra (AC3) | RF02 | Execute | Verified |
| AMO-04 | P1: Amostra (AC4) | RF02 | Execute | Verified |
| AMO-05 | P1: Amostra (AC5) | RF02 | Execute | Verified |
| LIM-01 | P1: Cadastro (AC1, AC4) | RF01 | Execute | Verified |
| LIM-02 | P1: Cadastro (AC2) | RF01 | Execute | Verified |
| LIM-03 | P1: Cadastro (AC3, AC5) | RF01 | Execute | Verified |
| QUA-01 | P1: Checagens (AC1) | AD-005 | Execute | Verified |
| QUA-02 | P1: Checagens (AC2) | AD-004 | Execute | Verified |
| QUA-03 | P1: Checagens (AC3) | RF02, critério de aceite | Execute | Verified |
| QUA-04 | P1: Checagens (AC4) | RF04 (famílias) | Execute | Verified |
| QUA-05 | P1: Checagens (AC5) | RF04 (valores) | Execute | Verified |
| QUA-06 | P1: Checagens (AC6) | RF01 | Execute | Verified |
| INF-01 | P1: Fundação (AC1) | RNF01 | Execute | Verified |
| INF-02 | P1: Fundação (AC2) | RNF01 | Execute | Verified |
| INF-03 | P1: Fundação (AC3) | RNF04 | Execute | Verified |
| INF-04 | P1: Fundação (AC4) | RNF06 | Execute | Verified |
| INF-05 | P1: Fundação (AC5) | RNF01 | Execute | Verified |
| INF-06 | P1: Fundação (AC6) | RNF01 | Execute | Verified |

**Coverage:** 30 total, 30 mapped to tasks, 0 unmapped.

---

## Success Criteria

- [x] Com as mesmas fontes, `baixar` e `carregar` repetem manifesto, dados e relatório de qualidade, inclusive depois de trocar os nomes das origens. Os tempos ficam no log.
- [x] `reports/qualidade_carga.csv` traz cobertura da ligação, fração do teste de preço, contagens por classe e data máxima das operações.
- [x] `carregar` com 10% termina em até 20 minutos, com o tempo registrado.
- [x] CI verde.
