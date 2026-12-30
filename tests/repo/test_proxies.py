"""The web app's two proxies forward what the API serves (M4.3 spec, M4A.3; M0 P7.2, P8.2).

Vite's dev proxy and the nginx config are kept by hand, so a path one forwards and the other
does not would work in development and fail in the Compose stack, or the reverse. allauth's
endpoints, GitHub's callback among them, all sit under /_allauth/.
"""

import re

from places import REPO

VITE = (REPO / "apps" / "web" / "vite.config.ts").read_text(encoding="utf-8")
NGINX = (REPO / "ops" / "nginx" / "app.conf").read_text(encoding="utf-8")
LOGS = (REPO / "ops" / "nginx" / "nginx.conf").read_text(encoding="utf-8")
FORWARDED = ("/api", "/_allauth")


def test_vite_forwards_each_api_path() -> None:
    proxied = set(re.findall(r'"(/[\w/]+)":\s*\{\s*target', VITE))
    assert set(FORWARDED) <= proxied


def test_nginx_forwards_each_api_path() -> None:
    locations = set(re.findall(r"location (/[\w/]+)/ \{", NGINX))
    assert set(FORWARDED) <= locations


def test_nginx_keeps_invite_links_out_of_referers() -> None:
    # An invite's token is in the /join/ path; a Referer must not carry it to another site (#161).
    assert re.search(r"add_header Referrer-Policy same-origin always;", NGINX)


def test_nginx_passes_the_host_with_its_port() -> None:
    # #163: `$host` drops the port, so Django's CSRF origin check failed every write at :8090.
    assert "proxy_set_header Host $host;" not in NGINX
    assert NGINX.count("proxy_set_header Host $http_host;") == 3


def test_compose_points_invite_links_at_its_own_web_app() -> None:
    compose = (REPO / "compose.yaml").read_text(encoding="utf-8")
    assert "CODE_WEB_ORIGIN: &origin http://127.0.0.1:8090" in compose
    assert "CODE_WEB_ORIGIN: *origin" in compose  # nginx reads the same one


def test_nginx_takes_an_image_upload() -> None:
    # #353: nginx's default body limit is 1 MB; an image may be 2 MB, with its form fields.
    api = NGINX[NGINX.index("location /api/ {") :]
    api = api[: api.index("}")]
    assert re.search(r"client_max_body_size 3m;", api)


def test_only_nginx_logs_requests_and_never_what_follows_the_question_mark() -> None:
    """A route's address carries what a learner knows, and an invite's or a reset's its token.
    `ops/stack-check.sh` reads the running stack's logs; here, that nothing else
    writes a request down."""
    api = (REPO / "apps" / "api" / "Dockerfile").read_text(encoding="utf-8")
    assert "--access-logfile" not in api
    [log_format] = re.findall(r"log_format code ([^;]+);", LOGS)
    assert "$logged_path" in log_format
    for leaks in ("$request ", '$request"', "$request_uri", "$args", "$http_referer"):
        assert leaks not in log_format
    assert re.search(r"access_log \S+ code;", LOGS)
    # An error names the whole request line, so only what stops nginx is written.
    assert re.search(r"error_log \S+ crit;", LOGS)


def test_nginx_never_answers_an_old_app_with_a_new_page() -> None:
    """#617: `index.html` is asked for every time; a hashed file is kept for good, and one that is
    gone is a 404, never the page. `ops/stack-check.sh` asks the running stack."""
    app = NGINX[NGINX.index("location / {") :]
    assert 'add_header Cache-Control "no-cache" always;' in app[: app.index("}")]
    assets = NGINX[NGINX.index("location /assets/ {") :]
    assets = assets[: assets.index("}")]
    assert "try_files $uri =404;" in assets
    assert 'add_header Cache-Control "public, max-age=31536000, immutable";' in assets
