#!/bin/sh
# Writes nginx's servers when the web container starts (self-hosting part 1, H7). The image runs it
# from /docker-entrypoint.d/; a failure here stops the start.
#   CODE_WEB_ORIGIN      the site's one address, as the API reads it
#   CODE_TLS             unset: plain HTTP, for this computer or behind a proxy that ends HTTPS;
#                        auto: a certificate from Let's Encrypt, renewed by nginx itself;
#                        files: fullchain.pem and privkey.pem, mounted at /etc/nginx/tls. Restart
#                        the container when they are renewed: nginx reads them as it starts
#   CODE_ACME_DIRECTORY  another certificate authority, and
#   CODE_ACME_CA         the file that vouches for its own address
set -eu

stop() {
  echo "$1" >&2
  exit 1
}

tls="${CODE_TLS:-}"
origin=$(printf '%s' "${CODE_WEB_ORIGIN:-http://localhost}" | tr '[:upper:]' '[:lower:]')
# The API's own pattern (code_api/config/env.py); tests/fixtures/origins.json is read against both.
pattern='https?://([a-z0-9_-]+(\.[a-z0-9_-]+)*|\[[0-9a-f:.]+\])(:[1-9][0-9]{0,4})?/?'
if ! printf '%s\n' "$origin" | grep -Eqx "$pattern"; then
  stop "CODE_WEB_ORIGIN must be like https://code.example.org, not '$origin'"
fi
origin="${origin%/}"
name="${origin#*://}"
host=$(printf '%s' "$name" | sed 's/:[0-9]*$//')
port="${name#"$host"}"
if [ "${port#:}" -gt 65535 ] 2>/dev/null; then
  stop "CODE_WEB_ORIGIN must be like https://code.example.org, not '$origin'"
fi

case "$tls" in
  "" | auto | files) ;;
  *) stop "CODE_TLS is auto, files or unset, not '$tls'" ;;
esac
if [ -n "$tls" ] && [ "${origin#https://}" = "$origin" ]; then
  stop "CODE_TLS=$tls serves HTTPS, so CODE_WEB_ORIGIN must start with https://"
fi

# On IPv6 too, where the machine has it: else such a visitor arrives by Docker's own address (#659).
listen() { # a port, and what else the line says
  echo "listen $1;"
  if [ -e "${CODE_NGINX_IPV6:-/proc/net/if_inet6}" ]; then echo "  listen [::]:$1;"; fi
}

out="${CODE_NGINX_OUT:-/etc/nginx/conf.d}/default.conf"

if [ -z "$tls" ]; then
  if [ "${origin#https://}" != "$origin" ]; then
    echo "The site is $origin and CODE_TLS is unset: a proxy in front must end HTTPS."
  fi
  cat >"$out" <<EOF
server {
  $(listen 80)
  include /etc/nginx/app.conf;
}
EOF
  exit 0
fi

if [ "$tls" = files ]; then
  dir="${CODE_TLS_DIR:-/etc/nginx/tls}"
  for file in fullchain.pem privkey.pem; do
    [ -r "$dir/$file" ] || stop "CODE_TLS=files needs $dir/$file, which is not there or cannot be read"
  done
  issuer=""
  certificate="ssl_certificate $dir/fullchain.pem;
  ssl_certificate_key $dir/privkey.pem;"
else
  # Checked here, since nginx would crash without a word.
  ca="${CODE_ACME_CA:-/etc/ssl/certs/ca-certificates.crt}"
  [ -r "$ca" ] || stop "CODE_ACME_CA names $ca, which is not there or cannot be read"
  # Choosing `auto` accepts the authority's terms of service.
  issuer="acme_shared_zone zone=ngx_acme_shared:1M;
acme_issuer site {
  uri ${CODE_ACME_DIRECTORY:-https://acme-v02.api.letsencrypt.org/directory};
  ssl_trusted_certificate $ca;
  state_path /var/lib/acme;
  accept_terms_of_service;
}
"
  certificate="acme_certificate site;
  ssl_certificate \$acme_certificate;
  ssl_certificate_key \$acme_certificate_key;
  ssl_certificate_cache max=2;"
fi

cat >"$out" <<EOF
$issuer
# Port 80 answers the authority's question, which the module does, and sends everyone else on.
server {
  $(listen 80)
  location / {
    return 301 $origin\$request_uri;
  }
}

server {
  $(listen "443 ssl")
  http2 on;
  server_name $host;
  $certificate
  include /etc/nginx/app.conf;
}
EOF
