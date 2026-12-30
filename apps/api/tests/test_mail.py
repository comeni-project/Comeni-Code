"""Mail really sent, to a relay on this machine that speaks as each kind does (H8)."""

import datetime
import socket
import socketserver
import ssl
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from django.core.mail import EmailMessage
from django.test import override_settings
from test_allauth import env

from code_api.config.auth import mailers


@pytest.fixture
def certificate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """One for `localhost`, which this test's process trusts."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.UTC)
    made = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pem = tmp_path / "relay.pem"
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    pem.write_bytes(private + made.public_bytes(serialization.Encoding.PEM))
    monkeypatch.setenv("SSL_CERT_FILE", str(pem))
    return pem


class Relay(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, security: str, pem: Path) -> None:
        self.security, self.got = security, list[tuple[bool, str]]()
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.load_cert_chain(pem)
        super().__init__(("127.0.0.1", 0), Talk)


class Talk(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        relay = self.server
        assert isinstance(relay, Relay)
        line: socket.socket = self.request
        if relay.security == "tls":
            line = relay.tls.wrap_socket(line, server_side=True)
        line.sendall(b"220 relay\r\n")
        while said := self.read(line, b"\r\n"):
            verb = said.split()[0].upper()
            if verb == "EHLO":
                offers = relay.security == "starttls" and not isinstance(line, ssl.SSLSocket)
                line.sendall(b"250-relay\r\n250 STARTTLS\r\n" if offers else b"250 relay\r\n")
            elif verb == "STARTTLS":
                line.sendall(b"220 go\r\n")
                line = relay.tls.wrap_socket(line, server_side=True)
            elif verb == "DATA":
                line.sendall(b"354 go\r\n")
                relay.got.append((isinstance(line, ssl.SSLSocket), self.read(line, b"\r\n.\r\n")))
                line.sendall(b"250 kept\r\n")
            else:
                line.sendall(b"221 bye\r\n" if verb == "QUIT" else b"250 ok\r\n")

    def read(self, line: socket.socket, end: bytes) -> str:
        said = b""
        while not said.endswith(end) and (more := line.recv(4096)):
            said += more
        return said.decode()


@pytest.fixture
def relay(request: pytest.FixtureRequest, certificate: Path) -> Iterator[Relay]:
    with Relay(request.param, certificate) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server
        server.shutdown()


@pytest.mark.parametrize("relay", ["starttls", "tls", "none"], indirect=True)
def test_a_mail_arrives_protected_as_the_setting_says(relay: Relay) -> None:
    given: dict[str, Any] = {
        "smtp_host": "localhost",
        "smtp_port": relay.server_address[1],
        "smtp_security": relay.security,
    }
    with override_settings(MAILERS=mailers(env(**given))):
        EmailMessage("Your code", "123456", "code@lab.example", ["ada@lab.example"]).send()
    [(protected, body)] = relay.got
    assert "123456" in body and protected == (relay.security != "none")


def test_a_real_address_without_a_relay_writes_no_mail_to_its_log() -> None:
    """Self-hosting part 5, A3: the console backend printed codes and password links there."""
    lab = env(web_origin="https://lab.example", sign_up="closed", secret_key="k" * 60, debug=False)
    assert mailers(lab)["default"]["BACKEND"].endswith(".dummy.EmailBackend")
    assert mailers(env())["default"]["BACKEND"].endswith(".console.EmailBackend")
