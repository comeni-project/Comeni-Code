"""What people do on a new site, asked through its own web server (ops/site/check.sh). It runs in
the API's container, which has `requests` and can reach `web`:

    python - first PASSWORD    # an operator adds Ada, who sets a password and finishes a node
    python - later COOKIES     # Ada, still signed in, finds her answers; prints nothing
    python - more COOKIES N    # she finds her N answers, and finishes one lesson more
    python - leaves -          # Bob deletes his account
    python - restored -        # Ada signs in again and finds her answers; Bob is still gone
    python - told PASSWORD     # prints what the operator is told

`first` prints Ada's cookies, for `later`."""

import json
import sys
import uuid
from datetime import UTC, datetime
from typing import Any

import requests
import urllib3

urllib3.disable_warnings()
SITE = "https://code.test"
AUTH = "/_allauth/browser/v1/auth"


class Person:
    """A browser: it keeps its cookies and sends the token a write needs."""

    def __init__(self, cookies: dict[str, str] | None = None) -> None:
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update(Host="code.test", Origin=SITE, Referer=f"{SITE}/")
        self.session.cookies.update(cookies or {})
        self.ask("GET", "/api/me")

    def ask(self, how: str, path: str, body: Any = None, expect: int = 200) -> Any:
        token = self.session.cookies.get("csrftoken", "")
        answer = self.session.request(
            how, f"https://web{path}", json=body, headers={"X-CSRFToken": token}, timeout=20
        )
        if answer.status_code != expect:
            sys.exit(
                f"{how} {path} answered {answer.status_code}, not {expect}: {answer.text[:400]}"
            )
        return answer.json() if answer.content else None

    def signs_in(self, email: str, password: str) -> None:
        self.ask("POST", f"{AUTH}/login", {"email": email, "password": password})


def answers(ada: Person) -> list[Any]:
    me = ada.ask("GET", "/api/me")["user"]
    if me is None:
        sys.exit("Ada is not signed in")
    found: list[Any] = ada.ask("GET", f"/api/account/evidence?account={me['public_id']}&after=0")[
        "entries"
    ]
    return found


def joins(op: Person, who: str) -> Person:
    email, own = f"{who}@example.org", f"{who}'s own password"
    link = op.ask("POST", "/api/people", {"email": email, "role": "", "name": ""}, 201)
    key = link["link"].split("#", 1)[1]
    person = Person()
    person.ask("POST", f"{AUTH}/password/reset", {"key": key, "password": own}, 401)
    person.signs_in(email, own)
    return person


def leaves(_: str) -> None:
    bob = Person()
    bob.signs_in("bob@example.org", "bob's own password")
    bob.ask("POST", "/api/account/delete", None, 204)


def restored(_: str) -> None:
    ada = Person()
    ada.signs_in("ada@example.org", "ada's own password")
    if len(answers(ada)) != 1:
        sys.exit("what Ada finished is not in the copy")
    body = {"email": "bob@example.org", "password": "bob's own password"}
    Person().ask("POST", f"{AUTH}/login", body, 400)


def told(password: str) -> None:
    op = Person()
    op.signs_in("op@example.org", password)
    print("\n".join(each["says"] for each in op.ask("GET", "/api/studio/notices")))


def first(password: str) -> None:
    op = Person()
    op.signs_in("op@example.org", password)
    ada = joins(op, "ada")
    joins(op, "bob")
    finishes(ada, 0)
    if len(answers(ada)) != 1:
        sys.exit("what Ada finished was not kept")
    print(json.dumps({"sessionid": ada.session.cookies["sessionid"]}))


def finishes(ada: Person, lesson: int) -> None:
    lessons = ada.ask("GET", "/api/explore")["topics"]
    node = ada.ask("GET", f"/api/nodes/{lessons[lesson]['id']}")
    me = ada.ask("GET", "/api/me")["user"]
    done = [
        {
            "id": str(uuid.uuid4()),
            "v": 1,
            "at": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "node": node["id"],
            "kind": "known",
            "source": "own-word",
        }
    ]
    ada.ask("POST", "/api/account/evidence", {"account": me["public_id"], "entries": done})


def more(cookies: str) -> None:
    ada = Person(json.loads(cookies))
    held, expected = len(answers(ada)), int(sys.argv[3])
    if held != expected:
        sys.exit(f"Ada finished {expected} lessons and {held} are there")
    finishes(ada, held)


def later(cookies: str) -> None:
    if len(answers(Person(json.loads(cookies)))) != 1:
        sys.exit("what Ada finished is gone")


if __name__ == "__main__":
    walks = {"first": first, "later": later, "leaves": leaves, "restored": restored, "told": told}
    walks["more"] = more
    walks[sys.argv[1]](sys.argv[2])
