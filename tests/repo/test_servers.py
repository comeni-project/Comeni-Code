"""nginx's servers, written at start-up from the site's address (self-hosting part 1, H7).
`ops/address/check.sh` runs the real thing; here, what the script writes and refuses."""

import subprocess
from pathlib import Path

import pytest
from places import REPO

SCRIPT = REPO / "ops" / "nginx" / "servers.sh"


def start(tmp_path: Path, **env: str) -> tuple[int, str, str]:
    """The script's exit code, what it said, and the servers it wrote."""
    ran = subprocess.run(
        ["sh", str(SCRIPT)],
        env={"PATH": "/usr/bin:/bin", "CODE_NGINX_OUT": str(tmp_path)} | env,
        capture_output=True,
        text=True,
        check=False,
    )
    written = tmp_path / "default.conf"
    return (
        ran.returncode,
        ran.stdout + ran.stderr,
        written.read_text() if ran.returncode == 0 else "",
    )


def test_plain_http_is_one_server(tmp_path: Path) -> None:
    code, said, servers = start(tmp_path, CODE_WEB_ORIGIN="http://127.0.0.1:8090")
    assert (code, said) == (0, "")
    assert servers.count("server {") == servers.count("include /etc/nginx/app.conf;") == 1
    assert "listen 80;" in servers and "443" not in servers and "acme" not in servers


def test_an_https_site_without_tls_is_behind_a_proxy_and_says_so(tmp_path: Path) -> None:
    code, said, servers = start(tmp_path, CODE_WEB_ORIGIN="https://lab.example", CODE_TLS="")
    assert code == 0 and "443" not in servers
    assert said.count("\n") == 1 and "a proxy in front must end HTTPS" in said


@pytest.mark.parametrize("origin", ["https://lab.example", "https://LAB.example:8443/"])
def test_auto_asks_the_authority_for_the_origins_host(tmp_path: Path, origin: str) -> None:
    code, _, servers = start(tmp_path, CODE_WEB_ORIGIN=origin, CODE_TLS="auto")
    assert code == 0
    assert "server_name lab.example;" in servers
    assert "uri https://acme-v02.api.letsencrypt.org/directory;" in servers
    assert "ssl_certificate $acme_certificate;" in servers
    # Port 80 sends people to the origin as it is written, its port too, and serves nothing else.
    assert f"return 301 {origin.lower().rstrip('/')}$request_uri;" in servers
    assert servers.count("include /etc/nginx/app.conf;") == 1


def test_files_serves_the_certificate_it_is_given(tmp_path: Path) -> None:
    for name in ("fullchain.pem", "privkey.pem"):
        (tmp_path / name).write_text("x")
    given = {"CODE_WEB_ORIGIN": "https://lab.example", "CODE_TLS": "files"}
    code, _, servers = start(tmp_path, **given, CODE_TLS_DIR=str(tmp_path))
    assert code == 0 and "acme" not in servers
    assert f"ssl_certificate {tmp_path}/fullchain.pem;" in servers
    assert f"ssl_certificate_key {tmp_path}/privkey.pem;" in servers
    (tmp_path / "privkey.pem").unlink()
    code, said, _ = start(tmp_path, **given, CODE_TLS_DIR=str(tmp_path))
    assert code != 0 and f"{tmp_path}/privkey.pem" in said


@pytest.mark.parametrize(
    ("origin", "tls", "says"),
    [
        ("http://lab.example", "auto", "CODE_WEB_ORIGIN must start with https://"),
        ("http://lab.example", "files", "CODE_WEB_ORIGIN must start with https://"),
        ("https://lab.example", "yes", "CODE_TLS is auto, files or unset"),
        ("lab.example", "", "CODE_WEB_ORIGIN must be like https://code.example.org"),
        ("https://lab.example; }", "auto", "CODE_WEB_ORIGIN must be like https://code.example.org"),
        ("https://lab.example/code", "", "CODE_WEB_ORIGIN must be like https://code.example.org"),
    ],
)
def test_a_wrong_setting_stops_the_start_with_one_sentence(
    tmp_path: Path, origin: str, tls: str, says: str
) -> None:
    code, said, _ = start(tmp_path, CODE_WEB_ORIGIN=origin, CODE_TLS=tls)
    assert code != 0 and says in said and said.count("\n") == 1


def test_no_request_reaches_a_log_above_its_own_level() -> None:
    """The process says what its certificates do; a request's errors would repeat its address."""
    main, http = (REPO / "ops" / "nginx" / "nginx.conf").read_text().split("http {")
    assert "error_log /dev/stderr warn;" in main
    assert "error_log /dev/stderr crit;" in http
