# 01 — Dados e amostra — Validation

**Date**: 2026-12-22
**Spec**: `.specs/features/01-dados-amostra/spec.md`
**Diff range**: `main..HEAD` (HEAD `d79c380`, quarta rodada, branch `feat/01-dados-amostra`)
**Verifier**: sub-agente independente (autor ≠ verificador)
**Escopo**: tarefas T1 a T13. Na T13, os ZIPs, o manifest, o banco local e `reports/qualidade_carga.csv` foram conferidos com SQL e Python próprios, só com leitura. `baixar` e `carregar` não foram executados pelo Verifier.

**Veredito**: ✅ PASS condicionado ao commit de `reports/qualidade_carga.csv`. Os 34 ACs têm o resultado da spec com teste, e a carga real confere com a recontagem independente. O relatório ainda não está versionado, embora `tasks.md` já marque o item da T13.

**Nota do autor, depois da rodada 4**: a condição foi cumprida em `6dd33f7`. A lacuna Q04 foi fechada em `779c976`; esse teste não passou por nova rodada do Verifier.

**Mudança posterior**: a regra de classe avaliada aqui (LIM-03) foi trocada por AD-013 em `527765d`, a pedido do usuário. As contagens por classe abaixo são da regra antiga. A nova foi conferida pelo autor: testes, 6 falhas injetadas e recontagem em SQL sem divergência; o Verifier não a avaliou.

> **Nota de 2026-12-23**: as datas de corte deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O texto abaixo é o da época.

Nas tabelas, `D` = `tests/unit/test_download.py`, `CLI` = `tests/integration/test_cli.py`, `ZIP` = `tests/integration/test_copiar_zip.py`, `OPS` = `tests/integration/test_tipar_operacoes.py`, `CAD` = `tests/integration/test_cadastro.py`, `QUA` = `tests/integration/test_qualidade.py`, `SCH` = `tests/integration/test_schema.py`. "Sonda" é um teste descartável rodado numa cópia temporária.

### Histórico das rodadas

| Rodada | HEAD | Resultado |
| ------ | ---- | --------- |
| 1 | `aaf03db` | 28 de 34 ACs, 44 de 53 mutantes, 134 testes. 10 lacunas, entre elas a linha de investidor na mensagem de erro e o ano vazio aprovado. Todas fechadas em `c735e59` e `f0dd602` |
| 2 | `f0dd602` | 32 de 34 ACs, 75 de 80 mutantes, 161 testes. Retomada do download nova. 8 itens Minor ou cosméticos, corrigidos em `946c66f` |
| 3 | `946c66f` | 33 de 34 ACs, 168 testes. 5 sobreviventes repetidos e 14 mutantes novos: sobram 1 equivalente e 2 lacunas de teste, fechadas em `d79c380` |
| 4 | `d79c380` | 34 de 34 ACs, 172 testes. P05 e P12 mortos, 4 mutantes novos. Dados reais da T13 conferidos |

### Itens da rodada 2

| # | Item | Evidência do fechamento | Status |
| - | ---- | ----------------------- | ------ |
| 1 | ZIP danificado terminava em traceback | `download.py:126`, `db.py:100-110`; `D:393-400` (`metodo_desconhecido`); `ZIP:160-169`. Sonda: 6.000 corrupções de um byte, nenhuma exceção sem tratamento | ✅ Fechado |
| 2 | Recomeço abaixo do ponto anterior contava como falha | `download.py:180`; `D:321` `== v2`, com 6 avanços depois do recomeço | ✅ Fechado |
| 3 | Falha ao criar o `.part` escondia a causa | `download.py:174`; `D:359` `match=f"{NOME_2026}.*Permission denied"` | ✅ Fechado |
| 4 | 416 repetia o mesmo `Range` | `download.py:175-176`; `D:337` `== [None, "bytes=10-", None]` | ✅ Fechado |
| 5 | Idade de 4 dígitos sem teste | `CAD:118` `== 2` | ✅ Fechado (N27 morto) |
| 6 | `format` nulo sem teste | `D:413-415` | ✅ Fechado (N16 morto) |
| 7 | Contagem no log sem teste | `CLI:118` | ✅ Fechado (N23 morto) |
| 8 | `If-Range` sem teste | `D:314` | ✅ Fechado (N07 morto) |

### Os dois limites do download

- **O laço termina.** Cada volta avança, limitada pelo tamanho do arquivo, ou soma uma falha seguida. O ponto só recua num recomeço, e há no máximo 3 deles.
- **Texto do AC3**: justificado. O 416 é a resposta HTTP que recusa a posição pedida; os outros erros não dizem nada sobre os bytes já recebidos. A retomada seguinte ainda confere ETag, posição, tamanho e CRC. A regra é mais estreita que a sugerida na rodada 2 (qualquer 4xx) e não reduz a integridade.
- "Avançar" é medido contra a tentativa anterior. Uma tentativa parada, seguida de versão nova num servidor que ignora `If-Range` e de um primeiro corte, soma 3 e encerra o download. A falha é limpa, e rodar de novo resolve.

### Exceções mais amplas em `copiar_zip`

- **Erro do banco não vira "ZIP corrompido".** Nenhuma classe de `psycopg.errors` deriva de `OSError` ou `RuntimeError`. Sonda com o backend derrubado no meio do `COPY`: saiu `AdminShutdown`, sem linha de investidor.
- **Vazamento, fechado em `d79c380`**: a mensagem agora traz só o tipo do erro (`db.py:109-110`), sem o texto do `zipfile`, que podia conter bytes do CSV num ZIP sem compressão danificado. Teste: `ZIP:179-182`.

---

## Task Completion

| Task | Status | Notes |
| ---- | ------ | ----- |
| T1 | ✅ Done | `pyproject.toml` traz as dependências, `select = E,F,I,UP,B,ANN` e o marcador `integration`. Ajuda e código 2: `tests/unit/test_cli.py:28`, `:32` |
| T2 | ✅ Done | `Makefile`, `.env.example`; `tests/unit/test_politica_arquivos.py:22`, `:33` |
| T3 | ✅ Done | `.github/workflows/ci.yml`; workflow verde em `d79c380` (`gh run list`) |
| T4 | ✅ Done | `tests/unit/test_config.py:23`, `:30`, `:34`, `:49`, `:53-57` |
| T5 | ✅ Done | `tests/unit/test_amostra.py:7-23`, `:31`, `:35-38` |
| T6 | ✅ Done | Todos os itens têm teste, inclusive o erro HTTP durante a retomada (`D:341-344`) |
| T7 | ✅ Done | `SCH:16`, `:40-41`; `tests/unit/test_sintetico.py:26-43`, `:48-56` |
| T8 | ✅ Done | `ZIP:40-44`, `:58-63`, `:92-96`, `:103-105`, `:114-118`. `:144-147`, `:166-169`, `:179-182`, `:191-192` |
| T9 | ✅ Done | `OPS:54-69`, `:92-99`, `:108-110`, `:126`, `:145-147`, `:167-171`, `:179-184`, `:193-200` |
| T10 | ✅ Done | `CAD:53-58`, `:109-119`, `:135-143` |
| T11 | ✅ Done | `QUA:95-96`, `:123-126`, `:139`, `:150-152`, `:188-189`, `:213-216`, `:240-243`, `:255`, `:273-274`, `:288-294` |
| T12 | ✅ Done | `CLI:115-124`, `:160-164`, `:177-184`, `:283-287`, `:296-299`, `:307`, `:334-336`, `:355-358`, `:392-402`; `tests/unit/test_cli.py:54-57`; `tests/unit/test_versoes.py:34`, `:50`, `:60` |
| T13 | ⚠️ Falta o commit | Dados e checagens conferidos (ver "Dados reais"). `reports/` está sem versionar, embora `tasks.md` já marque o item |

### Evidência por item "Done when"

Os itens que só pedem o gate ou uma contagem de testes estão cobertos pelo gate final (172 testes).

| Task | Item | `file:line` + assertion | Result |
| ---- | ---- | ----------------------- | ------ |
| T1 | `uv sync` instala as dependências | `pyproject.toml:7-15`, `:32-37`; CI verde com `uv sync --locked` | ✅ |
| T1 | ruff e marcador `integration` | `pyproject.toml:25`, `:30` | ✅ |
| T1 | `--help` lista os 8 comandos; não implementado sai com 2 | `tests/unit/test_cli.py:28` `set(COMANDOS) <= linhas`; `:32` `main(["treinar"]) == 2` | ✅ |
| T2 | Alvos do Makefile só delegam | `Makefile:5-13` (inspeção) | ✅ |
| T2 | Política lista `data/`, `models/`, `.zip`, `.gz`, `.parquet` | `tests/unit/test_politica_arquivos.py:22` `== []`; `:33` `== proibidos` | ✅ |
| T3 | Gatilhos, `postgres:17` com healthcheck, `DATABASE_URL` | `.github/workflows/ci.yml:3-5`, `:15-29` (inspeção) | ✅ |
| T3 | Passos `uv sync`, ruff e um `pytest -q` | `.github/workflows/ci.yml:34-37` (inspeção) | ✅ |
| T3 | Workflow verde | `gh run list`: `success` em `d79c380` | ✅ |
| T4 | Constantes do design | `config.py:8-15`; anos em `D:107-109`; sal em `CLI:179`; demais em `tests/unit/test_config.py:53-57` com valores literais | ✅ |
| T4 | Três diretórios pelo ambiente | `tests/unit/test_config.py:49` compara os três caminhos | ✅ |
| T4 | URL do ambiente ou `.env`; ausente levanta `ConfigError` | `tests/unit/test_config.py:23`, `:30` `== URL_FALSA`; `:34` `match="DATABASE_URL.*\.env\.example"` | ✅ |
| T5 | Buckets de referência 45, 6, 1234, 9009 | `tests/unit/test_amostra.py:7-12` | ✅ |
| T5 | `na_amostra` de "3", "6" e "2317" | `tests/unit/test_amostra.py:16-19` | ✅ |
| T5 | 10% contida em 20% em 10.000 códigos | `tests/unit/test_amostra.py:31` `amostra_10 < amostra_20` | ✅ |
| T5 | `validar_pct(0)` e `(101)` levantam `ValueError` | `tests/unit/test_amostra.py:36-38` | ✅ |
| T6 | Só ZIP e só os anos do projeto | `D:105`, `D:107-109` | ✅ |
| T6 | Entrada igual não gera requisição | `D:123-124`; `D:209` | ✅ |
| T6 | Mesmo tamanho, data nova: baixa; manifest ou data ausente e sha256 divergente também | `D:137-141`, `D:148`, `D:171`, `D:185-186` | ✅ |
| T6 | Corte continua de onde parou; 3 tentativas seguidas sem progresso: `DownloadError` sem `.part` | `D:264-266` (5 cortes, intervalos exatos); `D:228-231` (1 + 3 pedidos); `D:272-276` | ✅ |
| T6 | Ignora `Range`, outra posição, sem ETag ou versão nova: recomeça sem misturar; CRC errado recusado | `D:282-289`; `D:295-296`; `D:308`; `D:366-367`; `D:393-400` | ✅ |
| T6 | `success = false` ou 500: `PortalError` com URL e status | `D:523-527` | ✅ |
| T6 | Manifest com 7 campos em ordem; falha preserva o anterior | `D:427-454`; `D:478-480` | ✅ |
| T6 | Atualização de mesmo tamanho e falha antes da substituição | `D:137-141`; `D:503-504` | ✅ |
| T7 | Schema duas vezes sem erro | `SCH:15-16` `count(*) == 1` depois da segunda execução | ✅ |
| T7 | `bucket_amostra` igual em 1.000 códigos e nas 4 referências | `SCH:40-41` | ✅ |
| T7 | Gerador com cabeçalhos exatos, manifest e variantes | `tests/unit/test_sintetico.py:26-43`, `:48-56` | ✅ |
| T8 | Linhas copiadas = linhas do CSV − 1 | `ZIP:40-44` `== 35_000` | ✅ |
| T8 | Falta, excesso ou troca param antes do `COPY`, nos 2 layouts | `ZIP:54-63`; `ZIP:94-96` | ✅ |
| T8 | Dois CSVs ou nenhum: `CargaError` | `ZIP:103-105` | ✅ |
| T8 | Latin-1: `CargaError` e nada inserido | `ZIP:114-118` | ✅ |
| T9 | Data e vírgula convertidas; 31/02 fora e contada | `OPS:54-68`; `OPS:92-99` | ✅ |
| T9 | Só `bucket < 100 × pct` | `OPS:108-110` | ✅ |
| T9 | Famílias de NTN-B1, IGPM+ e IPCA+ | `OPS:126` `== esperado` | ✅ |
| T9 | Título desconhecido cita arquivo e nome e preserva as linhas | `OPS:145-147` | ✅ |
| T9 | Tipo `X` e canal vazio fora e contados; `"H\r"` vira `H` | `OPS:167-171` | ✅ |
| T9 | Valor zero ou negativo mantido e contado | `OPS:179-184` | ✅ |
| T9 | Carregar duas vezes dá a mesma contagem | `OPS:193-195` | ✅ |
| T10 | Duplicata em dois arquivos: 1 removida e contada | `CAD:53-58` | ✅ |
| T10 | `00*` vira `NULL` e conta; `045` vira 45 | `CAD:109-117` | ✅ |
| T10 | `pj`, `caridade`, e `pf` com 2 linhas | `CAD:135-143` | ✅ |
| T11 | 95 de 100 passa; 80 de 100 e 50 pares falham | `QUA:95-96`; `QUA:123-126`; valor no CSV em `QUA:290` | ✅ |
| T11 | Data nula ou 2026-10-31 falha; suficiente é devolvida e registrada | `QUA:150-152`; `QUA:139`; `QUA:291` | ✅ |
| T11 | 80% interno; 99 suprimido e 100 publicado, no total e na janela | `QUA:188`; `QUA:213-216`; `QUA:230-231` | ✅ |
| T11 | "Tesouro Novo XYZ" para antes de inserir | `QUA:240-243`; fluxo completo em `CLI:101-106` | ✅ |
| T11 | Relatório com `pct`, sal, códigos por base e fração do Selic | `QUA:273-274`, `:288-289`, `:294` | ✅ |
| T12 | Duas cargas iguais; duração só no log | `CLI:117-122` | ✅ |
| T12 | Metadados completos; lote inválido falha antes de alterar | `CLI:176-184`; `CLI:283-287` | ✅ |
| T12 | B depois de A igual a B em banco vazio, com A interrompido | `CLI:160-164` | ✅ |
| T12 | SQL muda a versão; README e fim de linha não; alteração durante a carga impede publicar | `tests/unit/test_versoes.py:34`, `:50`, `:60`; `CLI:355-358` | ✅ |
| T12 | Nova carga invalida `carga` e `base`; falha no meio não publica | `CLI:106` `metadados(engine) == {}`, chamado em `CLI:307` com as duas entradas presentes | ✅ |
| T12 | `--pct 0`: código 1 sem tocar no banco | `CLI:296-299` | ✅ |
| T12 | `baixar`: 0 e manifest; API fora: 1 com a URL | `CLI:392-393`; `CLI:399-402` | ✅ |
| T13 | Manifest com todos os ZIPs do cadastro e os 4 anos de operações | 14 itens: 10 do cadastro (até 2017, 2018 a 2026) e 4 de operações (2023 a 2026). Tamanho e sha256 dos 14 arquivos no disco conferem | ✅ |
| T13 | QUA-01 e QUA-02 aprovadas; duração no log e no Handoff; CSV sem tempos | SQL próprio: 0,9807 em 20.155 pares e máximo 2026-11-30. `carga.py:258` registra a duração, e o Handoff traz 253 s e 351 s. O log não foi guardado: esses tempos são registro do autor. O CSV foi gravado 352 s depois do manifest, o que é compatível com a segunda. Nenhum tempo no CSV | ✅ |
| T13 | Se QUA-01 ou QUA-02 falhar, parar | Não se aplica: as duas passaram | ✅ |
| T13 | `reports/qualidade_carga.csv` versionado (só agregados) | Só agregados: sim. Versionado: não, `git status` mostra `?? reports/` | ⏳ Commit |

---

## Spec-Anchored Acceptance Criteria

### P1: Download reproduzível

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (ING-01) | `package_show` nos 2 datasets da spec; só ZIP; operações de 2023 a 2026 | `D:105-109` com anos literais; `D:125`; ids e URL literais em `tests/unit/test_config.py:55-57` | ✅ PASS |
| AC2 (ING-02) | Reutiliza só com id, URL, size, last_modified, tamanho e sha256 iguais; senão baixa de novo | `D:123-124`, `D:137-141`, `D:148`, `D:160-161`, `D:171`, `D:185-186`, `D:209` `portal.downloads == ([OPERACOES] if diferenca else [])` | ✅ PASS |
| AC3 (ING-03) | Continua só com 206, `Content-Range` e ETag certos; senão recomeça; aceita só com `size` e CRC certos; erro HTTP mantém os bytes, menos o 416; 3 seguidas sem avançar ou 3 recomeços: apaga o temporário, código ≠ 0, nome do recurso, anteriores intactos | `D:264-266`; `D:295-296`; `D:308`; `D:314`; `D:337`; `D:367`; `D:393-400`; `D:228-231`; `D:328-330`; `D:359`; `tests/unit/test_cli.py:54-57`; `D:341-344` (503 no meio, intervalos `[None, "bytes=10-", "bytes=10-"]`) | ✅ PASS |
| AC4 (ING-04) | Manifest atômico com 7 campos; falha preserva o anterior | `D:427-454` lista exata; `D:478-480`; `D:503-504` | ✅ PASS |
| AC5 (ING-05) | Código ≠ 0 com URL e status, arquivos intactos | `D:523-527`; `D:536` (`status is None`); `CLI:399-402` (`== 1`, URL, `503`) | ✅ PASS |

### P1: Carga no PostgreSQL

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (ING-06) | Schema idempotente, `COPY FROM STDIN`, staging `UNLOGGED`, sem extrair | `SCH:16`; `SCH:31`; `ZIP:40-44` (35.000 linhas, última linha igual); `db.py:82-97` lê o membro em blocos | ✅ PASS |
| AC2 (ING-07) | Datas e decimais convertidos, só a amostra, inválidos contados por arquivo e coluna | `OPS:54-68` tupla exata; `OPS:92-99`; `OPS:108-110`; `CAD:118-119` | ✅ PASS (código fora da amostra não conta: `OPS:89`, `OPS:92-98`) |
| AC3 (ING-08) | Troca por origem numa transação e reconciliação com o manifesto | `OPS:193-200`; `CLI:160-163` compara tabelas, somas e relatório com a carga em banco vazio | ✅ PASS |
| AC4 (ING-06) | Para antes do `COPY` com arquivo, faltantes, extras e 1ª divergência; sem nenhuma coluna esperada, cita só o arquivo | `ZIP:54-63`; `ZIP:94-96`; `ZIP:144-147` | ✅ PASS |
| AC5 (ING-06) | ZIP corrompido ou sem exatamente 1 CSV para, citando o arquivo | `ZIP:103-105`; `ZIP:166-169` `match="ruim.zip.*corrompido"`, 5 corrupções; `ZIP:191-192` (posição inválida) | ✅ PASS |
| AC6 (ING-09) | Não UTF-8: para sem inserir, citando o arquivo | `ZIP:114-118`; `ZIP:133-135` | ✅ PASS |
| AC7 (ING-08) | Pré-validação do lote, invalidação confirmada de `carga` e `base`, publicação só no sucesso | `CLI:283-287` (12 variantes, banco igual); `CLI:307`; `CLI:323`; `CLI:177-184` | ✅ PASS |

### P1: Amostra reproduzível por hash

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (AMO-01) | Fórmula md5; entra se `bucket < 100 × pct` | `tests/unit/test_amostra.py:7-12`, `:21-23` (999 entra, 1000 não); `OPS:108-110` | ✅ PASS |
| AC2 (AMO-02) | SQL igual ao Python | `SCH:40-41` | ✅ PASS |
| AC3 (AMO-03) | 10% contida em 20% | `tests/unit/test_amostra.py:31` | ✅ PASS |
| AC4 (AMO-04) | `pct`, sal e códigos por base no CSV | `QUA:273-274`; `QUA:288-289` | ✅ PASS |
| AC5 (AMO-05) | Fora de 1 a 100: código ≠ 0 antes de escrever | `CLI:296-299` | ✅ PASS |

### P1: Cadastro limpo e classe da entidade

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (LIM-01) | Remove linhas iguais nas 11 colunas de origem e conta | `CAD:53`; `CAD:68-69` (cada coluna isolada); `CAD:86-88` (texto de origem) | ✅ PASS |
| AC2 (LIM-02) | `00*` vira `NULL` e é contada | `CAD:109-117` | ✅ PASS |
| AC3 (LIM-03) | `pj` > `caridade` > `pf`, com contagens | `CAD:135-141` | ✅ PASS |
| AC4 (LIM-01) | Mantém linhas que diferem | `CAD:54-58`; `CAD:143` | ✅ PASS |
| AC5 (LIM-03) | `entidades` com uma linha por código da amostra | `CAD:135-140`; `CLI:124` | ✅ PASS |

### P1: Checagens de qualidade

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (QUA-01) | ≥ 100 pares e fração ≥ 0,90, senão para | `QUA:95-96` (0,95 e 0,90); `QUA:106`; `QUA:123-126` (0,80; 0,89; 50, 99 e 0 pares) | ✅ PASS |
| AC2 (QUA-02) | Máximo nulo ou < 2026-11-30 para; sucesso registra os extremos; arquivo sem linha carregada para, citando o arquivo | `QUA:139`; `QUA:150-152`; `CLI:181-182`; `CLI:334-336` | ✅ PASS |
| AC3 (QUA-03) | Códigos, ligados e percentual, no total e nas 5 janelas, com AD-008; duração fora do CSV | `QUA:159-166`; `QUA:188-189`; `QUA:213-216`; `QUA:230-231`; `CLI:117-119` | ✅ PASS |
| AC4 (QUA-04) | Título sem família para antes do `DELETE`, com arquivo e nomes | `OPS:145-147`; `QUA:240-243` | ✅ PASS |
| AC5 (QUA-05) | Fração de Selic com valor zero | `QUA:255` `== 0.75` | ✅ PASS |
| AC6 (QUA-06) | Fora do domínio: contada e não carregada | `OPS:167-171` | ✅ PASS |

### P1: Fundação do repositório

A matriz de testes de `tasks.md` não exige teste para a camada de infraestrutura. Nos ACs 2, 3, 5 e 6 a evidência é o arquivo.

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| AC1 (INF-01) | `--help` lista os comandos de AD-003 | `tests/unit/test_cli.py:28` `set(COMANDOS) <= linhas` | ✅ PASS |
| AC2 (INF-02) | Makefile só delega | `Makefile:5-13` | ✅ PASS (inspeção) |
| AC3 (INF-03) | CI com lint, formatação e testes em `postgres:17` | `.github/workflows/ci.yml:3-5`, `:16-17`, `:33-37`; execução verde em `d79c380` | ✅ PASS (inspeção e execução) |
| AC4 (INF-04) | Teste falha listando arquivos proibidos | `tests/unit/test_politica_arquivos.py:22`, `:33` | ✅ PASS |
| AC5 (INF-05) | Aleatoriedade recebe `SEED = 42` | `tests/unit/test_config.py:53`; nenhuma função desta feature usa aleatoriedade | ✅ PASS (sem uso ainda) |
| AC6 (INF-06) | `.env.example` documenta `DATABASE_URL` | `.env.example:4` | ✅ PASS (inspeção) |

**Status**: ✅ 34 de 34 ACs com o resultado da spec e teste. Nenhum spec-precision gap aberto.

---

## Dados reais (T13)

Carga de 2026-12-22 com `--pct 10`, conferida sem usar o CSV como fonte. O SQL e o Python são do Verifier; as sessões do banco foram só de leitura.

| Checagem | Recontagem independente | CSV ou banco | Result |
| -------- | ----------------------- | ------------ | ------ |
| Arquivos no disco | 14 ZIPs, 1.684.741.877 bytes; sha256 e tamanho recalculados | Iguais ao manifest | ✅ |
| Linhas por arquivo | `count(*)` por `arquivo_origem` nas 2 tabelas | 14 de 14 iguais ao CSV | ✅ |
| Amostra, operações de 2023 | `hashlib` sobre as 10.391.664 linhas do ZIP: 1.034.471 linhas e 208.736 códigos (10,01% dos códigos) | Iguais à tabela | ✅ |
| Amostra, cadastro de 2019 | `hashlib` sobre as 4.271.324 linhas do ZIP: 426.680 linhas e 321.863 códigos (9,99% dos códigos) | Iguais à tabela | ✅ |
| QUA-01 | `C` mais caro em 19.766 de 20.155 pares: 0,9807 | 0.9807, 20155 pares | ✅ |
| QUA-02 | Operações de 2023-01-02 a 2026-11-30 | 2026-11-30 | ✅ |
| QUA-03, total | 595.775 de 613.184: 97,1609% | Igual | ✅ |
| QUA-03, janela (2024-05-31, 2025-05-31] | 230.202 de 238.128 | Igual | ✅ |
| QUA-03, janela (2025-05-31, 2026-05-31] | 249.645 de 258.655 | Igual | ✅ |
| QUA-05 | 100% das operações do Selic com preço zero, nenhuma nas outras famílias; valor da operação sempre positivo | 1.0 | ✅ |
| Classes, refeitas do cadastro bruto | `pf` 3.586.780, `pj` 75.588, `caridade` 24.539; todos os códigos com a mesma classe em `entidades` | Iguais | ✅ |
| Duplicatas | 6.944.428 linhas brutas menos 6.842.508 textos distintos: 101.920 | Igual | ✅ |
| `metadados_pipeline` | `pct` 10, cobertura de 2023-01-01 a 2026-11-30, `versao_carga` igual a `versao_etapa("carga")` da árvore atual, manifesto igual ao arquivo | Etapa `carga` publicada; staging vazia | ✅ |

Não conferido: a repetição idêntica das duas cargas, os tempos e os cortes do portal, que são registro do autor. A repetição tem teste sintético (`CLI:117-122`).

**Premissa da spec contrariada**: o ZIP do cadastro de 2021 tem `last_modified` de 2026-05-03; os outros 13 arquivos são de 2026-12-05. A spec diz que todos os anuais foram atualizados em 2026-12-05. O cadastro de 2021 pode ser um retrato cerca de sete meses mais antigo. Não bloqueia a T13; o efeito não foi investigado.

**AD-008 no CSV**: 97 linhas, só agregados, sem código de investidor e sem tempos. As seis taxas de ligação têm mais de 180 mil investidores no denominador. Em dois arquivos, `idade_00` fica abaixo de 100. É contagem de linhas por arquivo, pedida pelo LIM-02 e permitida pelo design 01 como checagem técnica. O usuário ainda não confirmou essa leitura (Handoff, pendência 3).

### Regra de classe

A evidência apoia a leitura do autor. Grupos com menos de 100 códigos foram omitidos.

| Grupo | Códigos | Com operações | Perfil |
| ----- | ------- | ------------- | ------ |
| `caridade`: gênero `N`, sem 1900 | 24.539 | 362 | Todos têm profissão e adesão em 2025 ou 2026; 74% são estudantes (4,5% das linhas na `pf`); 98% têm idade, com mediana de 18 |
| `pj` com gênero M ou F e outra adesão com data real | cerca de 63.100 | cerca de 14.900 | Todos têm profissão, quase todos têm idade (mediana 36). A própria linha de 1900 traz gênero M ou F |
| `pj` com gênero `N` e profissão "Não se aplica" | 12.418 | 101 | Nenhum tem outra data de adesão. Na `pf`, só 339 códigos trazem essa profissão |

- Os dois primeiros grupos têm perfil de pessoa física. Eles somam cerca de 88 mil códigos e quase todos os 2,5% de códigos com operações que ficam fora da `pf`.
- O terceiro é o único compatível com empresa, com uma ressalva: 99,9% dos códigos têm idade preenchida (mediana 39), o que uma empresa não teria. A base não permite dizer se a idade é do representante, nem separar empresa de entidade de caridade.
- O código segue a spec (LIM-03). Mudar a regra é decisão do usuário.

---

## Discrimination Sensor

Cópias temporárias com `PYTHONPATH` próprio. Cópia de controle sem mutação: **166 passed** em cada uma de 3 cópias simultâneas (sem `test_politica_arquivos.py`, que precisa de git), com `projeto_a.__file__` dentro da cópia. Limite de 30 s por execução.

Os mutantes M (rodada 1) e N (rodada 2) rodaram em `f0dd602`. Em `946c66f` rodaram os 5 sobreviventes e 14 novos (P). Em `d79c380` rodaram P04, P05, P11, P12 e 4 novos (Q), com os dois arquivos de teste alterados (controle: 62 passed). As linhas são as de `d79c380`; o alvo do N04 deixou de existir e o P06 o substitui.

| Mutation | File:line | Description | Killed? |
| -------- | --------- | ----------- | ------- |
| M01 | `download.py:114` | Ignora `last_modified` na reutilização | ✅ Killed |
| M02 | `download.py:118` | Não confere o sha256 local | ✅ Killed |
| M03 | `download.py:167` | Tamanho `==` → `>=` | ✅ Killed |
| M04 | `download.py:200` | Manifest gravado sem substituição atômica | ✅ Killed |
| M05 | `download.py:229` | Manifest parcial gravado a cada arquivo | ✅ Killed |
| M06 | `download.py:189` | Não apaga o `.part` (mesmo mutante que N10) | ✅ Killed |
| M07 | `carga.py:218` | Não invalida `base` | ✅ Killed |
| M08 | `carga.py:218` | Não invalida nada, só regrava no fim | ✅ Killed |
| M09 | `carga.py:187` | Não reconcilia `investidores_bruto` | ✅ Killed |
| M10 | `carga.py:190` | Reconcilia com as origens das duas bases | ✅ Killed |
| M11 | `carga.py:243` | Não confere a versão no fim | ✅ Killed |
| M12 | `carga.py:70` | `DELETE` em transação separada | ✅ Killed |
| M13 | `carga.py:133` | Aceita períodos inesperados no manifesto | ✅ Killed (sobrevivia na rodada 1) |
| M14 | `carga.py:258` | Duração dentro do CSV | ✅ Killed |
| M15 | `carga.py:158` | Último ano só pelo cadastro | ✅ Killed |
| M16 | `privacidade.py:7` | `<` → `<=` | ✅ Killed |
| M17 | `qualidade.py:139` | Suprime o valor e publica o detalhe | ✅ Killed |
| M18 | `qualidade.py:63` | Sem mínimo de pares | ✅ Killed |
| M19 | `qualidade.py:74` | Data máxima nula passa | ✅ Killed |
| M20 | `qualidade.py:99` | Supressão pelo numerador | ✅ Killed |
| M21 | `versoes.py:42` | Sem normalizar CRLF | ✅ Killed |
| M22 | `versoes.py:15` | `privacidade.py` fora do hash | ✅ Killed |
| M23 | `versoes.py:35` | Caminho fora do hash | ✅ Killed |
| M24 | `__main__.py:61` | Imprime o erro inteiro, com `DETAIL` | ✅ Killed |
| M25 | `__main__.py:33` | `DownloadError` fora dos erros conhecidos | ✅ Killed (sobrevivia na rodada 1) |
| M26 | `__main__.py:36` | `OSError` fora dos erros conhecidos | ✅ Killed (sobrevivia na rodada 1) |
| M27 | `__main__.py:38` | `psycopg.Error` fora dos erros conhecidos | ✅ Killed (sobrevivia na rodada 1) |
| M28 | `__main__.py:62` | Código de saída 0 no erro | ✅ Killed |
| M29 | `config.py:14` | `PCT_PADRAO = 20` | ✅ Killed (sobrevivia na rodada 1) |
| M30 | `config.py:8` | Id do dataset do cadastro errado | ✅ Killed (sobrevivia na rodada 1) |
| M31 | `download.py:19` | `package_show` → `package_list` | ✅ Killed (sobrevivia na rodada 1) |
| M32 | `db.py:49` | Compara o cabeçalho como conjunto | ✅ Killed |
| M33 | `db.py:99` | Expõe o contexto do `COPY` | ✅ Killed |
| M34 | `db.py:80` | `COPY` em `LATIN1` | ✅ Killed |
| M35 | `db.py:85` | Aceita dois CSVs | ✅ Killed |
| M36 | `010_tipar_operacoes.sql:18` | Limite da amostra `<` → `<=` | ✅ Killed |
| M37 | `010_tipar_operacoes.sql:15` | Não retira o `\r` do canal | ✅ Killed |
| M38 | `010_tipar_operacoes.sql:33` | Conta só valores negativos | ✅ Killed |
| M39 | `011_tipar_investidores.sql:23` | Carrega idade inválida | ✅ Killed |
| M40 | `011_tipar_investidores.sql:12` | Hash da linha sem a idade | ✅ Killed |
| M41 | `020_limpar_cadastro.sql:7` | Duplicata por código e data de adesão | ✅ Killed |
| M42 | `020_limpar_cadastro.sql:21` | `caridade` vence `pj` | ✅ Killed |
| M43 | `020_limpar_cadastro.sql:21` | `bool_or` → `bool_and` | ✅ Killed |
| M44 | `031_codigo_compra.sql:5` | `avg` → `min` | ✅ Killed |
| M45 | `031_codigo_compra.sql:8` | Inclui o Selic | ✅ Killed |
| M46 | `033_cobertura_ligacao.sql:8` | Início da janela inclusivo | ✅ Killed |
| M47 | `033_cobertura_ligacao.sql:8` | Conta qualquer operação como compra | ✅ Killed |
| M48 | `033_cobertura_ligacao.sql:10` | `JOIN` com `investidores` (duplica) | ✅ Killed |
| M49 | `035_familias.sql:2-5` | Ignora título nulo | ✅ Killed (sobrevivia na rodada 1) |
| M50 | `035_familias.sql:4` | QUA-04 sem o filtro da amostra | ✅ Killed |
| M51 | `001_schema.sql:9` | Staging sem `UNLOGGED` | ✅ Killed (sobrevivia na rodada 1) |
| M52 | `036_selic_preco_zero.sql:2` | Conta preço baixo como zero | ✅ Killed |
| M53 | `011_tipar_investidores.sql:12` | Hash sobre os valores tipados | ✅ Killed |
| N01 | `download.py:157` | Não compara o ETag na retomada | ✅ Killed |
| N02 | `download.py:159` | Não confere a posição do `Content-Range` | ✅ Killed |
| N03 | `download.py:180` | Progresso não zera as falhas | ✅ Killed |
| N04 | `download.py:180` | Qualquer byte conta como progresso | ✅ Killed (laço sem fim, 30 s) |
| N05 | `download.py:167` | Não confere o CRC | ✅ Killed |
| N06 | `download.py:177` | Retoma um arquivo já completo e errado | ✅ Killed |
| N07 | `download.py:151` | Não envia `If-Range` | ✅ Killed (sobrevivia na rodada 2) |
| N08 | `download.py:143` | Não apaga a sobra de outra execução | ❌ Survived (equivalente: sem ETag o arquivo é reaberto com `wb`) |
| N09 | `download.py:164` | `read1` → `read`: perde bytes antes do corte | ✅ Killed |
| N11 | `download.py:187` | Sem pausa entre tentativas | ✅ Killed |
| N12 | `download.py:162` | Junta bytes quando o servidor ignora `Range` | ✅ Killed |
| N13 | `download.py:167` | Não confere o tamanho | ✅ Killed |
| N14 | `download.py:223` | Manifest com estrutura errada não é tratado | ✅ Killed |
| N15 | `download.py:126` | `BadZipFile` escapa no download | ✅ Killed |
| N16 | `download.py:90` | `format` nulo da API | ✅ Killed (sobrevivia na rodada 2) |
| N17 | `download.py:151` | Retoma sem ETag conhecido | ✅ Killed |
| N18 | `download.py:160` | Não descarta os bytes depois da divergência | ✅ Killed |
| N19 | `db.py:51` | Cita a primeira linha sem cabeçalho | ✅ Killed |
| N20 | `db.py:102` | `zlib.error` escapa na carga | ✅ Killed |
| N21 | `db.py:101` | `BadZipFile` escapa na carga | ✅ Killed |
| N22 | `carga.py:230` | Ano sem linha válida é aceito | ✅ Killed |
| N23 | `carga.py:229` | Sem contagem por arquivo no log | ✅ Killed (sobrevivia na rodada 2) |
| N24 | `qualidade.py:133` | Relatório gravado direto no destino | ✅ Killed |
| N25 | `qualidade.py:145` | Não apaga o `.part` do relatório | ✅ Killed |
| N26 | `011_tipar_investidores.sql:10` | Idade `""` volta a ser inválida | ✅ Killed |
| N27 | `011_tipar_investidores.sql:10` | Idade de 4 dígitos aceita como nula, sem contar | ✅ Killed (sobrevivia na rodada 2) |
| N28 | `download.py:182` | Uma tentativa a mais | ✅ Killed |
| P01 | `download.py:179` | Não conta os recomeços | ✅ Killed |
| P02 | `download.py:182` | Sem o limite de recomeços | ✅ Killed |
| P03 | `download.py:182` | Sem o limite de falhas seguidas | ✅ Killed |
| P04 | `download.py:175` | 416 mantém os bytes | ✅ Killed |
| P05 | `download.py:175` | Qualquer erro HTTP descarta os bytes | ✅ Killed (sobrevivia na rodada 3) |
| P06 | `download.py:180` | Ficar parado conta como avanço | ✅ Killed |
| P07 | `download.py:126` | `RuntimeError` escapa no download | ✅ Killed |
| P08 | `download.py:174` | `stat` sem o `.part` existir | ✅ Killed |
| P09 | `download.py:157` | Não compara o ETag | ✅ Killed |
| P10 | `download.py:155` | Primeiro pedido conta como recomeço | ✅ Killed |
| P11 | `db.py:104` | `RuntimeError` escapa na carga | ✅ Killed |
| P12 | `db.py:105` | `OSError` escapa na carga | ✅ Killed (sobrevivia na rodada 3) |
| P13 | `download.py:160` | Não descarta os bytes depois da divergência | ✅ Killed |
| P14 | `download.py:167` | Não confere o CRC | ✅ Killed |
| Q01 | `db.py:106` | `UnicodeDecodeError` escapa na carga | ✅ Killed |
| Q02 | `download.py:126` | `UnicodeDecodeError` escapa no download | ✅ Killed |
| Q03 | `db.py:110` | Mensagem volta a trazer o texto do `zipfile` | ✅ Killed |
| Q04 | `db.py:110` | `from None` → `from erro` | ❌ Survived (lacuna de teste: `ZIP:181-182` só olha a mensagem, não o encadeamento) |

**Sensor depth**: P0-full (integridade de dados)
**Result**: 96/98 killed, 2 survived — PASS ✅. N08 é equivalente. Q04 é uma lacuna de teste que não bloqueia: nenhum AC depende dela, e a CLI imprime só a mensagem (`__main__.py:59-61`).

---

## Interactive UAT Results

Não se aplica: a feature não tem interface de usuário.

---

## Code Quality

| Principle | Status |
| --------- | ------ |
| Minimum code | ✅ |
| Surgical changes | ✅ |
| No scope creep | ✅ |
| Matches patterns | ✅ |
| Spec-anchored outcome check | ✅ |
| Per-layer Coverage Expectation met | ✅ |
| Every test maps to a spec requirement | ✅ |
| Documented guidelines followed: PRD RNF03 e RNF04, AD-001, matriz de `tasks.md` | ✅ |

---

## Edge Cases

- [x] Mesmo código em dois arquivos anuais com linhas idênticas: `CAD:53`
- [x] Código com linha de 1900 e outra normal vira `pj`: `CAD:135-140`
- [x] Valor da Operação zero ou negativo mantido e contado: `OPS:179-184`
- [x] Operações fora de `ANOS_OPERACOES` ignoradas: `D:107-109` (2022 e 2027)
- [x] Disco cheio apaga o temporário e sai com código ≠ 0: `D:252-254`, `tests/unit/test_cli.py:54-57`. Falha ao criar o `.part`: `D:359`
- [x] Canal lido sem `\r`: `OPS:164-171`; CSV com `\r\n` em `ZIP:44`

---

## Gate Check

- **Gate command**: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- **Result**: 172 passed, 0 failed, 0 skipped; ruff sem erros; 47 arquivos formatados
- **Test count before feature**: 0
- **Test count after feature**: 172 (134 na rodada 1, 161 na rodada 2, 168 na rodada 3)
- **Delta**: +172. Nenhum teste removido ou enfraquecido; `D:228-231` passou de 3 para 4 pedidos por causa do novo AC3
- **Skipped tests**: nenhum
- **Failures**: nenhuma

---

## Fix Plans

Nenhuma correção de código. Fix 1 (erro HTTP na retomada) e Fix 2 (`OSError` na carga) da rodada 3 foram fechados em `d79c380` por `D:341-344` e `ZIP:191-192`.

### Antes do commit final

- **Versionar `reports/qualidade_carga.csv`**: último item da T13. O Handoff também diz "Uncommitted files: none".
- **Arredondar uma contagem no Handoff de `STATE.md`** (Minor, AD-008): os tamanhos exatos dos dois grupos `pj`, subtraídos do total de `pj` do CSV, revelam o tamanho de um grupo com menos de 100 códigos. Basta escrever "cerca de 63 mil".

### Lacuna de teste que não bloqueia

- **Q04** (Cosmetic): conferir também `erro.value.__cause__ is None` em `ZIP:179-182`. O `from None` evita que um traceback mostre bytes do CSV (AD-008). Versão: não, só `tests/`.

### Observações sem correção obrigatória

Mantidas por decisão do autor. Na carga real nenhuma se manifestou:

- Gênero, situação da conta ou "operou 12 meses" com mais de um caractere param a carga (`001_schema.sql:55`, `:61-62`), e o erro não cita arquivo nem coluna. A carga real terminou.
- Uma linha de 1900 com idade inválida sai antes da classificação, e o código vira `pf` se tiver outra linha válida (`011_tipar_investidores.sql:23`). O relatório real traz 0 idades inválidas.
- Linha com código vazio some sem contagem (`010_tipar_operacoes.sql:18`). Os 14 ZIPs têm 0 linhas assim.
- Dois recursos com o mesmo nome de arquivo se sobrescrevem no download. A carga barra o lote (`carga.py:170`). O manifest real tem 14 nomes distintos.

Cosméticas:

- O manifest só é gravado no fim, como pede o AC4. Se a primeira execução falha no último arquivo, a seguinte baixa todos de novo.
- A regra de contagem só na amostra (Carga AC2) registra o que o código já fazia. O usuário deve confirmá-la.

---

## Requirement Traceability Update

O Verifier não altera `spec.md`. O autor já marcou os 30 requisitos como Verified; a evidência confirma:

| Requirement | Previous Status | New Status |
| ----------- | --------------- | ---------- |
| ING-01 a ING-10 | In Tasks | ✅ Verified |
| AMO-01 a AMO-05 | In Tasks | ✅ Verified |
| LIM-01 a LIM-03 | In Tasks | ✅ Verified |
| QUA-01 | In Tasks | ✅ Verified, também nos dados reais: 0,9807 em 20.155 pares |
| QUA-02 | In Tasks | ✅ Verified, também nos dados reais: máximo 2026-11-30 |
| QUA-03 | In Tasks | ✅ Verified, também nos dados reais: 97,1609% (595.775 de 613.184) |
| QUA-04 a QUA-06 | In Tasks | ✅ Verified |
| INF-01 a INF-06 | In Tasks | ✅ Verified |

---

## Summary

**Overall**: ✅ PASS condicionado ao commit de `reports/qualidade_carga.csv`

**Spec-anchored check**: 34/34 ACs com o resultado da spec | 0 spec-precision gaps abertos
**Sensor**: 96/98 mutations killed (1 equivalente, 1 lacuna de teste que não bloqueia)
**Gate**: 172 passed; CI verde em `d79c380`
**Dados reais**: todas as contagens refeitas batem com o CSV e o banco

**What works**: download com retomada, carga, amostra, cadastro, checagens e fundação, com dados sintéticos e reais.

**Issues found**: nenhum defeito de código. Falta versionar o relatório e arredondar uma contagem no Handoff. O arquivo de 2021 do cadastro contraria uma premissa da spec.

**Next steps**: fazer o commit de `reports/` e das specs. O usuário decide a regra de classe antes da feature 02.
