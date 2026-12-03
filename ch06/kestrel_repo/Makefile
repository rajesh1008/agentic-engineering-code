test-fast:
	pytest -q -m 'not slow'
test:
	pytest -q
lint:
	ruff check ledgerd
typecheck:
	mypy ledgerd/posting ledgerd/matching
migrate-check:
	python scripts/check_migrations.py
