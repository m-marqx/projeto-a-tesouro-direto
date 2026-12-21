# 04 — README e publicação: figuras, comando único, teste ponta a ponta e README — Specification

**Status**: Draft
**PRD**: Projeto A (RF14, RNF01, RNF02, RNF05, RNF07; critérios de portfólio "o primeiro parágrafo do README traz o resultado principal com IC" e "outra pessoa reproduz o projeto do zero seguindo só o README"; entregáveis "repositório público" e "README com resumo executivo, diagrama dos cortes, tabela de resultados com IC, gráficos de captura e de calibração e limitações")
**Scope**: Medium (design inline abaixo; tasks curtas)

## Problem Statement

Quem avalia o portfólio lê o README por poucos minutos. O resultado tem de aparecer no primeiro parágrafo, com IC. Cada figura tem de sair dos CSVs do pipeline, e outra pessoa precisa reproduzir tudo com um comando. Os arquivos do portal mudam todo mês, então a reprodução exata depende de usar os mesmos arquivos, e o README precisa dizer isso.

## Goals

- [ ] `python -m projeto_a figuras` gera as figuras só a partir de `reports/*.csv`.
- [ ] `python -m projeto_a all` roda do download ao relatório e grava os tempos de cada etapa.
- [ ] Um teste ponta a ponta com dados sintéticos roda no CI.
- [ ] README em português, com o resultado e o IC no primeiro parágrafo, legível por quem não é da área.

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
| Tempos | `all` reescreve `reports/tempos.csv` a cada execução; o RNF02 soma todas as etapas menos `baixar` | O PRD mede "sem contar o download" | n |
| `all` sem download | `--sem-download` usa os ZIPs já presentes em `PROJETO_A_RAW_DIR` | Necessário para o teste ponta a ponta e para refazer sem baixar | n |
| Manifest versionado | `all` copia `data/raw/manifest.json` para `reports/manifest_dados.json` (só nome, URL, tamanho, data e sha256 de cada arquivo) | Sem ele, ninguém sabe se reproduziu com os mesmos arquivos | n |
| Reprodução com arquivos mais novos | O README explica: impressão diferente faz o `avaliar-teste` parar; a pessoa roda `avaliar-teste --nova-avaliacao` na própria cópia | Os arquivos do portal mudam todo mês e não ficam no git | n |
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
3. WHEN as figuras são geradas THEN `captura` SHALL mostrar a captura por k dos três modelos e a linha do acaso (captura = k); `calibracao` SHALL mostrar previsto × observado por decil com a diagonal; `cortes` SHALL mostrar o histórico e o alvo de cada corte, com o papel; `estabilidade` SHALL mostrar o PR-AUC por corte; `km` SHALL mostrar a sobrevivência com IC nos 4 horizontes por grupo. Títulos e eixos em português.

---

### P1: Um comando do download ao relatório ⭐ MVP

**User Story**: Como avaliador, quero rodar tudo com um comando e saber quanto tempo leva.

**Acceptance Criteria**:

1. WHEN `all` roda THEN system SHALL executar `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste` e `figuras`, nessa ordem, e SHALL parar no primeiro erro com o código dele.
2. WHEN `all` termina THEN `reports/tempos.csv` SHALL ter uma linha por etapa (etapa, segundos, início, `pct`) e a linha `total_sem_download`, e `reports/manifest_dados.json` SHALL ser a cópia do manifest.
3. WHEN `all --sem-download` roda THEN system SHALL pular `baixar`; sem ZIPs em `PROJETO_A_RAW_DIR`, SHALL sair com código 1.

---

### P1: Teste ponta a ponta no CI ⭐ MVP

**User Story**: Como mantenedor, quero saber a cada push que o pipeline inteiro ainda roda.

**Acceptance Criteria**:

1. WHEN o CI roda THEN um teste SHALL gerar os ZIPs do cenário volumoso (feature 03, T8), rodar `python -m projeto_a all --sem-download` num subprocesso e conferir código 0, todos os CSVs das features 01 a 03, as 5 figuras e `tempos.csv`.
2. WHEN o teste roda THEN cada figura citada no README SHALL existir na saída (RNF05).
3. WHEN o teste termina, com sucesso ou não, THEN o schema próprio SHALL ser apagado, e o schema `public` e os diretórios reais SHALL ficar intactos.

---

### P1: README ⭐ MVP

**User Story**: Como recrutador ou gestor, quero entender em poucos minutos o problema, o resultado e as limitações, sem ser da área.

**Acceptance Criteria**:

1. WHEN o README é aberto THEN o primeiro parágrafo SHALL trazer o PR-AUC do modelo escolhido e o da recência, o IC de 95% da diferença e a captura com 10% da base. Se o IC incluir zero, SHALL dizer isso ali mesmo e apontar a explicação (critério do PRD).
2. WHEN o README é lido THEN SHALL ter, nesta ordem: resumo executivo; desenho temporal (figura e tabela dos cortes); dados e amostra (fontes, licença, cobertura da ligação, evidência do código de compra); resultados (tabela com IC, captura, calibração, estabilidade, auditoria com as diferenças relevantes discutidas, hipóteses); limitações; como reproduzir; glossário; estrutura do repositório; licença.
3. WHEN um número aparece THEN SHALL citar o CSV de origem.
4. WHEN as limitações são listadas THEN SHALL incluir: campos do cadastro na data da extração; valor a vencer só com 17 meses de histórico; vencimento sem recompra parece abandono; janela de 6 meses arbitrária; só códigos ligados ao cadastro, com a taxa dos sem cadastro; amostra de 10%; código de compra inferido dos dados; resultado não causal; e toda entrada extra do registro do teste.
5. WHEN o glossário é lido THEN SHALL explicar, em linguagem simples: PR-AUC, ROC-AUC, Brier, calibração, captura, lift, intervalo de confiança, bootstrap, corte, vazamento, Kaplan-Meier e log-rank (RNF07).
6. WHEN "Como reproduzir" é seguido THEN SHALL listar Python 3.12, uv, PostgreSQL ≥ 16, `DATABASE_URL`, `make all`, os tempos medidos (RNF02), o papel de `reports/manifest_dados.json` e o caso de arquivos mais novos.
7. WHEN a licença é lida THEN SHALL trazer o aviso da ODbL (seção 4.3) para os dois datasets e dizer que o código deste repositório é o método de alteração (seção 4.6(b)).

---

### P1: Reprodução e publicação

**User Story**: Como autor, quero provar que o projeto reproduz do zero e publicá-lo só quando eu decidir.

**Acceptance Criteria**:

1. WHEN o repositório é clonado numa pasta nova e `make all` roda com banco vazio e os mesmos arquivos (mesmos sha256 de `reports/manifest_dados.json`) THEN os valores de `metricas_teste.csv` SHALL ser iguais aos versionados até a 4ª casa e o registro do teste SHALL ficar intacto (RNF01).
2. WHEN o usuário diz "sim" no chat THEN o repositório SHALL ficar público, depois de conferir que o teste de política de arquivos (INF-04) passa no `main` (AD-008).

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | CSV ausente: código 1 com o comando que o gera (FIG-02); `--sem-download` sem ZIPs: código 1 (EXE-03) |
| Failure / partial-failure states | `all` para na primeira etapa que falha e preserva as saídas anteriores (EXE-01) |
| Idempotency / retry / duplicate handling | Rodar `figuras` e `all` de novo regrava as mesmas saídas; o registro do teste segue AVA-01 |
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
| FIG-01 | P1: Figuras (AC1) | RF14, RNF05 | Tasks | In Tasks |
| FIG-02 | P1: Figuras (AC2) | RNF05 | Tasks | In Tasks |
| FIG-03 | P1: Figuras (AC3) | RF14, entregável README | Tasks | In Tasks |
| EXE-01 | P1: Comando (AC1) | RNF01 | Tasks | In Tasks |
| EXE-02 | P1: Comando (AC2) | RNF01, RNF02 | Tasks | In Tasks |
| EXE-03 | P1: Comando (AC3) | RNF01 | Tasks | In Tasks |
| E2E-01 | P1: Ponta a ponta (AC1) | RNF01, RNF04 | Tasks | In Tasks |
| E2E-02 | P1: Ponta a ponta (AC2) | RNF05 | Tasks | In Tasks |
| E2E-03 | P1: Ponta a ponta (AC3) | RNF06 | Tasks | In Tasks |
| DOC-01 | P1: README (AC1) | Critério de portfólio | Tasks | In Tasks |
| DOC-02 | P1: README (AC2) | RF14, entregável README | Tasks | In Tasks |
| DOC-03 | P1: README (AC3) | RNF05 | Tasks | In Tasks |
| DOC-04 | P1: README (AC4) | RF14, riscos do PRD | Tasks | In Tasks |
| DOC-05 | P1: README (AC5) | RNF07 | Tasks | In Tasks |
| DOC-06 | P1: README (AC6) | RNF01, RNF02 | Tasks | In Tasks |
| DOC-07 | P1: README (AC7) | Licença ODbL | Tasks | In Tasks |
| PUB-01 | P1: Reprodução (AC1) | RNF01, critério de portfólio | Tasks | In Tasks |
| PUB-02 | P1: Reprodução (AC2) | Entregável "repositório público" | Tasks | In Tasks |

**Coverage:** 18 total, 18 mapped to tasks, 0 unmapped.

---

## Design (inline)

- **`src/projeto_a/figuras.py`**: uma função por figura, `figura_<nome>(reports: Path, destino: Path) -> Path`, mais `gerar_todas(reports: Path) -> list[Path]`. Lê com `pandas.read_csv`; sem acesso ao banco. A figura dos cortes usa `cortes.CORTES`.
- **`all` em `src/projeto_a/__main__.py`**: lista fixa de etapas `(nome, função)`. Mede cada uma com `time.perf_counter`, para no primeiro código ≠ 0 e grava `tempos.csv` e a cópia do manifest ao fim.
- **`tests/e2e/test_pipeline.py`**: fixture que cria o schema `e2e_<uuid>`, monta a `DATABASE_URL` com `options=-csearch_path%3De2e_<uuid>`, gera os ZIPs em `tmp_path`, roda o subprocesso com `PROJETO_A_RAW_DIR`, `PROJETO_A_REPORTS_DIR` e `PROJETO_A_MODELS_DIR` apontando para `tmp_path` e apaga o schema no `finally`.
- **`tests/unit/test_readme.py`**: confere a ordem das seções, a existência de cada imagem citada em `reports/figuras/` e o aviso da ODbL.
- **Risco**: o SQL das features 01–03 não pode citar o schema `public` explicitamente, senão o ponta a ponta escaparia do schema próprio; o teste confere que `public` não ganhou tabelas.

---

## Success Criteria

- [ ] `make all` reproduz o resultado numa pasta nova com os mesmos arquivos.
- [ ] Tempo total sem download medido, abaixo de 1 hora com a amostra de 10% (RNF02), e publicado.
- [ ] README com o resultado e o IC no primeiro parágrafo, figuras do pipeline e glossário.
- [ ] Repositório público depois do "sim" do usuário.
