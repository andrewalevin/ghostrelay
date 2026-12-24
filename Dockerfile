FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN pip install --no-cache-dir ghostrelay==0.1.15 \
    && useradd --create-home --uid 10001 app

USER app

CMD ["ghostrelay"]