"""The accounts an operator runs (self-hosting part 5, A1, A2, A7 to A9). Needs Compose's Postgres
and Redis."""

import json
import re
import threading
import uuid
from datetime import datetime, timedelta
from typing import Any
from unittest import mock

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.core import mail
from django.core.management import call_command
from django.db import connection
from django.test import Client, override_settings
from django.utils import timezone

from code_api.accounts import people
from code_api.accounts.access import RoleTooLow
from code_api.accounts.models import AccessEvent, User
from code_api.accounts.roles import Role

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
PASSWORD = "a long new password"


def person(email: str, role: str = "", password: str | None = "x" * 12, **more: Any) -> User:
    user = User.objects.create_user(email, password, role=role, **more)
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user


@pytest.fixture
def op() -> User:
    return person("op@example.org", Role.OPERATOR, name="Op")


@pytest.fixture
def his(op: User) -> Client:
    client = Client()
    client.force_login(op)
    return client


def add(client: Client, email: str = "new@example.org", role: str = "", name: str = "") -> Any:
    body = {"email": email, "role": role, "name": name}
    return client.post("/api/people", body, content_type="application/json")


def at(user: User, step: str) -> str:
    return f"/api/people/{user.public_id}/{step}"


def role(client: Client, user: User, to: str) -> Any:
    return client.post(at(user, "role"), {"role": to}, content_type="application/json")


def code(answer: Any) -> tuple[int, str]:
    return answer.status_code, answer.json()["code"]


def works(link: str) -> bool:
    key = link.split("#", 1)[1]
    answer = Client().get(f"{AUTH}/password/reset", headers={"X-Password-Reset-Key": key})
    return bool(answer.status_code == 200)


def use(link: str, password: str = PASSWORD) -> int:
    body = json.dumps({"key": link.split("#", 1)[1], "password": password})
    answer = Client().post(f"{AUTH}/password/reset", body, content_type="application/json")
    return int(answer.status_code)


def signs_in(email: str, password: str = PASSWORD) -> bool:
    body = json.dumps({"email": email, "password": password})
    answer = Client().post(f"{AUTH}/login", body, content_type="application/json")
    return bool(answer.status_code == 200)


# ── Adding, and the link ─────────────────────────────────────────────────────────────────────────


def test_an_added_person_sets_a_password_and_signs_in(his: Client, settings: Any) -> None:
    answer = add(his, " Ada@Example.org ", "author", "Ada")
    assert answer.status_code == 201
    said = answer.json()
    assert said["person"]["state"] == "no-password" and said["person"]["role"] == "author"
    assert said["link"].startswith(f"{settings.CODE_WEB_ORIGIN}/set-password#")
    assert not signs_in("ada@example.org")
    assert use(said["link"]) == 401  # set: now sign in
    assert signs_in("ada@example.org") and signs_in("Ada@Example.ORG")
    assert use(said["link"]) == 400  # once


def test_an_address_with_an_account_is_refused_saying_which(his: Client, op: User) -> None:
    ada = person("ada@example.org")
    active = add(his, "ADA@example.org")
    assert code(active) == (409, "CA0107") and "deactivated" not in active.json()["detail"]
    people.deactivate(ada.public_id, by=op)
    stopped = add(his, "ada@example.org")
    assert code(stopped) == (409, "CA0107") and "deactivated" in stopped.json()["detail"]


def test_an_unverified_sign_up_gives_way_to_the_person_added(his: Client) -> None:
    squatter = User.objects.create_user("new@example.org", "x" * 12, name="Squatter")
    EmailAddress.objects.create(user=squatter, email=squatter.email, verified=False, primary=True)
    assert add(his).status_code == 201
    made = User.objects.get(email="new@example.org")
    assert (made.pk == squatter.pk, made.name, made.has_usable_password()) == (False, "", False)


@pytest.mark.parametrize("wrong", ["", "ada", "ada@", f"{'a' * 60}@{'b' * 60}.{'c' * 200}.org"])
def test_only_an_address_is_added(his: Client, wrong: str) -> None:
    assert add(his, wrong).status_code == 422


def test_a_newer_link_kills_the_older(his: Client) -> None:
    first = add(his).json()["link"]
    made = User.objects.get(email="new@example.org")
    second = his.post(at(made, "link")).json()["link"]
    assert (works(first), works(second)) == (False, True)


def test_a_link_dies_when_the_person_signs_in(his: Client) -> None:
    ada = person("ada@example.org", password=PASSWORD)
    link = his.post(at(ada, "link")).json()["link"]
    assert works(link) and signs_in("ada@example.org") and not works(link)


def test_a_link_lasts_three_days(his: Client) -> None:
    link = add(his).json()["link"]
    where = "django.contrib.auth.tokens.PasswordResetTokenGenerator._now"
    for days, alive in ((2.9, True), (3.1, False)):
        with mock.patch(where, lambda self, d=days: datetime.now() + timedelta(days=d)):
            assert works(link) is alive


@pytest.mark.parametrize("whose", ["theirs", "the operator's"])
@pytest.mark.parametrize("change", ["role", "deactivate", "remove", "and back"])
def test_a_link_dies_with_any_change_to_either_account(op: User, whose: str, change: str) -> None:
    maker = person("maker@example.org", Role.OPERATOR)
    made, link = people.add("new@example.org", role=Role.AUTHOR, by=maker)
    changed = made if whose == "theirs" else maker
    assert works(link)
    if change == "role":
        people.change_role(changed.public_id, Role.REVIEWER, by=op)
    elif change == "remove":
        people.remove(changed.public_id, by=op)
    else:
        people.deactivate(changed.public_id, by=op)
        if change == "and back":
            people.reactivate(changed.public_id, by=op)
    assert not works(link) and use(link) == 400


def test_an_operator_stopping_leaves_anothers_link_alone(op: User) -> None:
    leaving = person("leaving@example.org", Role.OPERATOR)
    _, link = people.add("new@example.org", by=op)
    people.deactivate(leaving.public_id, by=op)
    assert works(link)


def test_a_reset_asked_for_by_mail_kills_no_link(his: Client) -> None:
    link = add(his).json()["link"]
    mail.outbox.clear()
    body = json.dumps({"email": "new@example.org"})
    Client().post(f"{AUTH}/password/request", body, content_type="application/json")
    assert works(link) and "/set-password#" in str(mail.outbox[0].body)


def test_allauth_signs_its_links_with_our_count(op: User) -> None:
    """Fails if an upgrade of allauth stops reading the setting that names our tokens."""
    from allauth.account.forms import UserTokenForm

    from code_api.accounts.links import LinkTokens

    assert isinstance(UserTokenForm.token_generator, LinkTokens)


# ── The mail ─────────────────────────────────────────────────────────────────────────────────────


def test_an_added_person_is_told_what_the_link_is(his: Client) -> None:
    said = add(his, role="author").json()
    assert said["mailed"] is True
    assert mail.outbox[0].to == ["new@example.org"]
    body = str(mail.outbox[0].body)
    assert said["link"] in body and "account" in body and "requested" not in body


def test_a_mail_that_fails_leaves_the_link(his: Client) -> None:
    with mock.patch("code_api.accounts.people.send_mail", side_effect=OSError("no relay")):
        said = add(his).json()
    assert said["mailed"] is False and works(said["link"])


# ── Roles, and stopping ──────────────────────────────────────────────────────────────────────────


def test_a_learner_gets_a_role_and_a_member_becomes_a_learner(his: Client) -> None:
    ada = person("ada@example.org")
    assert role(his, ada, "author").json()["role"] == "author"
    assert role(his, ada, "").json()["role"] == ""


def test_a_role_change_takes_effect_on_the_next_request(his: Client) -> None:
    ada = person("ada@example.org", Role.AUTHOR)
    hers = Client()
    hers.force_login(ada)
    role(his, ada, "operator")
    assert hers.get("/api/people").status_code == 200
    role(his, ada, "author")
    assert hers.get("/api/people").status_code == 403


def test_deactivate_and_reactivate(his: Client) -> None:
    ada = person("ada@example.org", Role.AUTHOR, PASSWORD)
    assert his.post(at(ada, "deactivate")).json()["state"] == "deactivated"
    assert not signs_in("ada@example.org")
    assert his.post(at(ada, "reactivate")).json()["state"] == "active"
    assert signs_in("ada@example.org")


def test_the_last_operator_who_can_sign_in_stays(op: User) -> None:
    """One who never set a password is no other operator: their link dies with whoever made it."""
    _, link = people.add("new@example.org", role=Role.OPERATOR, by=op)
    with pytest.raises(people.LastOperator):
        people.change_role(op.public_id, Role.AUTHOR, by=op)
    with pytest.raises(people.LastOperator):
        people.leave(op)
    assert works(link) and use(link) == 401
    people.leave(op)


@pytest.mark.parametrize("step", ["deactivate", "remove"])
def test_nobody_stops_themselves_here(his: Client, op: User, step: str) -> None:
    person("other@example.org", Role.OPERATOR)
    assert code(his.post(at(op, step))) == (409, "CA0121")


def test_an_operator_may_step_down_when_another_remains(his: Client, op: User) -> None:
    person("other@example.org", Role.OPERATOR)
    assert role(his, op, "reviewer").status_code == 200


def test_an_unproven_account_is_only_removed(his: Client) -> None:
    ada = User.objects.create_user("ada@example.org", "x" * 12)
    EmailAddress.objects.create(user=ada, email=ada.email, verified=False, primary=True)
    for answer in (role(his, ada, "author"), his.post(at(ada, "link"))):
        assert code(answer) == (409, "CA0119")
    assert code(his.post(at(ada, "deactivate"))) == (409, "CA0119")
    assert his.post(at(ada, "remove")).status_code == 204
    assert add(his, "ada@example.org").status_code == 201


def test_a_deactivated_account_gets_no_link(his: Client) -> None:
    ada = person("ada@example.org")
    his.post(at(ada, "deactivate"))
    assert code(his.post(at(ada, "link"))) == (409, "CA0120")


@pytest.mark.parametrize("step", ["link", "role", "deactivate", "reactivate", "remove"])
def test_a_removed_or_unknown_account_is_found_by_no_action(
    his: Client, op: User, step: str
) -> None:
    ada = person("ada@example.org")
    people.remove(ada.public_id, by=op)
    for who in (ada, User(public_id=uuid.uuid4())):
        body = {"role": "operator"} if step == "role" else {}
        answer = his.post(at(who, step), body, content_type="application/json")
        assert code(answer) == (404, "CA0109")


def test_the_next_holder_of_an_address_gets_nothing_of_the_old_account(
    his: Client, op: User
) -> None:
    ada = person("ada@example.org", Role.AUTHOR, PASSWORD, name="Ada")
    hers = Client()
    hers.force_login(ada)
    assert his.post(at(ada, "remove")).status_code == 204
    assert hers.get("/api/me").json()["user"] is None
    link = add(his, "ada@example.org").json()["link"]
    new = User.objects.get(email="ada@example.org")
    assert (new.pk == ada.pk, new.name, new.role) == (False, "", "")
    assert new.public_id != ada.public_id
    assert not signs_in("ada@example.org") and use(link) == 401


def test_an_operator_who_has_just_lost_the_role_finishes_nothing(op: User) -> None:
    late = person("late@example.org", Role.OPERATOR)
    ada = person("ada@example.org")
    people.change_role(late.public_id, Role.AUTHOR, by=op)  # `late` still says operator
    for step in (
        lambda: people.add("new@example.org", by=late),
        lambda: people.link(ada.public_id, by=late),
        lambda: people.change_role(ada.public_id, Role.OPERATOR, by=late),
        lambda: people.deactivate(ada.public_id, by=late),
        lambda: people.remove(ada.public_id, by=late),
    ):
        with pytest.raises(RoleTooLow):
            step()


@pytest.mark.parametrize("who", ["", Role.AUTHOR, Role.REVIEWER])
def test_only_an_operator_runs_accounts(client: Client, who: str) -> None:
    ada = person("ada@example.org")
    client.force_login(person("some@example.org", who))
    assert add(client).status_code == 403
    assert {client.get(f"/api/people{path}").status_code for path in ("", "/changes")} == {403}
    for step in ("link", "deactivate", "reactivate", "remove"):
        assert client.post(at(ada, step)).status_code == 403
    assert role(client, ada, "operator").status_code == 403


# ── The list ─────────────────────────────────────────────────────────────────────────────────────


@override_settings(SOCIALACCOUNT_PROVIDERS={"github": {}})
def test_the_list_says_who_there_is_and_how_they_stand(his: Client, op: User) -> None:
    person("set@example.org")
    person("none@example.org", password=None)
    github = person("github@example.org", password=None)
    SocialAccount.objects.create(user=github, provider="github", uid="1")
    User.objects.create_user("unproven@example.org", "x" * 12)
    people.deactivate(person("stopped@example.org").public_id, by=op)
    people.remove(person("gone@example.org").public_id, by=op)
    listed = his.get("/api/people?role=learner").json()
    assert {row["email"].split("@")[0]: row["state"] for row in listed["people"]} == {
        "github": "active",
        "none": "no-password",
        "set": "active",
        "stopped": "deactivated",
        "unproven": "not-verified",
    }
    assert (listed["team"], listed["learners"], listed["more"]) == (1, 5, False)
    assert set(listed["people"][0]) == {"public_id", "email", "name", "role", "state"}
    assert [row["email"] for row in his.get("/api/people").json()["people"]] == ["op@example.org"]


def test_the_list_finds_and_turns_pages(his: Client) -> None:
    for number in range(60):
        person(f"p{number:02}@example.org", name="Bo Reis" if number == 7 else "")
    first = his.get("/api/people?role=learner").json()
    second = his.get("/api/people?role=learner&page=2").json()
    assert (len(first["people"]), first["more"]) == (50, True)
    assert (len(second["people"]), second["more"]) == (10, False)
    assert second["people"][0]["email"] == "p50@example.org"
    found = his.get("/api/people?role=learner&q=reis").json()
    assert [row["email"] for row in found["people"]] == ["p07@example.org"]
    assert (found["team"], found["learners"]) == (0, 1)


def test_the_list_asks_the_same_however_many_there_are(
    his: Client, django_assert_max_num_queries: Any
) -> None:
    User.objects.bulk_create(User(email=f"m{n}@example.org", password="!") for n in range(300))
    with django_assert_max_num_queries(5):
        his.get("/api/people?role=learner")


# ── The record ───────────────────────────────────────────────────────────────────────────────────


def kept() -> list[tuple[str, str, str, str]]:
    return [
        (row.kind, row.role_from, row.role_to, row.by.email if row.by else "")
        for row in AccessEvent.objects.order_by("pk")
    ]


def test_every_change_says_who_made_it(his: Client, op: User) -> None:
    add(his, role="author")
    made = User.objects.get(email="new@example.org")
    role(his, made, "reviewer")
    role(his, made, "reviewer")  # nothing changed, nothing kept
    his.post(at(made, "link"))
    his.post(at(made, "deactivate"))
    his.post(at(made, "deactivate"))
    his.post(at(made, "reactivate"))
    his.post(at(made, "remove"))
    who = "op@example.org"
    assert kept() == [
        ("added", "", "author", who),
        ("role", "author", "reviewer", who),
        ("link", "", "", who),
        ("deactivated", "", "", who),
        ("reactivated", "", "", who),
        ("removed", "reviewer", "", who),
    ]
    changes = his.get("/api/people/changes").json()["changes"]
    assert (changes[0]["kind"], changes[0]["by"]) == ("removed", "Op")
    assert {change["who"] for change in changes} == {"Former member"}


def test_the_command_line_and_leaving_are_kept_too(op: User) -> None:
    call_command("createsuperuser", email="root@example.org", interactive=False, verbosity=0)
    root = User.objects.get(email="root@example.org")
    assert root.role == Role.OPERATOR
    people.leave(root)
    assert kept() == [("added", "", "operator", ""), ("removed", "operator", "", root_email(root))]


def test_the_first_operator_signs_in_however_their_address_was_typed(client: Client) -> None:
    with mock.patch.dict("os.environ", {"DJANGO_SUPERUSER_PASSWORD": PASSWORD}):
        call_command("createsuperuser", email="Root.R@Example.org", interactive=False, verbosity=0)
    body = {"email": "Root.R@Example.org", "password": PASSWORD}
    assert client.post(f"{AUTH}/login", body, content_type="application/json").status_code == 200


def test_a_sign_up_removed_while_its_code_is_awaited_stays_removed(his: Client) -> None:
    visitor = Client()
    asked = {"email": "late@example.org", "password": PASSWORD, "thirteen_or_older": True}
    visitor.post(f"{AUTH}/signup", asked, content_type="application/json")
    [code] = re.findall(r"^(\d{6})$", str(mail.outbox[-1].body), re.MULTILINE)
    waiting = User.objects.get(email="late@example.org")
    assert his.post(at(waiting, "remove")).status_code == 204
    late = visitor.post(f"{AUTH}/email/verify", {"key": code}, content_type="application/json")
    assert late.status_code == 400 and late.json()["errors"][0]["param"] == "key"
    assert not EmailAddress.objects.filter(email="late@example.org").exists()
    assert add(his, "late@example.org").status_code == 201


@override_settings(SOCIALACCOUNT_PROVIDERS={})
def test_a_github_sign_in_is_no_way_in_where_github_is_off(op: User) -> None:
    other = person("gh@example.org", Role.OPERATOR, password=None)
    SocialAccount.objects.create(user=other, provider="github", uid="7")
    with pytest.raises(people.LastOperator):
        people.leave(op)


def test_a_character_postgres_cannot_keep_is_refused(his: Client) -> None:
    assert add(his, name="A\x00da").status_code == 422
    assert his.get("/api/people", {"q": "a\x00"}).status_code == 422
    renamed = his.patch("/api/account", {"name": "A\x00"}, content_type="application/json")
    assert renamed.status_code == 422


def root_email(root: User) -> str:
    return f"deleted-{root.public_id}@invalid"


def test_one_accounts_history_and_the_pages_of_all(his: Client, op: User) -> None:
    ada, bo = person("ada@example.org", name="Ada"), person("bo@example.org")
    for _ in range(30):
        people.link(ada.public_id, by=op)
        people.link(bo.public_id, by=op)
    first = his.get("/api/people/changes").json()
    assert (len(first["changes"]), first["more"]) == (50, True)
    rest = his.get(f"/api/people/changes?before={first['changes'][-1]['id']}").json()
    assert (len(rest["changes"]), rest["more"]) == (10, False)
    hers = his.get(f"/api/people/changes?account={ada.public_id}").json()["changes"]
    assert (len(hers), {row["who"] for row in hers}) == (30, {"Ada"})


def test_a_person_sees_the_last_link_and_who_made_it(his: Client) -> None:
    link = add(his).json()["link"]
    use(link)
    hers = Client()
    hers.force_login(User.objects.get(email="new@example.org"))
    assert hers.get("/api/account").json()["last_link"]["by"] == "Op"
    exported = hers.get("/api/account/export").json()
    assert [(row["kind"], row["by"]) for row in exported["access"]] == [("added", "Op")]


def test_an_unproven_account_pruned_takes_its_rows() -> None:
    from code_api.accounts.account import prune_unverified

    old = User.objects.create_user("old@example.org", date_joined=timezone.now() - timedelta(8))
    AccessEvent.objects.create(account=old, kind="link")
    assert prune_unverified() == 1 and not AccessEvent.objects.exists()


# ── At once ──────────────────────────────────────────────────────────────────────────────────────


def race(*steps: Any) -> list[str]:
    barrier, said = threading.Barrier(len(steps)), []

    def run(step: Any) -> None:
        try:
            barrier.wait()
            step()
            said.append("done")
        except Exception as error:
            said.append(type(error).__name__)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(step,)) for step in steps]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    return sorted(said)


@pytest.mark.django_db(transaction=True)
def test_one_address_added_twice_at_once_is_one_account(op: User) -> None:
    said = race(
        lambda: people.add("new@example.org", by=op), lambda: people.add("NEW@example.org", by=op)
    )
    assert said == ["AlreadyThere", "done"]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("step", ["remove", "demote"])
def test_two_operators_ending_each_other_leave_one(op: User, step: str) -> None:
    other = person("other@example.org", Role.OPERATOR)

    def end(whom: User, by: User) -> Any:
        if step == "remove":
            return lambda: people.remove(whom.public_id, by=by)
        return lambda: people.change_role(whom.public_id, Role.AUTHOR, by=by)

    assert race(end(op, other), end(other, op)) == ["RoleTooLow", "done"]
    assert User.objects.filter(role=Role.OPERATOR, is_active=True).count() == 1


@pytest.mark.django_db(transaction=True)
def test_one_link_used_twice_at_once_sets_one_password(op: User) -> None:
    _, link = people.add("new@example.org", by=op)
    answers: list[int] = []
    race(
        lambda: answers.append(use(link, "the first password")),
        lambda: answers.append(use(link, "the second password")),
    )
    assert sorted(answers) == [400, 401]
