FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md LICENSE action.yml ./
COPY redteam ./redteam
COPY scripts ./scripts

RUN python -m pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 redteam

USER redteam

ENTRYPOINT ["redteam"]
CMD ["--help"]