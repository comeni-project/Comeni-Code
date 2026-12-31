"""Mail really sent, to a relay on this machine that speaks as each kind does (H8)."""

import datetime
import smtplib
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
from django.test import Client

from code_api.accounts.models import User
from code_api.installation import services as installation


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


def set_mail(relay: Relay, by: User, **more: str) -> None:
    given = {
        "mail.host": "localhost",
        "mail.port": str(relay.server_address[1]),
        "mail.security": relay.security,
        "mail.from": "Lab <code@lab.example>",
    }
    installation.keep("mail", given | more, by=by.pk)


@pytest.fixture
def really(settings: Any) -> None:
    """Through our own backend, which Django's test runner replaces."""
    settings.MAILERS = {"default": {"BACKEND": "code_api.installation.mail.Backend"}}


@pytest.mark.django_db
@pytest.mark.parametrize("relay", ["starttls", "tls", "none"], indirect=True)
def test_a_mail_arrives_protected_as_the_page_says(relay: Relay, otto: User, really: None) -> None:
    set_mail(relay, otto)
    EmailMessage("Your code", "123456", None, ["ada@lab.example"]).send()
    [(protected, body)] = relay.got
    assert "123456" in body and "Lab <code@lab.example>" in body
    assert protected == (relay.security != "none")


@pytest.mark.django_db
@pytest.mark.parametrize("relay", ["starttls"], indirect=True)
def test_files_win_over_the_page(relay: Relay, otto: User, really: None, settings: Any) -> None:
    set_mail(relay, otto, **{"mail.host": "nowhere.invalid"})
    settings.CODE_SMTP_HOST = "localhost"
    settings.CODE_SMTP_PORT = relay.server_address[1]
    EmailMessage("Your code", "123456", None, ["ada@lab.example"]).send()
    assert len(relay.got) == 1


@pytest.mark.django_db
def test_a_real_address_without_a_server_writes_no_mail_to_its_log(
    really: None, settings: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """Self-hosting part 5, A3: the console backend printed codes and password links there."""
    for origin, printed in (("http://127.0.0.1:8090", True), ("https://lab.example", False)):
        settings.CODE_WEB_ORIGIN = origin
        EmailMessage("Your code", "123456", None, ["ada@lab.example"]).send()
        assert ("123456" in capsys.readouterr().out) is printed


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


@pytest.mark.django_db
@pytest.mark.parametrize("relay", ["none"], indirect=True)
def test_the_test_mails_who_asks(relay: Relay, otto: User, operator: Client, really: None) -> None:
    set_mail(relay, otto)
    answer = operator.post("/api/studio/settings/mail/test")
    assert answer.json() == {"says": f"Sent to {otto.email}."} and otto.email in relay.got[0][1]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("raised", "says"),
    [
        (smtplib.SMTPAuthenticationError(535, b"no hunter2"), "refuses this user or password"),
        (smtplib.SMTPSenderRefused(550, b"no", "x"), "refuses this sender"),
        (smtplib.SMTPRecipientsRefused({}), "does not take mail for"),
        (smtplib.SMTPServerDisconnected("gone"), "Is its protection right"),
        (TimeoutError("slow"), "cannot be reached"),
    ],
)
def test_a_test_that_fails_says_what_the_server_said(
    operator: Client, monkeypatch: pytest.MonkeyPatch, raised: Exception, says: str
) -> None:
    def fail(message: EmailMessage) -> int:
        raise raised

    monkeypatch.setattr(EmailMessage, "send", fail)
    answer = operator.post("/api/studio/settings/mail/test")
    assert (answer.status_code, answer.json()["code"]) == (502, "CA0126")
    assert says in answer.json()["detail"] and "hunter2" not in answer.content.decode()


@pytest.mark.django_db
def test_the_server_is_given_the_user_and_the_password_and_ten_seconds(
    otto: User, really: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: dict[str, Any] = {}

    class Server:
        def __init__(self, **asked: Any) -> None:
            given.update(asked)

        def send_messages(self, messages: list[EmailMessage]) -> int:
            return len(messages)

    monkeypatch.setattr("code_api.installation.mail.SMTP", Server)
    values = {"host": "relay.example", "user": "ada", "password": "hunter2", "from": "c@d.org"}
    installation.keep("mail", {f"mail.{k}": v for k, v in values.items()}, by=otto.pk)
    EmailMessage("Your code", "123456", None, ["ada@lab.example"]).send()
    assert (given["username"], given["password"], given["timeout"]) == ("ada", "hunter2", 10)
    assert (given["port"], given["use_tls"], given["use_ssl"]) == (587, True, False)


@pytest.mark.django_db
def test_a_setting_no_mail_can_be_made_with_is_said(
    operator: Client, really: None, settings: Any
) -> None:
    """`.env` is not checked as the page is."""
    settings.CODE_SMTP_HOST, settings.CODE_EMAIL_FROM = "smtp..example", "c@d.org"
    settings.CODE_SMTP_PORT = 587
    answer = operator.post("/api/studio/settings/mail/test")
    assert (answer.status_code, answer.json()["code"]) == (502, "CA0126")
