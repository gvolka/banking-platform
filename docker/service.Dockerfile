# One image recipe for every Python service: docker build --build-arg SERVICE=core .
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /src
ARG SERVICE
COPY . .
RUN uv sync --frozen --no-dev --no-editable --package ledgerly-${SERVICE}

FROM python:3.13-slim
ARG SERVICE
# Nothing gets installed in here, and pip brings old libraries of its own
RUN pip uninstall -y pip && useradd --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=build /src/.venv /src/.venv
COPY services/${SERVICE} .
ENV PATH=/src/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8000
# gunicorn finishes in-flight requests on SIGTERM before it exits
ENV PROMETHEUS_MULTIPROC_DIR=/tmp/metrics
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "4", "--threads", "4", "--graceful-timeout", "30"]
