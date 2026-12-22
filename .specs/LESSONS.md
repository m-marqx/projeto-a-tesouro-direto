# LESSONS — auto-maintained by scripts/lessons.py

> Machine-owned. Do NOT hand-edit. Changes are overwritten on the next `lessons.py` write.
> Canonical state lives in `.specs/lessons.json`. Edit lessons only via the script.
> promote_threshold=2 distinct features · window_days=45 · quarantine_threshold=2

## Confirmed (load these at Specify/Design)

Corroborated across multiple features. Safe to apply as guidance.

_none_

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

### L-003 — Fixe em teste o valor literal das constantes que a spec define.
- signal: `surviving_mutant` · recurrence: 1 feature(s) · scope: `config` · harmful: 0
- features: 01-dados-amostra
- evidence: validation.md rodada 1, M29 a M31 (config)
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

## Quarantined (failed when applied — ignore)

A confirmed lesson that recurred alongside failure. Kept for the maintainer to review.

_none_
