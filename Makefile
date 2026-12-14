.PHONY: help install data train test lint format cov demo docker

help:
	@echo "install  create .venv and install requirements-dev.txt"
	@echo "data     regenerate the deterministic bridge CSVs"
	@echo "train    train + log the Isolation Forest (MLflow)"
	@echo "test     pytest with coverage"
	@echo "lint     ruff + mypy"
	@echo "demo     streamlit dashboard on :8501"
	@echo "docker   build and run the dashboard on :8501"

install:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

data:
	python scripts/generate_bridge_data.py

train:
	python scripts/train_ml.py

test:
	python -m pytest --cov --cov-report=term-missing

lint:
	ruff check .
	mypy infrasentinel app scripts

format:
	ruff format .

cov: test

demo:
	streamlit run app/Home.py --server.port=8501 --server.headless=true

docker:
	dvc pull
	docker build -t infrasentinel .
	docker run --rm -p 8501:8501 infrasentinel
