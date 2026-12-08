FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements-serve.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements-serve.txt
COPY src ./src
RUN pip install --no-cache-dir --no-deps .

COPY api ./api
# Uses models/phish_model.joblib from `make train` if present, otherwise downloads it from the latest release
COPY models ./models
ARG MODEL_URL=https://github.com/LeNgocThienY/phishing-url-detector/releases/latest/download/phish_model.joblib
RUN test -f models/phish_model.joblib || \
    python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])" \
        "$MODEL_URL" models/phish_model.joblib

# PORT is set by hosting platforms such as Render; 8000 locally.
# Small hosted instances report the host's CPU count: one thread and two malloc arenas keep memory flat.
ENV PORT=8000 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MALLOC_ARENA_MAX=2
EXPOSE 8000
HEALTHCHECK CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:%s/health' % os.environ['PORT'])"
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port $PORT"]
