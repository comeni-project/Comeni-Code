"""One base class, one body, one handler for what the API refuses (part 4 of the refactor)."""

import importlib
import pkgutil
from collections.abc import Iterator

import pytest
from django.db import transaction
from django.test import Client, override_settings
from django.urls import path
from ninja import NinjaAPI

import code_api
from code_api.accounts.models import User
from code_api.errors import DomainError, install_refusals, sentence
from code_schema import Problem
from code_schema.diagnostics import DIAGNOSTICS

refusing = NinjaAPI(urls_namespace="errors-test")
install_refusals(refusing)


class Plain(DomainError):
    code = "CA0211"
    says = "Not now."


class WithProblems(DomainError):
    code, status = "CA0208", 422
    says = "The files would not validate."


@refusing.get("/plain")
def plain(request: object) -> None:
    raise Plain()


@refusing.get("/problems")
def problems(request: object) -> None:
    raise WithProblems(problems=[Problem(file="node.yaml", line=3, code="CS0201", message="no")])


@refusing.post("/half-done")
def half_done(request: object) -> None:
    with transaction.atomic():
        User.objects.create_user("half@example.org")
        raise Plain()


urlpatterns = [path("refusing/", refusing.urls)]
here = override_settings(ROOT_URLCONF=__name__)


@here
def test_a_refusal_is_its_class_s_status_sentence_and_code(client: Client) -> None:
    answer = client.get("/refusing/plain")
    assert answer.status_code == 409
    assert answer.json() == {"detail": "Not now.", "code": "CA0211"}


@here
def test_a_refusal_carries_the_problems_it_names(client: Client) -> None:
    answer = client.get("/refusing/problems")
    assert answer.status_code == 422
    (problem,) = answer.json()["problems"]
    assert (problem["file"], problem["line"], problem["code"]) == ("node.yaml", 3, "CS0201")
    assert "items" not in answer.json()


@here
@pytest.mark.django_db(transaction=True)
def test_a_refusal_undoes_what_the_step_had_written(client: Client) -> None:
    assert client.post("/refusing/half-done").status_code == 409
    assert not User.objects.filter(email="half@example.org").exists()


def _refusals(of: type[DomainError] = DomainError) -> Iterator[type[DomainError]]:
    for each in of.__subclasses__():
        if each.__module__.startswith("code_api."):
            yield each
        yield from _refusals(each)


def test_every_refusal_has_a_declared_code_and_an_error_status() -> None:
    for module in pkgutil.walk_packages(code_api.__path__, "code_api."):
        if "migrations" not in module.name:
            importlib.import_module(module.name)
    found = set(_refusals())
    assert len(found) > 50
    for each in found:
        if hasattr(each, "code"):  # a family, or the gateway's refusal, gives its code later
            assert each.code in DIAGNOSTICS, each
        assert 400 <= each.status < 600, each


def test_a_pure_package_s_message_becomes_a_sentence() -> None:
    assert sentence(ValueError("no figure x")) == "No figure x."


def test_no_two_answers_share_a_name() -> None:
    """OpenAPI names a type by its class, so of two with one name the web gets one (part 5 found
    accounts' `SiteOut` over the AI page's)."""
    from collections import Counter

    from ninja import Schema

    def below(kind: type) -> list[type]:
        return [found for sub in kind.__subclasses__() for found in (sub, *below(sub))]

    ours = {found for found in below(Schema) if found.__module__.startswith("code_api.")}
    names = Counter(found.__name__ for found in ours)
    assert [name for name, count in names.items() if count > 1] == []
