PY ?= python

.PHONY: install data evaluate train serve test lint docker

install:
	$(PY) -m pip install -e ".[dev]"

legit:
	$(PY) scripts/fetch_legit_urls.py

data:
	$(PY) -m phishdet.data

evaluate: data
	$(PY) -m phishdet.evaluate

train: data
	$(PY) -m phishdet.train

serve:
	uvicorn api.main:app --port 8000 --reload

test:
	$(PY) -m pytest -q

lint:
	ruff check .

docker:
	docker build -t phishing-url-detector .
