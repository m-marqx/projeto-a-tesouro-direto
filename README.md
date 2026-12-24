# Previsão de abandono de investidores do Tesouro Direto

## Resumo executivo

O modelo escolhido, a regressão logística, ordena os investidores do Tesouro Direto pelo risco de parar de comprar melhor do que a regra simples de olhar há quanto tempo cada um não compra (a recência). No teste, um semestre que não entrou no treino nem na escolha deste modelo, o PR-AUC foi 0,831 na regressão logística e 0,764 na recência: diferença de 0,067, com intervalo de confiança (IC) de 95% de 0,065 a 0,069. Contatando os 10% de maior risco, o modelo alcança 15,5% de todos os que vão parar; um sorteio alcançaria 10%. Esta é a segunda avaliação no teste, e a primeira já tinha usado os mesmos meses ([por quê](#limitações)). Fontes: [`metricas_teste.csv`](reports/metricas_teste.csv), [`diferencas_teste.csv`](reports/diferencas_teste.csv) e [`captura.csv`](reports/captura.csv).

**O problema.** Um banco ou uma corretora quer agir antes que o cliente pare de investir, mas só consegue falar com uma parte da base. O projeto estima, numa data de corte, a chance de cada investidor que comprou nos últimos 12 meses não fazer nenhuma compra nos 6 meses seguintes. Isso é o que aqui se chama **abandono**.

**O que o resultado permite.** Escolher melhor quem contatar primeiro. O ganho sobre a recência é pequeno, mas o IC dele exclui zero: com 10% da base contatada, 15,5% dos abandonos contra 14,2%. O abandono é comum (58,8% no teste), então nenhum método alcançaria mais do que 17,0% deles com 10% dos contatos. Fontes: [`captura.csv`](reports/captura.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

**O que ele não permite.** Prever quantos vão parar, porque as probabilidades saem altas demais. Também não diz por que alguém para, nem se um contato evitaria isso. Veja as [limitações](#limitações).

## Desenho temporal

O modelo só pode usar o que se sabia na data do corte. Cada corte tem 12 meses de histórico, de onde saem as variáveis, e 6 meses de alvo, em que se observa quem voltou a comprar.

![Linha do tempo dos cinco cortes, com 12 meses de histórico e 6 meses de alvo](reports/figuras/cortes.png)

| Corte | Papel | Histórico | Alvo | Investidores | Taxa de abandono |
| --- | --- | --- | --- | ---: | ---: |
| 31/12/2023 | treino | 01/01/2023 a 31/12/2023 | 01/01/2024 a 30/06/2024 | 165.972 | 64,4% |
| 30/06/2024 | treino | 01/07/2023 a 30/06/2024 | 01/07/2024 a 31/12/2024 | 178.491 | 60,8% |
| 31/12/2024 | treino | 01/01/2024 a 31/12/2024 | 01/01/2025 a 30/06/2025 | 214.759 | 64,8% |
| 30/06/2025 | validação | 01/07/2024 a 30/06/2025 | 01/07/2025 a 31/12/2025 | 230.898 | 64,8% |
| 31/12/2025 | teste | 01/01/2025 a 31/12/2025 | 01/01/2026 a 30/06/2026 | 228.457 | 58,8% |

Fontes: [`populacao_cortes.csv`](reports/populacao_cortes.csv); as datas saem de [`cortes.py`](src/projeto_a/cortes.py).

- **Treino:** os modelos aprendem.
- **Validação:** um deles é escolhido, e se decide se as probabilidades precisam de ajuste.
- **Teste:** o resultado é medido depois da escolha, e depois dele nada no modelo é ajustado. [`teste_registro.json`](reports/teste_registro.json) guarda o contexto de cada avaliação: dados, código e modelos. Esta é a segunda ([limitações](#limitações)).

## Dados e amostra

**Fontes.** Duas bases públicas do [Tesouro Transparente](https://www.tesourotransparente.gov.br/): o cadastro de investidores e as operações de 2023 a 2026. As duas identificam cada pessoa só por um código. [`manifest_dados.json`](reports/manifest_dados.json) lista os 14 arquivos usados, com data e sha256. Os dados seguem a ODbL ([licença](#licença)).

**Amostra.** São 10% dos códigos, sorteados por uma função fixa (hash): a mesma pessoa entra ou fica de fora em qualquer máquina. São 613.184 investidores com operações. Só pessoas físicas entram no modelo.

**Ligação entre as bases.** 97,2% dos códigos com operações existem no cadastro. Entre os compradores do histórico de cada corte, são de 96,4% a 96,9%. Quem não tem cadastro fica fora do modelo.

**Qual código é a compra.** Os metadados descrevem as operações do ponto de vista do Tesouro, o que faria de `V` a compra do investidor. Os preços mostram o contrário. O investidor compra pelo preço mais alto e vende pelo mais baixo, e em 98,1% de 20.155 comparações do mesmo título no mesmo dia o preço de `C` é o maior. O projeto usa `C` como compra e repete essa checagem a cada carga.

Fonte desta seção: [`qualidade_carga.csv`](reports/qualidade_carga.csv).

## Resultados

### Comparação dos modelos

Foram comparadas uma regra e duas famílias de modelo: a **recência**, que ordena pelos dias desde a última compra; a **regressão logística**; e o **gradient boosting**, que combina muitas árvores de decisão.

Na validação, o melhor gradient boosting teve PR-AUC de 0,878, a regressão logística 0,875 e a recência 0,834. A regra definida antes escolhe o modelo mais simples a até 0,005 do melhor, e por isso ficou a regressão logística. O gradient boosting levado ao teste segue a mesma regra: é o mais simples dentro da tolerância, e não o de maior nota. Fonte: [`validacao.csv`](reports/validacao.csv).

No teste, com o IC de 95% entre colchetes:

| Modelo | PR-AUC | ROC-AUC | Brier (menor é melhor) |
| --- | --- | --- | --- |
| Recência | 0,764 [0,761; 0,767] | 0,726 [0,724; 0,728] | 0,206 [0,206; 0,207] |
| **Regressão logística (escolhida)** | 0,831 [0,829; 0,833] | 0,801 [0,799; 0,802] | 0,176 [0,176; 0,177] |
| Gradient boosting | 0,835 [0,833; 0,837] | 0,805 [0,803; 0,807] | 0,173 [0,173; 0,174] |

| Diferença | PR-AUC | ROC-AUC | Brier |
| --- | --- | --- | --- |
| **Regressão logística − recência (principal)** | 0,067 [0,065; 0,069] | 0,075 [0,073; 0,077] | −0,030 [−0,031; −0,029] |
| Gradient boosting − recência | 0,071 [0,068; 0,073] | 0,079 [0,078; 0,081] | −0,033 [−0,034; −0,032] |
| Gradient boosting − regressão logística | 0,004 [0,003; 0,005] | 0,005 [0,004; 0,005] | −0,003 [−0,003; −0,003] |

Nenhum dos intervalos das diferenças inclui zero. O gradient boosting ficou um pouco acima também no teste, mas a escolha não muda depois de ver o teste. Quem ordenasse ao acaso teria PR-AUC igual à taxa de abandono, 0,588. Fontes: [`metricas_teste.csv`](reports/metricas_teste.csv), [`diferencas_teste.csv`](reports/diferencas_teste.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

### Captura: quantos abandonos cada lista de contatos alcança

![Captura dos três modelos com 5%, 10%, 20% e 30% da base, com a linha do acaso](reports/figuras/captura.png)

| Base contatada | Recência | Regressão logística | Gradient boosting | Máximo possível | Lift da regressão logística |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5% | 7,2% | 7,8% | 7,9% | 8,5% | 1,57 |
| 10% | 14,2% | 15,5% | 15,6% | 17,0% | 1,55 |
| 20% | 27,3% | 30,1% | 30,3% | 34,0% | 1,50 |
| 30% | 40,3% | 43,8% | 43,9% | 51,0% | 1,46 |

Com 10% dos contatos, 91,1% das pessoas da lista da regressão logística de fato pararam de comprar. Fonte: [`captura.csv`](reports/captura.csv).

### Calibração: a probabilidade pode ser lida como chance real?

![Probabilidade prevista contra abandono observado, por décimo da base, nos três modelos](reports/figuras/calibracao.png)

Só de forma aproximada. A regressão logística prevê 62,0% de abandono no teste, e o observado foi 58,8%. Ela prevê a mais em todos os décimos. O desvio passa de 0,05 nos décimos 5 e 6, com máximo de 0,060 no sexto.

A decisão de ajustar as probabilidades foi tomada na validação: nenhum décimo desviava mais de 0,05, e por isso o modelo escolhido não foi recalibrado. No teste o abandono foi mais baixo do que na validação (58,8% contra 64,8%), o que pode explicar uma parte do desvio. O modelo não foi ajustado depois, porque isso usaria o teste para melhorar o próprio resultado. Use a probabilidade para ordenar, não para prever totais. Fontes: [`calibracao.csv`](reports/calibracao.csv), [`validacao.csv`](reports/validacao.csv) e [`populacao_cortes.csv`](reports/populacao_cortes.csv).

### Estabilidade: a vantagem se repete em outras datas?

![PR-AUC da recência e da regressão logística em cada corte, com a taxa de abandono](reports/figuras/estabilidade.png)

A regressão logística fica acima da recência nos quatro cortes em que os dois foram comparados. No primeiro corte só há recência, porque não existe corte anterior para treinar. O ROC-AUC caiu da validação para o teste: de 0,819 para 0,801 na regressão logística e de 0,777 para 0,726 na recência. Fonte: [`estabilidade.csv`](reports/estabilidade.csv).

### O que pesa na previsão

As quatro variáveis de maior peso são o valor comprado em 12 meses, os dias desde a última compra, os dias com compra em 12 meses e os dias com compra nos últimos 3 meses. Embaralhar a primeira derruba o PR-AUC em 0,037; UF e uso do homebroker quase não pesam. Peso não é causa. Fonte: [`importancia.csv`](reports/importancia.csv).

### Auditoria: o modelo trata os grupos do mesmo jeito?

Gênero e idade não entram no modelo; servem só para esta conferência. A região também não entra diretamente, mas a UF, que a define, entra. A coluna "alcançados" é a parte dos abandonos do grupo que está entre os 20% de maior risco da base.

| Grupo | Investidores | Abandono observado | Previsto | Alcançados | Diferença relevante |
| --- | ---: | ---: | ---: | ---: | --- |
| Mulheres | 68.153 | 56% | 60% | 23% | sim |
| Homens | 160.240 | 60% | 63% | 33% | não |
| Menos de 25 anos | 30.576 | 68,2% | 72,4% | 48,5% | sim |
| 25 a 34 anos | 60.590 | 62,5% | 64,7% | 33,5% | não |
| 35 a 44 anos | 67.061 | 56,2% | 59,5% | 26,7% | não |
| 45 a 59 anos | 48.932 | 54,4% | 57,8% | 22,9% | sim |
| 60 anos ou mais | 19.395 | 54,1% | 56,6% | 11,4% | sim |
| Idade ignorada | 1.903 | 43,5% | 60,0% | 26,4% | sim |
| Centro-Oeste | 17.594 | 60,8% | 63,9% | 34,4% | não |
| Nordeste | 33.193 | 61,3% | 65,0% | 36,7% | sim |
| Norte | 9.123 | 66,8% | 69,2% | 44,4% | sim |
| Sudeste | 133.246 | 57,3% | 60,5% | 26,5% | não |
| Sul | 35.237 | 59,2% | 62,2% | 30,1% | não |
| Região ignorada | suprimido | suprimido | suprimido | suprimido | suprimido |

"Relevante" quer dizer que o previsto se afasta do observado em mais de 0,05, ou que os alcançados do grupo se afastam em mais de 0,05 do total, que é 30,1%. Isso ocorre em 7 dos 13 grupos publicados.

- **Alcance desigual.** Uma lista única dos 20% de maior risco alcança 33% dos homens que param e 23% das mulheres; 48,5% dos menores de 25 anos e 11,4% de quem tem 60 ou mais. Parte disso vem de taxas de abandono diferentes, mas não tudo: mulheres e pessoas de 60 anos ou mais que param recebem riscos mais baixos. Quem usar a lista precisa decidir se aceita isso ou se separa vagas por grupo.
- **Probabilidade alta demais.** O modelo superestima o abandono nos 13 grupos publicados, como no total. O maior desvio, 0,164, é o de quem não tem idade informada, um grupo de 1.903 investidores. Nos outros, o desvio fica abaixo de 0,05.
- **Grupo suprimido.** Grupos com menos de 100 investidores saem sem números. Para que eles não possam ser calculados por subtração, o arquivo traz as taxas por região com 3 casas e as por gênero com 2, sem a contagem de abandonos.

Fontes: [`auditoria.csv`](reports/auditoria.csv) e [`captura.csv`](reports/captura.csv).

### Hipóteses

**Canal de compra.** Quem compra mais pelo homebroker, o canal das corretoras, para mais do que quem compra pelo site do Tesouro: 65,5% contra 44,0% no corte de 31/12/2024, o principal. A diferença é de 21,5 pontos percentuais, com IC de 95% de 20,3 a 22,7. O sentido é o mesmo nos outros dois cortes de treino, com 18,4 e 19,6 pontos. Os dois públicos são diferentes, então isso não prova que o canal causa a diferença. Fonte: [`hipotese_canal.csv`](reports/hipotese_canal.csv).

**Primeiro título e segunda compra.** O tempo até a segunda compra muda com o primeiro título. Depois de 180 dias, 81,2% de quem começou por Renda+ ou Educa+ ainda não tinha comprado de novo, contra 65,5% no Prefixado, 56,9% no IPCA+, 47,8% em quem começou com vários títulos e 47,3% no Selic. O teste de log-rank rejeita que as curvas sejam iguais (estatística 4.039,2, com 4 graus de liberdade). Fontes: [`km_sobrevivencia.csv`](reports/km_sobrevivencia.csv) e [`km_logrank.csv`](reports/km_logrank.csv).

![Percentual sem nova compra em 30, 90, 180 e 365 dias, por primeiro título, com IC de 95%](reports/figuras/km.png)

### Sensibilidade da janela: e se o abandono fosse medido em 3 ou 12 meses?

Depois da avaliação, os mesmos candidatos foram treinados de novo com alvos de 3, 6 e 12 meses e medidos no corte de validação, 30/06/2025, sempre com os mesmos 230.898 investidores e as mesmas variáveis. A comparação é descritiva: nenhuma janela e nenhum modelo foram escolhidos ou ajustados com ela, e o corte de teste não foi pontuado.

| Alvo | Fim do alvo | Cortes de treino | Taxa de abandono | PR-AUC da recência | PR-AUC da regressão logística | PR-AUC do gradient boosting |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 3 meses | 30/09/2025 | 3 | 72,7% | 0,892 | 0,919 | 0,921 |
| 6 meses | 31/12/2025 | 3 | 64,8% | 0,834 | 0,875 | 0,877 |
| 12 meses | 30/06/2026 | 2 | 54,8% | 0,739 | 0,814 | 0,813 |

O gradient boosting da tabela é o mesmo que foi levado ao teste; o arquivo traz os quatro. Para ler a tabela:

- **As linhas não se comparam direto.** Num alvo mais longo, menos gente conta como abandono, e o PR-AUC de quem ordena ao acaso é a própria taxa de abandono. A diferença entre a regressão logística e a recência tem o mesmo sentido nas três janelas.
- **O alvo de 12 meses contém todo o período do alvo de teste.** O primeiro vai de 01/07/2025 a 30/06/2026, e o segundo, de 01/01/2026 a 30/06/2026. Essa linha não confirma o resultado do teste de forma independente.
- **12 meses usa dois cortes de treino, e não três.** O alvo de 12 meses do corte de 31/12/2024 só termina depois do corte de validação, e treinar com ele deixaria o modelo ver o período avaliado.

As seis linhas de 6 meses reproduzem as da validação. Para refazer, depois de `all`: `uv run python -m projeto_a sensibilidade`. Fontes: [`sensibilidade_janela.csv`](reports/sensibilidade_janela.csv) e [`validacao.csv`](reports/validacao.csv).

## Limitações

- **Duas avaliações no teste.** A primeira usou o corte de 31/05/2026, mas o arquivo de operações da fonte não tem nenhuma linha em julho de 2026, dentro do alvo daquele corte. Quem só voltou a comprar nesse mês contava como abandono. Por isso o corte de teste passou para 31/12/2025, com alvo de janeiro a junho de 2026, e os modelos foram treinados e avaliados de novo. Julho de 2026 continua faltando na fonte, mas agora fica fora de todos os cortes. A troca foi decidida depois de o primeiro resultado ser conhecido.
- **Nenhum mês do teste é inédito.** De janeiro a maio de 2026 são meses que já tinham sido usados para escolher e calibrar o modelo da primeira avaliação, e junho fazia parte do primeiro teste. Este modelo não foi treinado nem escolhido com eles, mas o resultado vale menos do que o de um semestre nunca consultado.
- **As duas avaliações não se comparam direto.** O semestre e a taxa de abandono são outros. Na primeira, o PR-AUC foi 0,869 na regressão logística e 0,815 na recência: a vantagem aparece nas duas, mas a queda da nota não mede o efeito de julho. As duas entradas estão em [`teste_registro.json`](reports/teste_registro.json).
- **Um só semestre.** O IC mede a variação entre investidores, não entre semestres. Outro semestre pode dar um resultado fora do intervalo.
- **Probabilidades altas demais.** Na validação nenhum décimo passou do limite, e por isso o modelo não foi recalibrado. No teste o desvio passa de 0,05 e chega a 0,060. Fonte: [`calibracao.csv`](reports/calibracao.csv).
- **Cadastro de uma data só.** O cadastro é uma foto do dia da extração. A maior parte dos arquivos é de 05/12/2026 e o de 2021 é de 03/05/2026 ([`manifest_dados.json`](reports/manifest_dados.json)). UF e profissão podem ter mudado desde o corte. Situação da conta e "operou em 12 meses" ficam fora do modelo, porque revelariam o futuro.
- **Histórico de vencimentos.** As operações começam em 2023, e todos os cortes usam os mesmos 12 meses de compras para calcular o valor a vencer ([`teste_registro.json`](reports/teste_registro.json)). Um título comprado antes disso não aparece. Em nenhum dos cinco cortes havia compra da janela que vencesse nos 6 meses seguintes, então essa variável vale zero para todos e não ajuda o modelo ([`importancia.csv`](reports/importancia.csv)). A parte de títulos desconhecidos também é sempre zero. Os zeros foram conferidos direto no banco.
- **Vencimento sem recompra.** Quem recebe o dinheiro de um título vencido e não compra outro conta como abandono, como qualquer outro. O modelo não separa os dois casos.
- **Janela de 6 meses.** É uma escolha. Quem compra uma vez por ano aparece como abandono em metade do tempo.
- **Participação de cada título.** A parte de cada título nas compras usa só os valores positivos. Uma compra com valor negativo na fonte conta como zero, porque uma participação negativa não faria sentido. Os totais em reais mantêm o sinal original.
- **Só códigos com cadastro.** Quem não tem cadastro fica fora do modelo e abandona menos: no teste, 46,7%, contra 58,8% dos demais. O resultado não vale para esse grupo. Fonte: [`populacao_cortes.csv`](reports/populacao_cortes.csv).
- **Amostra de 10%.** Os números descrevem a amostra. A base completa não foi processada.
- **Código de compra inferido.** Usar `C` como compra contraria a leitura literal dos metadados e se apoia nos preços ([`qualidade_carga.csv`](reports/qualidade_carga.csv)).
- **Sem relação causal.** O modelo aponta quem tende a parar. Não mostra o motivo nem o efeito de uma ação de retenção, que só um experimento mediria.
- **Grupos pequenos.** Grupos com menos de 100 investidores têm os resultados suprimidos, nos arquivos, nas figuras e neste texto.
- **Exterior.** Todas as linhas do cadastro têm país Brasil, conferido direto no banco, então os dados não identificam investidores que moram fora.

## Como reproduzir

Você precisa de Python 3.12, [uv](https://docs.astral.sh/uv/) (que instala o Python certo sozinho) e PostgreSQL 16 ou mais recente. O download tem cerca de 1,7 GB.

1. Clone o repositório e instale as dependências com `uv sync --locked`.
2. Crie um banco vazio no PostgreSQL.
3. Copie `.env.example` para `.env` e preencha `DATABASE_URL` com o endereço desse banco.
4. Rode `make all`. Sem `make`, como no Windows, rode `uv run python -m projeto_a all`, que é o que o `make all` chama.

O comando baixa os dados, carrega a amostra, cria as variáveis, testa as hipóteses, treina, avalia e gera as figuras. Os relatórios só são trocados se todas as etapas derem certo.

**Tempo.** Nesta amostra, todas as etapas depois do download levaram 572,1 segundos (menos de 10 minutos) no computador do autor. As mais longas foram `carregar`, com 245,3, e `avaliar-teste`, com 232,4. O download depende do portal. Fonte: [`tempos.csv`](reports/tempos.csv).

**Conferir com os mesmos arquivos.** Os resultados só se repetem com os mesmos dados, e o portal troca os arquivos todo mês sem guardar os antigos. Compare o sha256 dos seus arquivos com [`manifest_dados.json`](reports/manifest_dados.json). Se já tiver os ZIPs e o `manifest.json` em `data/raw/`, rode sem baixar de novo:

```
uv run python -m projeto_a all --sem-download
```

O programa calcula uma identidade da avaliação e a compara com a da última entrada de [`teste_registro.json`](reports/teste_registro.json). Entram nela:

- o sha256 de cada arquivo de dados, a amostra e o calendário de cortes;
- três versões do código, da carga, da base e da modelagem, calculadas dos arquivos de cálculo e das dependências fixadas em `uv.lock`;
- os três modelos e os parâmetros deles.

A identidade precisa ser exatamente igual. Já as métricas podem variar até 1e-4 em valor absoluto (`atol=1e-4`, `rtol=0`), por diferenças de arredondamento entre máquinas; contagens e campos vazios precisam ser iguais. Datas de execução, documentação e figuras não mudam a identidade.

**Usar dados mais novos.** Com outros arquivos, mesmo que só o período do teste tenha mudado, a identidade é outra e o programa se recusa a avaliar o teste de novo. Isso protege o resultado: repetir o teste até gostar do número o invalidaria. Na sua própria cópia, autorize uma nova avaliação, que fica registrada ao lado da anterior:

```
uv run python -m projeto_a all --nova-avaliacao
```

Cada entrada do registro cita um commit. A primeira cita `456c001`, que fixou a escolha do modelo antes da avaliação. A segunda cita `c213082`, que mudou os cortes; nela, treino, escolha e avaliação rodaram num só comando, com a mesma regra de escolha. Os pull requests foram unidos com rebase, que troca o hash dos commits; por isso o `main` tem o mesmo conteúdo com outro hash. Os commits originais ficam na branch `feat/04-readme-publicacao`.

### Atualizar o risco todo mês

`make atualizar`, ou `uv run python -m projeto_a atualizar`, dá a cada pessoa física da amostra que comprou nos últimos 12 meses a probabilidade de parar e um decil de risco (10 é o maior), com o modelo já avaliado e os dados até o último dia do mês anterior. Nada é treinado nem avaliado de novo, e o experimento e os relatórios não mudam. O comando precisa de um `make all` concluído neste computador e usa o mesmo banco, num schema próprio chamado `mensal`.

Ele baixa para `data/mensal/` só os arquivos que mudaram (na primeira vez, todos, a não ser que você copie para lá os ZIPs e o `manifest.json` de `data/raw/`), refaz as variáveis e troca a tabela `mensal.risco_atual` de uma vez. Se algo falha, a tabela anterior continua valendo, e basta rodar de novo. Se nada mudou desde a última vez, ele termina sem gravar.

**Agendar no sistema.** Em dezembro de 2026, o portal trocou os arquivos no dia 5. O dia 10 dá uma folga.

- **Windows:** no Agendador de Tarefas, crie uma tarefa mensal com o programa `uv`, os argumentos `run python -m projeto_a atualizar` e, em "Iniciar em", a pasta do repositório.
- **Linux e macOS:** no `crontab -e`, com o caminho da sua cópia e com o `uv` no `PATH` do cron:

```
0 3 10 * * cd /caminho/previsao-abandono-tesouro-direto && uv run python -m projeto_a atualizar
```

**Recálculo no banco (opcional).** [`sql/900_agenda.sql`](sql/900_agenda.sql) agenda no próprio PostgreSQL, com a extensão [pg_cron](https://github.com/citusdata/pg_cron), só o recálculo das variáveis. Ele não baixa arquivos, não aplica o modelo e não toca em `risco_atual`: só `atualizar` confirma um lote novo. São três configurações, com o PostgreSQL reiniciado depois das duas primeiras:

1. `shared_preload_libraries = 'pg_cron'`;
2. `cron.database_name` com o nome do banco do projeto;
3. `CREATE EXTENSION pg_cron;` nesse banco.

Depois do primeiro `atualizar`, aplique o arquivo uma vez com `psql -f sql/900_agenda.sql`. O horário dele é 9h do dia 10 em GMT, o padrão de `cron.timezone`, ou 6h em Brasília. Deixe `atualizar` algumas horas antes, como no exemplo acima. Os dois usam a mesma trava: se `atualizar` ainda estiver rodando, o recálculo falha sem mudar nada, e o erro fica em `cron.job_run_details`.

**Lacuna na fonte.** O Tesouro não publicou nenhuma operação de julho de 2026. Até o corte de junho de 2027, esse mês está no histórico de 12 meses, as compras dele não são contadas e o risco tende a sair maior. O comando avisa no log. Qualquer outro mês vazio interrompe a execução.

### Consultar o risco por HTTP

Uma API pequena devolve o risco de uma pessoa a partir do código dela. Ela só lê a tabela `mensal.risco_atual`, então precisa de um `atualizar` concluído: antes disso, responde 503. É um projeto `uv` separado, em [`api/`](api/), e o comando instala as dependências dele na primeira vez. Na pasta do repositório:

```
uv run --project api --env-file .env uvicorn --app-dir api --factory risco_api:criar_app --no-access-log
```

Com ela no ar, abra `http://127.0.0.1:8000/risco/999999999999`, trocando o número pelo código. A resposta tem este formato, aqui com valores inventados:

```json
{
  "codigo": "999999999999",
  "corte": "2026-11-30",
  "probabilidade": 0.71,
  "decil": 6,
  "versao_modelo": "exemplo"
}
```

`decil` vai de 1 a 10, e 10 é o maior risco. `versao_modelo` é a impressão da avaliação que está em [`teste_registro.json`](reports/teste_registro.json). Nenhum campo do cadastro é devolvido.

| Resposta | Quando |
| ---: | --- |
| 200 | O código tem risco calculado |
| 404 | O código não está na tabela. A mensagem é sempre a mesma e não diz se ele existe na base completa |
| 422 | O código não tem só algarismos ou passa de 12. O banco não é consultado |
| 503 | O banco está fora do ar ou a tabela ainda não existe |

**Só para demonstração local.** A API não tem autenticação e mostra o risco de uma pessoa a quem souber o código. O comando atende só em `127.0.0.1`, o próprio computador: não troque o endereço nem a publique na internet. O `--no-access-log` evita que os códigos consultados fiquem no log.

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
| [`src/projeto_a/`](src/projeto_a/) | Código: download, carga, cortes, modelos, avaliação, figuras, sensibilidade, risco mensal e linha de comando |
| [`sql/`](sql/) | Limpeza, população, alvo e variáveis, em SQL; também a sensibilidade da janela, a carga mensal e a agenda opcional do recálculo |
| [`reports/`](reports/) | Resultados agregados em CSV, registro do teste, manifesto dos dados e figuras |
| [`api/`](api/) | Consulta local do risco por HTTP, com dependências e testes próprios |
| [`notebooks/`](notebooks/) | Leitura comentada dos resultados, só a partir dos CSVs |
| [`tests/`](tests/) | Testes unitários, de integração e do pipeline inteiro, com dados sintéticos |
| [`.specs/`](.specs/) | Decisões do projeto e especificação de cada etapa |

## Licença

**Dados.** Contém informações de [Investidores do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741) e de [Operações do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/78739a33-4d2f-4e35-88fd-65f1ccbe81c4), publicadas no Tesouro Transparente e disponibilizadas aqui sob a [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). Este é o aviso pedido pela seção 4.3 da licença.

Nenhum dado em nível de investidor é versionado. O código deste repositório é o método que gera a base derivada a partir das fontes, como permite a seção 4.6(b) da ODbL.

**Código.** Licença [MIT](LICENSE).
