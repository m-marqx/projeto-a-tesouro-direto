COMANDOS := all baixar carregar variaveis hipoteses treinar avaliar-teste figuras sensibilidade atualizar

.PHONY: $(COMANDOS) test lint

$(COMANDOS):
	uv run python -m projeto_a $@

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .
