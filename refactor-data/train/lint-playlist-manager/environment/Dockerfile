FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==9.0.2 pytest-cov==7.1.0 pytest-json-report==1.5.0 coverage==7.13.5 ruff==0.15.8 radon==6.0.1 pyyaml==6.0.3
COPY refactor-check /usr/local/bin/refactor-check
WORKDIR /app
COPY repo/ /app/
RUN git init -q && git add -A \
    && git -c user.email=bench@refactor -c user.name=refactor-bench commit -qm baseline \
    && git tag baseline \
    && refactor-check --root /app --record-baseline /opt/refactor-check/baseline.json
