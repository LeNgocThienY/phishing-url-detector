FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements-serve.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements-serve.txt
COPY src ./src
RUN pip install --no-cache-dir --no-deps .

COPY api ./api
# models/phish_model.joblib: run `make train` or download it from the GitHub release first
COPY models ./models

EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
