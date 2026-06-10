.PHONY: install db-up db-down bootstrap dataplane controlplane ui test fmt

install:
	pip install -e ".[dev,worker]"

db-up:
	docker compose up -d postgres redis

db-down:
	docker compose down

bootstrap:
	python -m scripts.bootstrap_db

dataplane:
	uvicorn fmcp_gateway.dataplane.app:app --host 0.0.0.0 --port 8000 --proxy-headers

controlplane:
	uvicorn fmcp_gateway.controlplane.app:app --host 0.0.0.0 --port 8001 --proxy-headers

ui:
	cd ui && npm install && npm run dev

test:
	pytest -q

fmt:
	ruff check --fix . && ruff format .
