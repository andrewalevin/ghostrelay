FROM debian:trixie-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        build-essential \
        pkg-config \
        libssl-dev \
        zlib1g-dev \
        libbz2-dev \
        libreadline-dev \
        libsqlite3-dev \
        libffi-dev \
        liblzma-dev \
        libncursesw5-dev \
        xz-utils \
        tk-dev \
        nano \
    && curl -fsSLO https://www.python.org/ftp/python/3.14.2/Python-3.14.2.tgz \
    && tar -xzf Python-3.14.2.tgz \
    && cd Python-3.14.2 \
    && ./configure --enable-optimizations --with-ensurepip=install \
    && make -j"$(nproc)" \
    && make altinstall \
    && cd / \
    && rm -rf Python-3.14.2 Python-3.14.2.tgz \
    && apt-get purge -y --auto-remove build-essential pkg-config \
    && rm -rf /var/lib/apt/lists/*

RUN python3.14 -m pip install --no-cache-dir ghostrelay \
    && useradd --create-home --uid 10001 app

USER app

CMD ["ghostrelay"]