.PHONY: run migrate seed test lint eval benchmark down

run:
	docker compose up --build -d

down:
	docker compose down

migrate:
	.venv/Scripts/python.exe -m alembic upgrade head

seed:
	.venv/Scripts/python.exe scripts/seed_demo_data.py

test:
	.venv/Scripts/python.exe -m pytest -v

lint:
	.venv/Scripts/python.exe -m ruff check src tests load_tests scripts

eval:
	.venv/Scripts/python.exe scripts/run_eval.py

benchmark:
	.venv/Scripts/python.exe load_tests/run_benchmark.py --spawn-local --users 8 --spawn-rate 4 --duration 10s
