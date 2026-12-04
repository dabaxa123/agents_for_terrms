FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TOSGUARD_DB=/data/tosguard.db \
    TOSGUARD_LOG_DIR=/data/logs/llm

RUN useradd --create-home --uid 1000 tosguard \
 && mkdir /data \
 && chown tosguard:tosguard /data

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY tosguard/ tosguard/

USER tosguard
VOLUME /data

# secrets come from `docker run --env-file .env`; .env is never copied into the image
ENTRYPOINT ["python", "-m", "tosguard.cli"]
CMD ["--help"]
