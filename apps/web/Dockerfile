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
# The release's number, or 0 for development (self-hosting part 6, L2).
ARG CODE_RELEASE=0
RUN VITE_CODE_RELEASE=$CODE_RELEASE npm run build
COPY ops/release/ /ops/release/
RUN npm run notices

# Debian's, for its packages carry their licences, and Alpine's do not (self-hosting part 6, L8).
FROM nginx:1.31-trixie@sha256:d7651a0bea498cc758e97b83fd83bfd43971169f4a5ef8009ccda1cec48813e7
COPY ops/nginx/nginx.conf ops/nginx/app.conf /etc/nginx/
COPY --chmod=755 ops/nginx/servers.sh /docker-entrypoint.d/40-code-servers.sh
# The certificates nginx gets for itself, and its account's key: a volume, owned by its user.
RUN mkdir -m 700 /var/lib/acme && chown nginx /var/lib/acme
COPY --from=build /web/dist /usr/share/nginx/html
COPY ops/release/system-notices.sh /tmp/
COPY LICENSE /usr/share/licenses/comeni-code/
RUN cp /usr/share/nginx/html/licenses.txt /usr/share/licenses/comeni-code/NOTICES \
    && /tmp/system-notices.sh >> /usr/share/licenses/comeni-code/NOTICES && rm /tmp/system-notices.sh
LABEL org.opencontainers.image.source="https://github.com/comeni-project/Comeni-Code" \
      org.opencontainers.image.licenses="Apache-2.0"
