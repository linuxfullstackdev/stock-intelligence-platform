.PHONY: env compose-config up down ps logs migrate health test-backend validate-repo ci-local

env:
	@if [ ! -f .env ]; then cp .env.example .env && echo "Created .env from .env.example"; else echo ".env already exists"; fi

compose-config:
	docker compose config --quiet

up: env
	docker compose up -d --build

down:
	docker compose down

ps:
	docker compose ps

logs:
	docker compose logs -f --tail=100

migrate:
	docker compose exec backend alembic upgrade head

health:
	curl -sf http://localhost:8000/health && echo "" && curl -s http://localhost:8000/health/ready && echo ""

test-backend:
	PYTHONPATH=backend/src python3 -m unittest discover -s backend/tests -v

validate-repo:
	python3 scripts/validate_repo.py

ci-local: compose-config test-backend validate-repo
