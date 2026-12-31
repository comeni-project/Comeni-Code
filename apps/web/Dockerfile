# The web app, built and served by nginx (M0 part 8 spec, P8.2).
# Build from the repository root: docker build -f apps/web/Dockerfile .
# Base images are pinned by digest; Dependabot bumps them (.github/dependabot.yml).

FROM node:24-alpine@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS build
WORKDIR /web
# The lockfile first, so editing a component doesn't reinstall everything. .npmrc refuses install
# scripts, as it does locally.
COPY apps/web/package.json apps/web/package-lock.json apps/web/.npmrc ./
RUN npm ci
COPY apps/web/ ./
RUN npm run build

FROM nginx:1.31-alpine@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8
COPY ops/nginx/nginx.conf ops/nginx/app.conf /etc/nginx/
COPY --chmod=755 ops/nginx/servers.sh /docker-entrypoint.d/40-code-servers.sh
# The certificates nginx gets for itself, and its account's key: a volume, owned by its user.
RUN mkdir -m 700 /var/lib/acme && chown nginx /var/lib/acme
COPY --from=build /web/dist /usr/share/nginx/html
