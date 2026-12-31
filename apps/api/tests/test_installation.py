"""The Settings page's own settings (settings 1, S1 to S4, S10, S11). Needs Compose's Postgres."""

import threading
from typing import Any

import pytest
from cryptography.fernet import Fernet
from django.db import connection, transaction
from django.test import Client

from code_api import notices, secrets
from code_api.accounts.models import User
from code_api.config.env import Env
from code_api.installation import services as installation
from code_api.installation.services import Kept

pytestmark = pytest.mark.django_db
BASE = "/api/studio/settings"


@pytest.fixture(autouse=True)
def _a_real_address(settings: Any) -> None:
    settings.CODE_WEB_ORIGIN, settings.CODE_SIGN_UP = "https://lab.example", None


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def put(client: Client, group: str, **values: str | None) -> Any:
    given = {f"{group.split('-')[0]}.{name}": value for name, value in values.items()}
    return client.put(f"{BASE}/{group}", {"values": given}, content_type="application/json")


def shown(client: Client, group: str) -> Any:
    [found] = [each for each in client.get(BASE).json()["groups"] if each["key"] == group]
    return found


MAIL = {"host": "smtp.example.org", "user": "ada", "password": "hunter2", "from": "c@example.org"}


def test_only_operators_open_it(grace: User) -> None:
    client = Client()
    client.force_login(grace)
    assert client.get(BASE).status_code == 403
    assert put(client, "site", run_by="Me").status_code == 403
    assert client.post(f"{BASE}/mail/test").status_code == 403


def test_a_setting_is_kept_and_read_at_once(operator: Client, otto: User) -> None:
    answer = put(operator, "site", run_by="  Genomics Lab  ")
    assert answer.status_code == 200, answer.content
    assert shown(operator, "site")["options"][0]["value"] == "Genomics Lab"
    assert Client().get("/api/me").json()["site"]["run_by"] == "Genomics Lab"
    assert Kept.objects.get().changed_by == otto
    put(operator, "site", run_by=" ")
    assert installation.get("site", "site.run_by") is None and not Kept.objects.exists()


def test_a_variable_wins_and_locks_its_whole_group(operator: Client, settings: Any) -> None:
    put(operator, "mail", **MAIL)
    settings.CODE_SMTP_HOST, settings.CODE_SMTP_USER = "from.the.file", "file"
    settings.CODE_SMTP_PASSWORD = None
    found = shown(operator, "mail")
    assert found["locked"] == "CODE_SMTP_HOST"
    assert [option["value"] for option in found["options"]][:1] == ["from.the.file"]
    assert installation.get("mail", "mail.password") is None  # not the page's, for the file's user
    refused = put(operator, "mail", **MAIL)
    assert (refused.status_code, refused.json()["code"]) == (409, "CA0124")


@pytest.mark.parametrize(
    ("group", "values", "status", "says"),
    [
        ("nothing", {}, 404, "No setting"),
        ("site", {"nothing": "x"}, 404, "No setting"),
        ("site", {"run_by": "x" * 301}, 422, "at most 300"),
        ("mail", MAIL | {"host": "smtp://example.org"}, 422, "is a name"),
        ("mail", MAIL | {"port": "70000"}, 422, "from 1 to 65535"),
        ("mail", MAIL | {"security": "maybe"}, 422, "STARTTLS, TLS, None"),
        ("mail", MAIL | {"from": "Code"}, 422, "is an email address"),
        ("mail", MAIL | {"from": None}, 422, "who mail comes from"),
        ("people", {"sign_up": "open"}, 422, "set up mail first"),
        ("github-sign-in", {"client_id": "Iv1"}, 422, "and its secret"),
    ],
)
def test_what_cannot_be_kept(
    operator: Client, group: str, values: dict[str, str | None], status: int, says: str
) -> None:
    answer = put(operator, group, **values)
    assert answer.status_code == status, answer.content
    assert answer.json()["code"] == {404: "CA0123", 422: "CA0125"}[status]
    assert says in answer.json()["detail"] and not Kept.objects.exists()


def test_a_password_is_never_sent_back_and_stays_when_left_out(operator: Client) -> None:
    assert "hunter2" not in put(operator, "mail", **MAIL).content.decode()
    assert not Kept.objects.filter(value__contains="hunter2").exists()
    [password] = [o for o in shown(operator, "mail")["options"] if o["kind"] == "secret"]
    assert (password["value"], password["has_secret"]) == (None, True)
    left_out = {name: value for name, value in MAIL.items() if name != "password"}
    assert put(operator, "mail", **left_out | {"from": "d@example.org"}).status_code == 200
    assert installation.get("mail", "mail.password") == "hunter2"


@pytest.mark.parametrize("change", [{"host": "evil.example"}, {"port": "25"}, {"security": "none"}])
def test_a_password_goes_to_no_other_server(operator: Client, change: dict[str, str]) -> None:
    put(operator, "mail", **MAIL)
    left_out = {name: value for name, value in MAIL.items() if name != "password"} | change
    answer = put(operator, "mail", **left_out)
    assert answer.status_code == 422 and "password again" in answer.json()["detail"]
    assert installation.get("mail", "mail.host") == "smtp.example.org"


def test_a_server_that_asks_for_no_user_needs_no_password(operator: Client) -> None:
    put(operator, "mail", **MAIL)
    plain = {"host": "relay.example", "from": "c@example.org"}
    assert put(operator, "mail", **plain).status_code == 200
    assert not Kept.objects.filter(key="mail.password").exists()


@pytest.mark.parametrize(
    ("changed", "says"),
    [
        ({"host": "smtp..example.org"}, "mail server's name"),
        ({"host": f"{'x' * 64}.org"}, "mail server's name"),
        ({"from": "Lab\u2028x <c@example.org>"}, "one line"),
        ({"user": "zoë"}, "plain letters"),
        ({"password": "pässword"}, "plain letters"),
    ],
)
def test_what_no_mail_could_be_sent_with(
    operator: Client, changed: dict[str, str], says: str
) -> None:
    answer = put(operator, "mail", **MAIL | changed)
    assert answer.status_code == 422 and says in answer.json()["detail"]


def test_a_name_with_a_full_stop_is_quoted_and_a_password_is_kept_as_typed(
    operator: Client,
) -> None:
    given = MAIL | {"from": "Dr. Lab <c@example.org>", "password": " a b "}
    assert put(operator, "mail", **given).status_code == 200
    now = installation.values("mail")
    assert (now["mail.from"], now["mail.password"]) == ('"Dr. Lab" <c@example.org>', " a b ")


@pytest.mark.django_db(transaction=True)
def test_two_saves_never_mix_a_server_and_anothers_password(otto: User) -> None:
    """The second waits, and then finds that the password is not for its server."""
    first = {f"mail.{name}": value for name, value in MAIL.items()}
    installation.keep("mail", first | {"mail.host": "evil.example"}, by=otto.pk)
    answers: list[str] = []

    def second() -> None:
        try:
            given = first | {"mail.host": "evil.example", "mail.password": None}
            installation.keep("mail", given, by=otto.pk)
            answers.append("kept")
        except installation.NotThat:
            answers.append("refused")
        finally:
            connection.close()

    other = threading.Thread(target=second)
    with transaction.atomic():
        installation.keep("mail", first, by=otto.pk)
        other.start()
        other.join(1)
        assert answers == []  # it waits
    other.join(20)
    assert answers == ["refused"]
    assert installation.get("mail", "mail.host") == "smtp.example.org"


def test_a_secret_that_cannot_be_read_is_said(operator: Client, settings: Any) -> None:
    put(operator, "mail", **MAIL)
    assert not any("cannot be read" in notice.says for notice in notices.now())
    settings.CODE_SETTINGS_KEY = Fernet.generate_key().decode()
    assert any("mail.password" in notice.says for notice in notices.now())


def test_github_stays_while_it_is_the_operators_only_way_in(operator: Client, otto: User) -> None:
    put(operator, "github-sign-in", client_id="Iv1.kept", client_secret="hunter2")
    otto.set_unusable_password()
    otto.save()
    operator.force_login(otto)
    answer = put(operator, "github-sign-in", client_id="")
    assert answer.status_code == 422 and "nobody could sign in" in answer.json()["detail"]
    otto.set_password("a long enough one")
    otto.save()
    operator.force_login(otto)
    assert put(operator, "github-sign-in", client_id="").status_code == 200


def test_emptying_the_server_forgets_its_password(operator: Client) -> None:
    put(operator, "mail", **MAIL)
    assert put(operator, "mail", host="").status_code == 200
    assert not Kept.objects.exists()


def test_sign_up_opens_with_mail_and_mail_stays_while_it_is_open(operator: Client) -> None:
    assert Client().get("/api/me").json()["site"]["sign_up"] is False
    put(operator, "mail", **MAIL)
    assert put(operator, "people", sign_up="open").status_code == 200
    assert Client().get("/api/me").json()["site"] | {"run_by": None} == {
        "authoring": True,
        "sign_up": True,
        "mail": True,
        "run_by": None,
    }
    answer = put(operator, "mail", host="")
    assert answer.status_code == 422 and "Close it first" in answer.json()["detail"]
    put(operator, "people", sign_up="closed")
    assert put(operator, "mail", host="").status_code == 200


def test_open_in_files_without_mail_stays_closed_and_is_said(
    operator: Client, settings: Any
) -> None:
    settings.CODE_SIGN_UP = "open"
    assert Client().get("/api/me").json()["site"]["sign_up"] is False
    assert any("CODE_SIGN_UP=open" in notice.says for notice in notices.now())


def test_github_signs_in_with_the_kept_client(operator: Client) -> None:
    def offered() -> list[str]:
        found = Client().get("/_allauth/browser/v1/config").json()["data"]["socialaccount"]
        return [provider["client_id"] for provider in found["providers"]]

    assert offered() == []
    assert shown(operator, "github-sign-in")["note"].endswith(
        "https://lab.example/_allauth/accounts/github/login/callback/"
    )
    put(operator, "github-sign-in", client_id="Iv1.kept", client_secret="hunter2")
    assert offered() == ["Iv1.kept"]
    sent = Client().post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "github", "callback_url": "/", "process": "login"},
    )
    assert sent.status_code == 302 and "client_id=Iv1.kept" in sent["Location"]
    again = put(operator, "github-sign-in", client_id="Iv1.other")
    assert again.status_code == 422 and "again" in again.json()["detail"]


def test_a_backup_address_never_shows_its_password(operator: Client, settings: Any) -> None:
    settings.CODE_BACKUPS = "rest:https://ada:hunter2@backups.example.org/"
    page = operator.get(BASE)
    assert "hunter2" not in page.content.decode()
    assert "To another server (rest)" in page.content.decode()


def test_every_setting_names_a_variable_there_is(settings: Any) -> None:
    for group in installation.groups().values():
        for option in group.options:
            assert option.variable.removeprefix("CODE_").lower() in Env.model_fields
            assert hasattr(settings, option.variable)
            assert len(option.help) <= 120


def test_a_secret_is_sealed_by_the_sites_own_key(settings: Any) -> None:
    settings.CODE_SETTINGS_KEY = None
    sealed = secrets.seal("hunter2")
    assert b"hunter2" not in sealed and secrets.open_(sealed) == "hunter2"
    settings.SECRET_KEY = "another" * 10
    assert secrets.open_(sealed) is None
