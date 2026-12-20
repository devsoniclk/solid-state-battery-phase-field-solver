.PHONY: test lint check

test:
	pytest --cov=battery_phase_field --cov-report=term-missing

lint:
	ruff check .

check: lint test
