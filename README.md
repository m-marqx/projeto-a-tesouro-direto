# Projeto A — risco de abandono de investidores do Tesouro Direto

## Resumo executivo

O modelo escolhido, a regressão logística, ordena os investidores do Tesouro Direto pelo risco de parar de comprar melhor do que a regra simples de olhar há quanto tempo cada um não compra (a recência). No teste, com dados que o modelo nunca viu, o PR-AUC foi 0,869 na regressão logística e 0,815 na recência: diferença de 0,054, com intervalo de confiança (IC) de 95% de 0,052 a 0,056. Contatando os 10% de maior risco, o modelo alcança 14,4% de todos os que vão parar; um sorteio alcançaria 10%. Fontes: [`metricas_teste.csv`](reports/metricas_teste.csv), [`diferencas_teste.csv`](reports/diferencas_teste.csv) e [`captura.csv`](reports/captura.csv).

**O problema.** Um banco ou uma corretora quer agir antes que o cliente pare de investir, mas só consegue falar com uma parte da base. O projeto estima, numa data de corte, a chance de cada investidor que comprou nos últimos 12 meses não fazer nenhuma compra nos 6 meses seguintes. Isso é o que aqui se chama **abandono**.

**O que o resultado permite.** Escolher melhor quem contatar primeiro. O ganho sobre a recência é pequeno, mas o IC dele exclui zero: com 10% da base contatada, 14,4% dos abandonos contra 13,2%. O abandono é comum (65,0% no teste), então nenhum método alcançaria mais do que 15,4% deles com 10% dos contatos. Fontes: [`captura.csv`](reports/captura.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

**O que ele não permite.** Prever quantos vão parar, porque as probabilidades saem baixas demais. Também não diz por que alguém para, nem se um contato evitaria isso. Veja as [limitações](#limitações).

## Desenho temporal

O modelo só pode usar o que se sabia na data do corte. Cada corte tem 12 meses de histórico, de onde saem as variáveis, e 6 meses de alvo, em que se observa quem voltou a comprar.

![Linha do tempo dos cinco cortes, com 12 meses de histórico e 6 meses de alvo](reports/figuras/cortes.png)

| Corte | Papel | Histórico | Alvo | Investidores | Taxa de abandono |
| --- | --- | --- | --- | ---: | ---: |
| 31/05/2024 | treino | 01/06/2023 a 31/05/2024 | 01/06/2024 a 30/11/2024 | 175.668 | 62,9% |
| 30/11/2024 | treino | 01/12/2023 a 30/11/2024 | 01/12/2024 a 31/05/2025 | 191.915 | 59,7% |
| 31/05/2025 | treino | 01/06/2024 a 31/05/2025 | 01/06/2025 a 30/11/2025 | 230.190 | 65,8% |
| 30/11/2025 | validação | 01/12/2024 a 30/11/2025 | 01/12/2025 a 31/05/2026 | 239.654 | 61,3% |
| 31/05/2026 | teste | 01/06/2025 a 31/05/2026 | 01/06/2026 a 30/11/2026 | 249.641 | 65,0% |

Fontes: [`populacao_cortes.csv`](reports/populacao_cortes.csv); as datas saem de [`cortes.py`](src/projeto_a/cortes.py).

- **Treino:** os modelos aprendem.
- **Validação:** um deles é escolhido, e se decide se as probabilidades precisam de ajuste.
- **Teste:** o resultado é medido uma vez. A escolha foi registrada antes, e [`teste_registro.json`](reports/teste_registro.json) guarda o contexto da avaliação: dados, código e modelos.

## Dados e amostra

**Fontes.** Duas bases públicas do [Tesouro Transparente](https://www.tesourotransparente.gov.br/): o cadastro de investidores e as operações de 2023 a 2026. As duas identificam cada pessoa só por um código. [`manifest_dados.json`](reports/manifest_dados.json) lista os 14 arquivos usados, com data e sha256. Os dados seguem a ODbL ([licença](#licença)).

**Amostra.** São 10% dos códigos, sorteados por uma função fixa (hash): a mesma pessoa entra ou fica de fora em qualquer máquina. São 613.184 investidores com operações. Só pessoas físicas entram no modelo.

**Ligação entre as bases.** 97,2% dos códigos com operações existem no cadastro. Entre os compradores do histórico de cada corte, são de 96,5% a 96,7%. Quem não tem cadastro fica fora do modelo.

**Qual código é a compra.** Os metadados descrevem as operações do ponto de vista do Tesouro, o que faria de `V` a compra do investidor. Os preços mostram o contrário. O investidor compra pelo preço mais alto e vende pelo mais baixo, e em 98,1% de 20.155 comparações do mesmo título no mesmo dia o preço de `C` é o maior. O projeto usa `C` como compra e repete essa checagem a cada carga.

Fonte desta seção: [`qualidade_carga.csv`](reports/qualidade_carga.csv).

## Resultados

### Comparação dos modelos

Foram comparadas uma regra e duas famílias de modelo: a **recência**, que ordena pelos dias desde a última compra; a **regressão logística**; e o **gradient boosting**, que combina muitas árvores de decisão.

Na validação, o gradient boosting teve PR-AUC de 0,867, a regressão logística 0,863 e a recência 0,818. A regra definida antes escolhe o modelo mais simples a até 0,005 do melhor, e por isso ficou a regressão logística. Fonte: [`validacao.csv`](reports/validacao.csv).

No teste, com o IC de 95% entre colchetes:

| Modelo | PR-AUC | ROC-AUC | Brier (menor é melhor) |
| --- | --- | --- | --- |
| Recência | 0,815 [0,813; 0,817] | 0,744 [0,741; 0,746] | 0,188 [0,187; 0,189] |
| **Regressão logística (escolhida)** | 0,869 [0,867; 0,871] | 0,810 [0,808; 0,812] | 0,163 [0,163; 0,164] |
| Gradient boosting | 0,872 [0,871; 0,874] | 0,816 [0,814; 0,818] | 0,159 [0,158; 0,159] |

| Diferença | PR-AUC | ROC-AUC | Brier |
| --- | --- | --- | --- |
| **Regressão logística − recência (principal)** | 0,054 [0,052; 0,056] | 0,066 [0,065; 0,068] | −0,025 [−0,025; −0,024] |
| Gradient boosting − recência | 0,058 [0,056; 0,059] | 0,072 [0,071; 0,073] | −0,030 [−0,030; −0,029] |
| Gradient boosting − regressão logística | 0,004 [0,003; 0,004] | 0,006 [0,005; 0,006] | −0,005 [−0,005; −0,005] |

Nenhum dos intervalos das diferenças inclui zero. O gradient boosting ficou um pouco acima também no teste, mas a escolha não muda depois de ver o teste. Quem ordenasse ao acaso teria PR-AUC igual à taxa de abandono, 0,650. Fontes: [`metricas_teste.csv`](reports/metricas_teste.csv), [`diferencas_teste.csv`](reports/diferencas_teste.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

### Captura: quantos abandonos cada lista de contatos alcança

![Captura dos três modelos com 5%, 10%, 20% e 30% da base, com a linha do acaso](reports/figuras/captura.png)

| Base contatada | Recência | Regressão logística | Gradient boosting | Máximo possível | Lift da regressão logística |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5% | 6,7% | 7,3% | 7,3% | 7,7% | 1,45 |
| 10% | 13,2% | 14,4% | 14,4% | 15,4% | 1,44 |
| 20% | 26,3% | 28,1% | 28,2% | 30,8% | 1,41 |
| 30% | 38,9% | 41,2% | 41,4% | 46,1% | 1,37 |

Com 10% dos contatos, 93,4% das pessoas da lista da regressão logística de fato pararam de comprar. Fonte: [`captura.csv`](reports/captura.csv).

### Calibração: a probabilidade pode ser lida como chance real?

![Probabilidade prevista contra abandono observado, por décimo da base, nos três modelos](reports/figuras/calibracao.png)

Não com precisão. A regressão logística prevê 60,0% de abandono no teste, e o observado foi 65,0%. O desvio passa de 0,05 nos décimos 2 a 6, com máximo de 0,088 no terceiro.

A decisão de ajustar as probabilidades foi tomada na validação: algum décimo desviava mais de 0,05, e o modelo escolhido foi recalibrado com os dados da validação. No teste o abandono foi mais alto do que na validação (65,0% contra 61,3%), e o desvio voltou. Uma parte pode vir de um mês sem operações na fonte ([limitações](#limitações)). O modelo não foi ajustado de novo, porque isso usaria o teste para melhorar o próprio resultado. A ordem dos investidores não depende desse ajuste: use a probabilidade para ordenar, não para prever totais. Fontes: [`calibracao.csv`](reports/calibracao.csv), [`validacao.csv`](reports/validacao.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

### Estabilidade: a vantagem se repete em outras datas?

![PR-AUC da recência e da regressão logística em cada corte, com a taxa de abandono](reports/figuras/estabilidade.png)

A regressão logística fica acima da recência nos quatro cortes em que os dois foram comparados. No primeiro corte só há recência, porque não existe corte anterior para treinar. O ROC-AUC caiu da validação para o teste: de 0,821 para 0,810 na regressão logística e de 0,767 para 0,744 na recência. Fonte: [`estabilidade.csv`](reports/estabilidade.csv).

### O que pesa na previsão

As quatro variáveis de maior peso são os dias com compra nos últimos 3 meses, os dias desde a última compra, o valor comprado em 12 meses e os dias com compra em 12 meses. Embaralhar a primeira derruba o PR-AUC em 0,029; UF e uso do homebroker quase não pesam. Peso não é causa. Fonte: [`importancia.csv`](reports/importancia.csv).

### Auditoria: o modelo trata os grupos do mesmo jeito?

Gênero, idade e região não entram no modelo; servem só para esta conferência. A coluna "alcançados" é a parte dos abandonos do grupo que está entre os 20% de maior risco da base.

| Grupo | Investidores | Abandono observado | Previsto | Alcançados | Diferença relevante |
| --- | ---: | ---: | ---: | ---: | --- |
| Mulheres | 71.729 | 61,5% | 56,6% | 17,4% | sim |
| Homens | 177.785 | 66,4% | 61,4% | 32,1% | sim |
| Menos de 25 anos | 35.591 | 73,3% | 70,5% | 43,1% | sim |
| 25 a 34 anos | 65.915 | 68,6% | 63,1% | 32,5% | sim |
| 35 a 44 anos | 71.915 | 62,3% | 57,4% | 25,4% | não |
| 45 a 59 anos | 53.186 | 60,8% | 55,5% | 20,9% | sim |
| 60 anos ou mais | 20.855 | 61,3% | 53,5% | 10,3% | sim |
| Idade ignorada | 2.179 | 50,7% | 55,6% | 17,1% | sim |
| Centro-Oeste | 19.578 | 67,2% | 62,3% | 32,4% | não |
| Nordeste | 37.752 | 67,5% | 63,1% | 34,4% | sim |
| Norte | 10.491 | 72,6% | 67,9% | 42,1% | sim |
| Sudeste | 143.623 | 63,5% | 58,3% | 24,7% | sim |
| Sul | 38.159 | 65,2% | 60,1% | 27,6% | sim |
| Região ignorada | suprimido | suprimido | suprimido | suprimido | suprimido |

"Relevante" quer dizer que o previsto se afasta do observado em mais de 0,05, ou que os alcançados do grupo se afastam em mais de 0,05 do total, que é 28,1%. Isso ocorre em 11 dos 13 grupos publicados.

- **Alcance desigual.** Uma lista única dos 20% de maior risco alcança 32,1% dos homens que param e 17,4% das mulheres; 43,1% dos menores de 25 anos e 10,3% de quem tem 60 ou mais. Parte disso vem de taxas de abandono diferentes, mas não tudo: mulheres e pessoas de 60 anos ou mais que param recebem riscos mais baixos. Quem usar a lista precisa decidir se aceita isso ou se separa vagas por grupo.
- **Probabilidade baixa demais.** O modelo subestima o abandono em 12 dos 13 grupos, como no total. O maior desvio, 0,078, é o de 60 anos ou mais.
- **Grupo suprimido.** Grupos com menos de 100 investidores saem sem números. Por isso as taxas por região têm 3 casas e não trazem a contagem de abandonos.

Fontes: [`auditoria.csv`](reports/auditoria.csv) e [`captura.csv`](reports/captura.csv).

### Hipóteses

**Canal de compra.** Quem compra mais pelo homebroker, o canal das corretoras, para mais do que quem compra pelo site do Tesouro: 66,3% contra 51,9% no corte de 31/05/2025, o principal. A diferença é de 14,4 pontos percentuais, com IC de 95% de 13,3 a 15,5. O sentido é o mesmo nos outros dois cortes de treino, com 21,3 e 19,5 pontos. Os dois públicos são diferentes, então isso não prova que o canal causa a diferença. Fonte: [`hipotese_canal.csv`](reports/hipotese_canal.csv).

**Primeiro título e segunda compra.** O tempo até a segunda compra muda com o primeiro título. Depois de 180 dias, 77,4% de quem começou por Renda+ ou Educa+ ainda não tinha comprado de novo, contra 63,8% no Prefixado, 55,4% no IPCA+, 47,4% no Selic e 47,3% em quem começou com vários títulos. O teste de log-rank rejeita que as curvas sejam iguais (estatística 4.061,7, com 4 graus de liberdade). Fontes: [`km_sobrevivencia.csv`](reports/km_sobrevivencia.csv) e [`km_logrank.csv`](reports/km_logrank.csv).

![Percentual sem nova compra em 30, 90, 180 e 365 dias, por primeiro título, com IC de 95%](reports/figuras/km.png)

## Limitações

- **Um só teste.** O IC mede a variação entre investidores, não entre semestres. Outro semestre pode dar um resultado fora do intervalo.
- **Entradas do registro.** O corte de teste foi avaliado uma única vez: [`teste_registro.json`](reports/teste_registro.json) tem uma entrada, sem avaliações extras.
- **Falta um mês na fonte.** O arquivo de operações de 2026 não tem nenhuma operação em julho, um mês dentro do período do alvo do teste. Quem só voltou a comprar em julho aparece como abandono. Isso aumenta a taxa de abandono do teste e pode explicar parte da diferença entre o previsto e o observado; o tamanho do efeito no teste não foi medido. Os três modelos foram avaliados com o mesmo alvo.
- **Probabilidades baixas demais.** O desvio no teste passa de 0,05 e chega a 0,088, mesmo com a recalibração feita na validação. Fonte: [`calibracao.csv`](reports/calibracao.csv).
- **Cadastro de uma data só.** O cadastro é uma foto do dia da extração. A maior parte dos arquivos é de 05/12/2026 e o de 2021 é de 03/05/2026 ([`manifest_dados.json`](reports/manifest_dados.json)). UF e profissão podem ter mudado desde o corte. Situação da conta e "operou em 12 meses" ficam fora do modelo, porque revelariam o futuro.
- **Histórico de vencimentos.** As operações começam em 2023, e todos os cortes usam os mesmos 17 meses de compras para calcular o valor a vencer ([`teste_registro.json`](reports/teste_registro.json)). Um título comprado antes disso não aparece. No treino e na validação, nenhuma compra da janela vencia nos 6 meses seguintes, então essa variável vale zero para todos e não ajuda o modelo. A parte de títulos desconhecidos também é sempre zero.
- **Vencimento sem recompra.** Quem recebe o dinheiro de um título vencido e não compra outro conta como abandono, como qualquer outro. O modelo não separa os dois casos.
- **Janela de 6 meses.** É uma escolha. Quem compra uma vez por ano aparece como abandono em metade do tempo.
- **Participação de cada título.** A parte de cada título nas compras usa só os valores positivos. Uma compra com valor negativo na fonte conta como zero, porque uma participação negativa não faria sentido. Os totais em reais mantêm o sinal original.
- **Só códigos com cadastro.** Quem não tem cadastro fica fora do modelo e abandona menos: no teste, 53,4%, contra 65,0% dos demais. O resultado não vale para esse grupo. Fonte: [`populacao_cortes.csv`](reports/populacao_cortes.csv).
- **Amostra de 10%.** Os números descrevem a amostra. A base completa não foi processada.
- **Código de compra inferido.** Usar `C` como compra contraria a leitura literal dos metadados e se apoia nos preços ([`qualidade_carga.csv`](reports/qualidade_carga.csv)).
- **Sem relação causal.** O modelo aponta quem tende a parar. Não mostra o motivo nem o efeito de uma ação de retenção, que só um experimento mediria.
- **Grupos pequenos.** Grupos com menos de 100 investidores têm os resultados suprimidos, nos arquivos, nas figuras e neste texto.
- **Exterior.** Todas as linhas do cadastro têm país Brasil, então os dados não identificam investidores que moram fora.

## Como reproduzir

Você precisa de Python 3.12, [uv](https://docs.astral.sh/uv/) (que instala o Python certo sozinho) e PostgreSQL 16 ou mais recente. O download tem cerca de 1,7 GB.

1. Clone o repositório e instale as dependências com `uv sync --locked`.
2. Crie um banco vazio no PostgreSQL.
3. Copie `.env.example` para `.env` e preencha `DATABASE_URL` com o endereço desse banco.
4. Rode `make all`. Sem `make`, como no Windows, rode `uv run python -m projeto_a all`, que é o que o `make all` chama.

O comando baixa os dados, carrega a amostra, cria as variáveis, testa as hipóteses, treina, avalia e gera as figuras. Os relatórios só são trocados se todas as etapas derem certo.

**Tempo.** Nesta amostra, todas as etapas depois do download levaram 642,0 segundos (menos de 11 minutos) no computador do autor. As mais longas foram `carregar`, com 278,6, e `avaliar-teste`, com 255,3. O download depende do portal. Fonte: [`tempos.csv`](reports/tempos.csv).

**Conferir com os mesmos arquivos.** Os resultados só se repetem com os mesmos dados, e o portal troca os arquivos todo mês sem guardar os antigos. Compare o sha256 dos seus arquivos com [`manifest_dados.json`](reports/manifest_dados.json). Se já tiver os ZIPs e o `manifest.json` em `data/raw/`, rode sem baixar de novo:

```
uv run python -m projeto_a all --sem-download
```

O programa calcula uma identidade da avaliação e a compara com a de [`teste_registro.json`](reports/teste_registro.json). Entram nela:

- o sha256 de cada arquivo de dados, a amostra e o calendário de cortes;
- três versões do código, da carga, da base e da modelagem, calculadas dos arquivos de cálculo e das dependências fixadas em `uv.lock`;
- os três modelos e os parâmetros deles.

A identidade precisa ser exatamente igual. Já as métricas podem variar até 1e-4 em valor absoluto (`atol=1e-4`, `rtol=0`), por diferenças de arredondamento entre máquinas; contagens e campos vazios precisam ser iguais. Datas de execução, documentação e figuras não mudam a identidade.

**Usar dados mais novos.** Com outros arquivos, mesmo que só o período do teste tenha mudado, a identidade é outra e o programa se recusa a avaliar o teste de novo. Isso protege o resultado: repetir o teste até gostar do número o invalidaria. Na sua própria cópia, autorize uma nova avaliação, que fica registrada ao lado da anterior:

```
uv run python -m projeto_a all --nova-avaliacao
```

O registro cita o commit `456c001`, que fixou a escolha do modelo antes da avaliação. Os pull requests foram unidos com rebase, que troca o hash dos commits; por isso o `main` pode ter o mesmo conteúdo com outro hash.

## Glossário

- **PR-AUC:** nota de 0 a 1 para uma lista ordenada por risco. É alta quando o topo da lista tem muitos abandonos e poucos enganos. Ordenar ao acaso dá a própria taxa de abandono.
- **ROC-AUC:** chance de o modelo dar risco maior a alguém que parou do que a alguém que continuou, sorteando um de cada. Ao acaso, dá 0,5.
- **Brier:** erro médio, ao quadrado, entre a probabilidade prevista e o que aconteceu. Quanto menor, melhor.
- **Calibração:** se o modelo diz 70% para um grupo, cerca de 70 em cada 100 deveriam parar. Calibrar é aproximar as duas coisas.
- **Captura:** de todos os que vão parar, a parte que está na lista de contatos.
- **Lift:** quantas vezes a lista do modelo é melhor do que uma lista sorteada do mesmo tamanho.
- **Intervalo de confiança (IC):** faixa de valores compatíveis com os dados. Se o IC de uma diferença não inclui zero, o acaso da amostra dificilmente a explica.
- **Bootstrap:** jeito de calcular o IC. Sorteia-se a base muitas vezes, com repetição, e se refaz a conta em cada sorteio. Aqui foram 1.000 sorteios ([`metricas_teste.csv`](reports/metricas_teste.csv)).
- **Corte:** a data em que o modelo "para o relógio". Só usa o que veio antes e tenta prever o que vem depois.
- **Vazamento:** erro de deixar o modelo ver informação do futuro. O resultado parece ótimo e não se repete na prática.
- **Kaplan-Meier:** método que estima, dia a dia, a parte das pessoas que ainda não fez algo, contando também quem foi observado por pouco tempo.
- **Log-rank:** teste que compara curvas de Kaplan-Meier e diz se a diferença entre os grupos pode ser acaso.

## Estrutura do repositório

| Caminho | Conteúdo |
| --- | --- |
| [`src/projeto_a/`](src/projeto_a/) | Código: download, carga, cortes, modelos, avaliação, figuras e linha de comando |
| [`sql/`](sql/) | Limpeza, população, alvo e variáveis, em SQL |
| [`reports/`](reports/) | Resultados agregados em CSV, registro do teste, manifesto dos dados e figuras |
| [`notebooks/`](notebooks/) | Leitura comentada dos resultados, só a partir dos CSVs |
| [`tests/`](tests/) | Testes unitários, de integração e do pipeline inteiro, com dados sintéticos |
| [`.specs/`](.specs/) | Decisões do projeto e especificação de cada etapa |

## Licença

**Dados.** Contém informações de [Investidores do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741) e de [Operações do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/78739a33-4d2f-4e35-88fd-65f1ccbe81c4), publicadas no Tesouro Transparente e disponibilizadas aqui sob a [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). Este é o aviso pedido pela seção 4.3 da licença.

Nenhum dado em nível de investidor é versionado. O código deste repositório é o método que gera a base derivada a partir das fontes, como permite a seção 4.6(b) da ODbL.

**Código.** Licença [MIT](LICENSE).
