FROM python:3.14-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        nano \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install --no-cache-dir ghostrelay \
    && useradd --create-home --uid 10001 app

USER app

CMD ["ghostrelay"]
