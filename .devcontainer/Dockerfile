FROM mcr.microsoft.com/devcontainers/base:trixie

# uv manages Python itself (version from .python-version), the venv and the lockfile.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# jq: used by the Claude Code status line script.
RUN apt-get update \
    && apt-get install -y --no-install-recommends jq \
    && rm -rf /var/lib/apt/lists/*

ENV UV_LINK_MODE=copy \
    UV_PYTHON_PREFERENCE=only-managed
