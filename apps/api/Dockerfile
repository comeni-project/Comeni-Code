# The API, the Celery worker and beat: one image, three commands (M0 part 8 spec, P8.2). They run
# the same code with the same settings, so one image keeps one set of versions.
# Build from the repository root: docker build -f apps/api/Dockerfile .
# Base images are pinned by digest; Dependabot bumps them (.github/dependabot.yml).

FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim@sha256:768543c09cfe47d3d08c3cbfffadead2029a96d19c3c05285c8b6c6f637aa3a8 AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# The database driver is compiled here (apps/api/pyproject.toml, `image`).
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# Whole folders, never a list of packages: a new workspace member can't be forgotten here.
COPY pyproject.toml uv.lock ./
COPY packages/ packages/
COPY apps/api/ apps/api/
RUN uv sync --locked --no-dev --package code-api --group image

# What the image sends on, and under which licence; a package nobody accepted stops the build.
COPY LICENSE ./
COPY ops/release/ ops/release/
RUN mkdir notices && cp LICENSE notices/ \
    && .venv/bin/python ops/release/notices.py LICENSE notices/NOTICES

# The API docs page's files go into the image. Settings need every CODE_* value to load; these are
# placeholders for this one command and never reach a running container.
RUN CODE_SECRET_KEY=build-time-placeholder-only-never-used-at-run-time-0000000000 \
    CODE_DATABASE_URL=postgresql://build@placeholder/build \
    CODE_REDIS_URL=redis://placeholder:6379/0 \
    CODE_STATIC_ROOT=/app/staticfiles \
    .venv/bin/python apps/api/manage.py collectstatic --noinput

# Postgres' own tools, of the version compose.yaml runs: an older one refuses to copy it.
FROM postgres:18@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328 AS postgres

FROM python:3.14-slim-trixie@sha256:cad9a2c871761c413caa6fdd6441c783451e740a48aaeba60ae62a8b53525ef6
RUN apt-get update && apt-get install -y --no-install-recommends libpq5 libxxhash0 restic \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --no-create-home code \
    # The ChatGPT token's folder (M5.1 spec, M5G.4), owned by the user so a new volume is too.
    && mkdir -p /var/lib/code/chatgpt && chown code /var/lib/code/chatgpt
WORKDIR /app
COPY --from=build /app /app
COPY --from=postgres /usr/lib/postgresql/18/bin/pg_dump /usr/lib/postgresql/18/bin/pg_restore \
    /usr/lib/x86_64-linux-gnu/libpq.so.5 /usr/local/lib/postgresql18/
COPY --from=postgres /usr/share/doc/postgresql-client-18/copyright /usr/share/doc/postgresql-client-18/copyright
# With the library they came with; everything else keeps the system's.
RUN for tool in pg_dump pg_restore; do \
      printf '#!/bin/sh\nLD_LIBRARY_PATH=/usr/local/lib/postgresql18 exec /usr/local/lib/postgresql18/%s "$@"\n' $tool > /usr/local/bin/$tool; \
      chmod +x /usr/local/bin/$tool; $tool --version; \
    done
COPY ops/release/system-notices.sh /tmp/
RUN mkdir -p /usr/share/licenses && mv /app/notices /usr/share/licenses/comeni-code \
    && /tmp/system-notices.sh >> /usr/share/licenses/comeni-code/NOTICES && rm /tmp/system-notices.sh \
    && printf '\n== PostgreSQL 18: pg_dump, pg_restore, libpq ==\n\n  %s\n  %s\n' \
       /usr/share/doc/postgresql-client-18/copyright https://www.postgresql.org/ftp/source/ \
       >> /usr/share/licenses/comeni-code/NOTICES
# The release's number, or 0 for development (self-hosting part 6, L2).
ARG CODE_RELEASE=0
ENV PATH="/app/.venv/bin:$PATH" \
    CODE_RELEASE=$CODE_RELEASE \
    PSYCOPG_IMPL=c \
    PYTHONUNBUFFERED=1 \
    CODE_STATIC_ROOT=/app/staticfiles
LABEL org.opencontainers.image.source="https://github.com/comeni-project/Comeni-Code" \
      org.opencontainers.image.licenses="Apache-2.0"
USER code
EXPOSE 8000
# No access log: nginx writes the one there is, without what a request says about a person
# (ops/nginx/nginx.conf). No control socket: nothing uses gunicorn's control interface (Compose restarts the container), and
# its default path is under a home directory this user doesn't have.
CMD ["gunicorn", "code_api.config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", \
     "--no-control-socket"]
