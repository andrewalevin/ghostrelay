FROM debian:trixie-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && curl -LsSf https://astral.sh/uv/install.sh | sh \
    && /root/.local/bin/uv python install 3.14 \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/root/.local/bin:/root/.local/share/uv/python/cpython-3.14-linux-x86_64-gnu/bin:$PATH"

RUN python -m pip install --no-cache-dir ghostrelay \
    && useradd --create-home --uid 10001 app

USER app

CMD ["ghostrelay"]