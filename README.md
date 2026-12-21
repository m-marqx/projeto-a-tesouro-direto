# Projeto A — risco de abandono de investidores do Tesouro Direto

Modelo que estima, numa data de corte, a chance de um investidor do Tesouro Direto parar de comprar títulos nos seis meses seguintes. A área de relacionamento de um banco ou corretora usaria esse risco para escolher quem recebe uma ação de retenção.

**Status:** em especificação. O plano de execução está em [`.specs/`](.specs/): decisões do projeto em [`.specs/STATE.md`](.specs/STATE.md) e uma pasta por feature em [`.specs/features/`](.specs/features/).

| Feature | Conteúdo |
| --- | --- |
| [01-dados-amostra](.specs/features/01-dados-amostra/) | Download, carga no PostgreSQL, amostra por hash e checagens de qualidade |
| [02-variaveis-hipoteses](.specs/features/02-variaveis-hipoteses/) | Cortes, população, alvo e variáveis em SQL; teste de hipótese e Kaplan-Meier |
| [03-modelos-avaliacao](.specs/features/03-modelos-avaliacao/) | Regra de recência, regressão logística e gradient boosting; avaliação com IC por bootstrap, captura, calibração e auditoria |
| [04-readme-publicacao](.specs/features/04-readme-publicacao/) | README final, figuras geradas por script, comando único e reprodução |
| [05-opcionais](.specs/features/05-opcionais/) | Sensibilidade da janela do alvo, carga mensal e API de pontuação |

## Dados e licença

Contém informações de [Investidores do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/48a7fd9d-78e5-43cb-bcba-6e7dcaf2d741) e de [Operações do Tesouro Direto](https://www.tesourotransparente.gov.br/ckan/dataset/78739a33-4d2f-4e35-88fd-65f1ccbe81c4), publicadas no Tesouro Transparente e disponibilizadas aqui sob a [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/).

Nenhum dado em nível de investidor é versionado. Os scripts deste repositório recriam a base derivada a partir das fontes.
