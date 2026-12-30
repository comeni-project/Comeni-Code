#!/bin/sh
# Writes nginx's servers when the web container starts (self-hosting part 1, H7). The image runs it
# from /docker-entrypoint.d/; a failure here stops the start.
#   CODE_WEB_ORIGIN      the site's one address, as the API reads it
#   CODE_TLS             unset: plain HTTP, for this computer or behind a proxy that ends HTTPS;
#                        auto: a certificate from Let's Encrypt, renewed by nginx itself;
#                        files: fullchain.pem and privkey.pem, mounted at /etc/nginx/tls
#   CODE_ACME_DIRECTORY  another certificate authority, and
#   CODE_ACME_CA         the file that vouches for its own address
set -eu

stop() {
  echo "$1" >&2
  exit 1
}

tls="${CODE_TLS:-}"
origin=$(printf '%s' "${CODE_WEB_ORIGIN:-http://localhost}" | tr '[:upper:]' '[:lower:]')
origin="${origin%/}"
name="${origin#*://}"
case "$origin" in
  http://?* | https://?*) ;;
  *) name="/" ;; # refused next
esac
case "$name" in
  *[!]a-z0-9_.:[-]*) stop "CODE_WEB_ORIGIN must be like https://code.example.org, not '$origin'" ;;
esac
host=$(printf '%s' "$name" | sed 's/:[0-9]*$//')

case "$tls" in
  "" | auto | files) ;;
  *) stop "CODE_TLS is auto, files or unset, not '$tls'" ;;
esac
if [ -n "$tls" ] && [ "${origin#https://}" = "$origin" ]; then
  stop "CODE_TLS=$tls serves HTTPS, so CODE_WEB_ORIGIN must start with https://"
fi

out="${CODE_NGINX_OUT:-/etc/nginx/conf.d}/default.conf"

if [ -z "$tls" ]; then
  if [ "${origin#https://}" != "$origin" ]; then
    echo "The site is $origin and CODE_TLS is unset: a proxy in front must end HTTPS."
  fi
  cat >"$out" <<EOF
server {
  listen 80;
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
  # Choosing `auto` accepts the authority's terms of service.
  issuer="acme_shared_zone zone=ngx_acme_shared:1M;
acme_issuer site {
  uri ${CODE_ACME_DIRECTORY:-https://acme-v02.api.letsencrypt.org/directory};
  ssl_trusted_certificate ${CODE_ACME_CA:-/etc/ssl/certs/ca-certificates.crt};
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
  listen 80;
  location / {
    return 301 $origin\$request_uri;
  }
}

server {
  listen 443 ssl;
  http2 on;
  server_name $host;
  $certificate
  include /etc/nginx/app.conf;
}
EOF
