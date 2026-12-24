# 04 — README e publicação: figuras, comando único, teste ponta a ponta e README — Specification

**Status**: Implemented, exceto PUB-02 (2026-12-23). Refeita no mesmo dia para a segunda avaliação, com corte de teste em 2025-12-31 (AD-004): README, figuras, notebooks e reprodução
**PRD**: Projeto A (RF14, RNF01, RNF02, RNF05, RNF07; critérios de portfólio "o primeiro parágrafo do README traz o resultado principal com IC" e "outra pessoa reproduz o projeto do zero seguindo só o README"; entregáveis "repositório público" e "README com resumo executivo, diagrama dos cortes, tabela de resultados com IC, gráficos de captura e de calibração e limitações")
**Scope**: Medium (design inline abaixo; tasks curtas)

## Problem Statement

Quem avalia o portfólio lê o README por poucos minutos. O resultado tem de aparecer no primeiro parágrafo, com IC. Cada figura tem de sair dos CSVs do pipeline, e outra pessoa precisa reproduzir tudo com um comando. Os arquivos do portal mudam todo mês, então a reprodução exata depende de usar os mesmos arquivos, e o README precisa dizer isso.

## Goals

- [x] `python -m projeto_a figuras` gera as figuras só a partir de `reports/*.csv`.
- [x] `python -m projeto_a all` roda do download ao relatório e grava os tempos de cada etapa.
- [x] Um teste ponta a ponta com dados sintéticos roda no CI.
- [x] README em português, com o resultado e o IC no primeiro parágrafo, legível por quem não é da área.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Leitura do README por profissionais de dados, bullet do currículo, post e roteiro de entrevista | Entregas humanas do PRD; ficam com o usuário |
| Janelas de 3 e 12 meses, pg_cron e API | Feature 05 |
| Publicar os arquivos brutos em outro lugar | AD-008; o manifest identifica os arquivos usados |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Figuras | 5 PNGs em `reports/figuras/`: `cortes`, `captura`, `calibracao`, `estabilidade` e `km` | O PRD pede diagrama dos cortes, captura e calibração; estabilidade e Kaplan-Meier ilustram critérios de aceite | n |
| Biblioteca | matplotlib com backend `Agg`, 150 dpi | Já está na stack; roda no CI sem tela | n |
| Tempos | `all` publica `reports/tempos.csv` no sucesso. O RNF02 soma todas as etapas exceto `baixar`. Em `--sem-download` registrar `baixar` com zero segundos | Os tempos não entram na comparação dos relatórios determinísticos | n |
| Coluna `pct` de `tempos.csv` | Percentual da amostra de investidores da execução (10 = amostra de 10%), igual em todas as linhas. Não é a parcela do tempo total | EXE-02 não define a coluna. `pct` já tem esse sentido em `carregar --pct` e na proveniência de AD-010, e o RNF02 mede o tempo na amostra de 10% | n |
| `all` sem download | `--sem-download` exige os ZIPs e o `manifest.json` correspondente em `PROJETO_A_RAW_DIR` | Permite a reprodução e o teste sintético com as mesmas verificações de ING-08 | n |
| Manifesto versionado | `reports/manifest_dados.json` é uma cópia integral do manifesto verificado na carga bem-sucedida | Identifica os arquivos efetivamente usados, inclusive dataset, id e sha256 | n |
| Reprodução com arquivos mais novos | Mudança de conteúdo exige `--nova-avaliacao` explicitamente em `all` ou `avaliar-teste`. A reprodução usual nunca acrescenta essa opção | A identidade usa o lote efetivo, versões das etapas e os três modelos. Só métricas admitem tolerância | y |
| Ponta a ponta | Marcado `integration` e `e2e`; roda num schema próprio (`options=-csearch_path` na URL) e em diretórios temporários | Nunca toca o schema `public` nem os `reports/` reais | n |
| Números do README | Escritos à mão a partir dos CSVs, cada um com o arquivo de origem citado | O RNF05 cobre as figuras; a citação torna os números rastreáveis sem gerador de texto | n |
| Licença do código | MIT | Padrão de portfólio; os dados seguem a ODbL | n |
| Visibilidade | Privado até o "sim" explícito do usuário | AD-008 | n |

**Open questions:** none — all resolved or logged above.

---

## User Stories

### P1: Figuras a partir dos CSVs ⭐ MVP

**User Story**: Como leitor do README, quero gráficos que saiam do pipeline, para confiar que mostram o resultado real.

**Acceptance Criteria**:

1. WHEN `figuras` roda THEN system SHALL gravar os 5 PNGs lendo só `reports/*.csv` e `cortes.CORTES`, sem conexão ao banco.
2. WHEN um CSV de entrada falta THEN system SHALL sair com código 1, citando o arquivo e o comando que o gera.
3. WHEN as figuras são geradas THEN `captura` SHALL mostrar captura por k dos três modelos e a linha do acaso, `calibracao` previsto × observado com diagonal, `cortes` histórico, alvo e papel, `estabilidade` PR-AUC por corte e `km` sobrevivência com IC nos quatro horizontes por grupo elegível. Usar títulos e eixos em português. Campos suprimidos ou pendentes não viram pontos ou zeros. Se nenhum grupo for elegível, gerar a figura com indicação de dados suprimidos.

---

### P1: Um comando do download ao relatório ⭐ MVP

**User Story**: Como avaliador, quero rodar tudo com um comando e saber quanto tempo leva.

**Acceptance Criteria**:

1. WHEN `all` roda THEN system SHALL executar `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste` e `figuras` nessa ordem, em diretórios de saída próprios da execução. Parar no primeiro erro com o código da etapa. Publicar relatórios, manifesto, figuras e modelos como um conjunto só após sucesso integral. Falha, inclusive na promoção, SHALL preservar o conjunto anterior. O registro durável de AVA-01 é separado. Uma entrada iniciada permanece incompleta e retomável.
2. WHEN `all` termina com sucesso THEN `reports/tempos.csv` SHALL ter uma linha por etapa (etapa, segundos, início, `pct`) e uma linha `total_sem_download`. `reports/manifest_dados.json` SHALL reproduzir o manifesto da carga efetiva. Concluir eventual registro pendente apenas ao confirmar a publicação.
3. WHEN `all --sem-download` roda THEN system SHALL pular `baixar` e exigir manifesto e ZIPs válidos pelos mesmos critérios de ING-08. Ausência ou hash divergente causa código 1 antes de alterar o banco ou os artefatos publicados.
4. WHEN `all` encontra contexto diferente THEN SHALL respeitar AVA-01. A opção `--nova-avaliacao` só é repassada se explicitamente informada. Com contexto rejeitado, não alterar sequer `validacao.csv`, `estabilidade.csv` ou os modelos da execução publicada.

---

### P1: Teste ponta a ponta no CI ⭐ MVP

**User Story**: Como mantenedor, quero saber a cada push que o pipeline inteiro ainda roda.

**Acceptance Criteria**:

1. WHEN o CI roda THEN um teste SHALL gerar os ZIPs do cenário volumoso (feature 03, T8) e o respectivo `manifest.json` no formato ING-04, com sha256 calculado dos bytes gerados. Executar `python -m projeto_a all --sem-download` em subprocesso e conferir código 0, CSVs das features 01 a 03, cinco figuras, tempos, manifesto e registro completo. Cobrir manifesto ausente e hash divergente.
2. WHEN o teste roda THEN cada figura citada no README SHALL existir na saída (RNF05).
3. WHEN o teste termina, com sucesso ou não, THEN o schema próprio SHALL ser apagado, e o schema `public` e os diretórios reais SHALL ficar intactos.
4. WHEN uma execução B é recusada após A publicada THEN os hashes de todos os artefatos de A SHALL ser idênticos. Em uma nova avaliação autorizada com falha nas figuras, somente o registro pode ganhar uma entrada incompleta. Repetir o mesmo contexto sem nova autorização deve concluir essa entrada uma única vez.

---

### P1: README ⭐ MVP

**User Story**: Como recrutador ou gestor, quero entender em poucos minutos o problema, o resultado e as limitações, sem ser da área.

**Acceptance Criteria**:

1. WHEN o README é aberto THEN o primeiro parágrafo SHALL identificar o escolhido operacional, os PR-AUC do concorrente e da recência, o IC de 95% da diferença principal e a captura do escolhido com 10% da base. Se a recência vencer, apresentar a alternativa definida na validação contra ela. Se o IC incluir zero, dizer isso no parágrafo e apontar a explicação.
2. WHEN o README é lido THEN SHALL ter, nesta ordem: resumo executivo; desenho temporal (figura e tabela dos cortes); dados e amostra (fontes, licença, cobertura da ligação, evidência do código de compra); resultados (tabela com IC, captura, calibração, estabilidade, auditoria com as diferenças relevantes discutidas, hipóteses); limitações; como reproduzir; glossário; estrutura do repositório; licença.
3. WHEN um número aparece THEN SHALL citar o CSV de origem.
4. WHEN as limitações são listadas THEN SHALL incluir a data de extração do cadastro, o histórico comum de vencimentos (m efetivo), vencimento sem recompra, janela arbitrária de 6 meses, restrição a códigos ligados, amostra, código de compra inferido, caráter não causal e entradas extras do registro. Publicar taxas dos sem cadastro apenas onde AD-008 permitir. Explicar as participações pelos valores positivos, a decisão de recalibração na validação e os desvios de teste acima de 0,05 mesmo sem recalibração. Respeitar todas as supressões em tabelas, gráficos e texto.
5. WHEN o glossário é lido THEN SHALL explicar, em linguagem simples: PR-AUC, ROC-AUC, Brier, calibração, captura, lift, intervalo de confiança, bootstrap, corte, vazamento, Kaplan-Meier e log-rank (RNF07).
6. WHEN "Como reproduzir" é seguido THEN SHALL listar Python 3.12, uv, PostgreSQL ≥ 16, `DATABASE_URL`, `make all`, tempos, `reports/manifest_dados.json` e `reports/teste_registro.json`. Explicar as versões de carga, base e modelagem, igualdade exata de contexto, tolerância absoluta de 1e-4 com `rtol=0` para métricas, reprodução com `--sem-download` e o uso explícito de `all --nova-avaliacao` para dados novos na própria cópia. Documentação e timestamps não mudam a identidade.
7. WHEN a licença é lida THEN SHALL trazer o aviso da ODbL (seção 4.3) para os dois datasets e dizer que o código deste repositório é o método de alteração (seção 4.6(b)).

---

### P1: Reprodução e publicação

**User Story**: Como autor, quero provar que o projeto reproduz do zero e publicá-lo só quando eu decidir.

**Acceptance Criteria**:

1. WHEN um clone novo é criado THEN todas as imagens, os CSVs citados e o manifesto de referência SHALL existir antes de rodar qualquer comando. WHEN `make all` roda com banco vazio, mesmos arquivos, amostra, calendário, código e dependências THEN o contexto SHALL ser idêntico. Validação e teste devem reproduzir as referências com `atol=1e-4`, `rtol=0`, chaves, contagens e posições ausentes iguais. Registro intacto, inclusive após alteração só de README.
2. WHEN o usuário diz "sim" no chat THEN o repositório SHALL ficar público, depois de conferir que o teste de política de arquivos (INF-04) passa no `main` (AD-008).

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | CSV ausente cita o gerador. `--sem-download` exige manifesto completo e ZIPs verificados (FIG-02, EXE-03) |
| Failure / partial-failure states | Na falha de `all`, preservar o conjunto publicado e manter qualquer registro iniciado (EXE-01). A carga e o cache de downloads seguem os contratos próprios de ING-08 e ING-04 |
| Idempotency / retry / duplicate handling | Repetir com os mesmos insumos preserva a identidade e o registro. Tempos podem variar. Retomar entrada incompleta conforme AVA-01 |
| Auth boundaries & rate limits | N/A: execução local; a publicação depende do "sim" do usuário (PUB-02) |
| Concurrency / ordering | Ordem fixa das etapas (EXE-01); o ponta a ponta usa schema próprio (E2E-03) |
| Data lifecycle / expiry | Arquivos do portal mudam todo mês: manifest versionado e caso explicado no README (EXE-02, DOC-06) |
| Observability | `tempos.csv` por etapa (EXE-02) |
| External-dependency failure | Falha do portal em `baixar` encerra `all` com o código da etapa (EXE-01) |
| State-transition integrity | Privado → público só com confirmação (PUB-02) |

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| FIG-01 | P1: Figuras (AC1) | RF14, RNF05 | Execute | Verified |
| FIG-02 | P1: Figuras (AC2) | RNF05 | Execute | Verified |
| FIG-03 | P1: Figuras (AC3) | RF14, entregável README | Execute | Verified |
| EXE-01 | P1: Comando (AC1, AC4) | RNF01 | Execute | Verified |
| EXE-02 | P1: Comando (AC2) | RNF01, RNF02 | Execute | Verified |
| EXE-03 | P1: Comando (AC3) | RNF01 | Execute | Verified |
| E2E-01 | P1: Ponta a ponta (AC1, AC4) | RNF01, RNF04 | Execute | Verified |
| E2E-02 | P1: Ponta a ponta (AC2) | RNF05 | Execute | Verified |
| E2E-03 | P1: Ponta a ponta (AC3) | RNF06 | Execute | Verified |
| DOC-01 | P1: README (AC1) | Critério de portfólio | Execute | Verified |
| DOC-02 | P1: README (AC2) | RF14, entregável README | Execute | Verified |
| DOC-03 | P1: README (AC3) | RNF05 | Execute | Verified |
| DOC-04 | P1: README (AC4) | RF14, riscos do PRD | Execute | Verified |
| DOC-05 | P1: README (AC5) | RNF07 | Execute | Verified |
| DOC-06 | P1: README (AC6) | RNF01, RNF02 | Execute | Verified |
| DOC-07 | P1: README (AC7) | Licença ODbL | Execute | Verified |
| PUB-01 | P1: Reprodução (AC1) | RNF01, critério de portfólio | Execute | Verified |
| PUB-02 | P1: Reprodução (AC2) | Entregável "repositório público" | Tasks | Pending: "sim" do usuário e features 02 a 04 no `main` |

**Coverage:** 18 total, 18 mapped to tasks, 0 unmapped.

---

## Design (inline)

- **`src/projeto_a/figuras.py`**: uma função por figura, `figura_<nome>(reports: Path, destino: Path) -> Path`, mais `gerar_todas(reports: Path) -> list[Path]`. Lê com `pandas.read_csv`; sem acesso ao banco. A figura dos cortes usa `cortes.CORTES`.
- **`all` em `src/projeto_a/__main__.py`** — Usar a lista fixa de etapas. Medir com `time.perf_counter`. Passar às funções diretórios temporários de relatórios e modelos exclusivos da execução, inclusive para leitura das figuras. Gerar os tempos e o manifesto a partir da carga verificada. Nunca copiar de um manifesto bruto alterado posteriormente.
- **Registro** — Passar a `rodar_avaliacao` o `registro_path` persistente do diretório de relatórios configurado e `adiar_conclusao=True` em `all`. A entrada inicial é gravada antes da leitura do teste, fora dos temporários. Nunca copiar, remover ou restaurar o registro ao desfazer uma publicação. A reprodução de uma entrada completa mantém seus bytes.
- **Publicação em `src/projeto_a/publicacao.py`** — Na execução sequencial, manter temporários e cópias de segurança no volume de cada destino. Promover só os arquivos gerados, excluindo o registro, com substituição por arquivo e lista persistente de alterações a desfazer. Se falhar, restaurar os anteriores e retirar apenas os novos. Chamar `concluir_registro` de AVA-01 como último passo da publicação, ou registrar o sucesso local se a entrada já estava completa. Antes de nova execução, recuperar uma promoção interrompida pela lista e pelo estado da entrada. Preservar uma entrada incompleta para retomada. O banco e o cache bruto não participam dessa restauração. Os comandos seguintes continuam a validar a proveniência.
- **`tests/e2e/test_pipeline.py`** — Criar schema `e2e_<uuid>` e URL com `options=-csearch_path%3De2e_<uuid>`. Gerar os ZIPs e o manifesto sintéticos na pasta bruta de `tmp_path`. Isolar `PROJETO_A_RAW_DIR`, `PROJETO_A_REPORTS_DIR` e `PROJETO_A_MODELS_DIR`, inclusive o registro. Apagar o schema em `finally`. Repetir com falhas e conferir hashes.
- **`tests/unit/test_readme.py`**: confere a ordem das seções, a existência de cada imagem citada em `reports/figuras/` e o aviso da ODbL.
- **Risco**: o SQL das features 01–03 não pode citar o schema `public` explicitamente, senão o ponta a ponta escaparia do schema próprio; o teste confere que `public` não ganhou tabelas.

---

## Success Criteria

- [x] CSVs, cinco PNGs, manifesto real e tempos versionados antes do README final. `make all` reproduz o resultado numa pasta nova com os mesmos arquivos. Conferido com `uv run python -m projeto_a all`, o comando do alvo, porque esta máquina não tem `make`.
- [x] Tempo total sem download medido, abaixo de 1 hora com a amostra de 10% (RNF02), e publicado.
- [x] README com o resultado e o IC no primeiro parágrafo, figuras do pipeline e glossário.
- [ ] Repositório público depois do "sim" do usuário.
