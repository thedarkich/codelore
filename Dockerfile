FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# git is used for behavioral coupling, diff context, and zero-LLM PR reviews
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY codelore ./codelore

RUN pip install --upgrade pip \
    && pip install . \
    && useradd --create-home --shell /usr/sbin/nologin codelore

WORKDIR /workspace
USER codelore

ENTRYPOINT ["codelore-mcp"]
CMD ["--toolset", "core"]
