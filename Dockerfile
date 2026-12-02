# ---- Étape build : installation des dépendances dans /install ----
FROM python:3.12-slim AS build
WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- Image finale ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VINCITASKS_DB=/tmp/vincitasks.db
# Correctifs de sécurité Debian publiés après la construction de l'image de base
# (ex. CVE-2026-124851 sur libzstd1, détectée par Trivy)
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /install /usr/local
WORKDIR /app
COPY app/ ./app/
COPY wsgi.py .

# Placé en fin de fichier : changer de version n'invalide pas le cache des couches précédentes
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health', timeout=2).status == 200 else 1)"
CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]