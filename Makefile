.PHONY: install check backend-check frontend-check dev-backend dev-frontend up

install:
	pip install -r backend/requirements-dev.txt
	npm ci --prefix frontend

# The full quality gate. CI and CommitPilot both run this.
check: backend-check frontend-check

backend-check:
	cd backend && ruff check . && ruff format --check . && python -m pytest

frontend-check:
	cd frontend && npm run typecheck && npm test

dev-backend:
	cd backend && uvicorn app.main:app --reload

dev-frontend:
	cd frontend && npm run dev

up:
	docker compose up --build
