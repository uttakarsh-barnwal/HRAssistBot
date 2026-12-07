.PHONY: up test seed

up:
	docker compose up --build

test:
	backend/.venv/bin/pytest -v
	cd frontend && npm test

seed:
	PYTHONPATH=backend backend/.venv/bin/python -c "from app.db.connection import init_and_seed_db; init_and_seed_db()"
