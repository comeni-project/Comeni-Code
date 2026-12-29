"""Verify sees every live draft (M6.1 spec, M6LD.1–M6LD.2). Needs Compose's Postgres."""

import pytest

from code_api.accounts.models import User
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_schema import Level, Link, Problem
from code_schema.edits import SetFields, SetLinks
from code_schema.node import NodeFields
from code_schema.vocabulary import LinkKind

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]


def new(node_id: str, by: User) -> Draft:
    return drafts.open_new(
        node_id,
        NodeFields(
            title=node_id.replace("-", " ").capitalize(),
            claim=f"The claim of {node_id}.",
            region="transcriptomics",
            level=Level.FOUNDATIONS,
            minutes=10,
        ),
        by=by,
    )


def link(draft: Draft, kind: LinkKind, *targets: str, by: User) -> None:
    links = [Link(target, f"A reason to reach {target} for the test.") for target in targets]
    number = drafts.latest(draft).number
    drafts.save(
        draft,
        based_on=number,
        edit=SetLinks(link_kind=kind, links=tuple(links)),
        by=by,
    )


def codes(problems: list[Problem]) -> list[str]:
    return [problem.code for problem in about_links(problems)]


def about_links(problems: list[Problem]) -> list[Problem]:
    """Without CS0340: these drafts hold no try question, and that advice is not about links."""
    return [problem for problem in problems if problem.code != "CS0340"]


def test_a_link_to_a_live_draft_is_a_warning(ada: User) -> None:
    new("node-a", ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    problems = drafts.Look(b).problems
    [warning] = [problem for problem in problems if problem.code == "CA0224"]
    assert warning.message == "needs node-a, a draft that has not landed"
    assert warning.file == "transcriptomics/node-b/node.yaml"
    assert warning.line is not None
    assert not warning.refuses
    assert not [problem for problem in problems if problem.refuses]


def test_a_goes_deeper_link_is_worded_with_a_space(ada: User) -> None:
    a = new("node-a", ada)
    drafts.save(  # goes deeper never points down: raise node-a above node-b
        a,
        based_on=1,
        edit=SetFields(level=Level.ADVANCED),
        by=ada,
    )
    b = new("node-b", ada)
    link(b, "goes-deeper", "node-a", by=ada)
    messages = [p.message for p in drafts.Look(b).problems if p.code == "CA0224"]
    assert messages == ["goes deeper node-a, a draft that has not landed"]


def test_another_drafts_own_problem_does_not_show(ada: User) -> None:
    a = new("node-a", ada)
    link(a, "goes-deeper", "no-such-node", by=ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    assert "CS0501" not in codes(drafts.Look(b).problems)
    assert "CS0501" in codes(drafts.Look(a).problems)


def test_a_problem_a_draft_causes_elsewhere_shows_on_it(ada: User) -> None:
    # salmon (indexed) lists kallisto as related; a draft of kallisto drops salmon, so salmon's
    # written half is now the one alone: CS0502, filed on salmon's file.
    kallisto = drafts.open_existing("kallisto", by=ada)
    link(kallisto, "related", by=ada)
    [problem] = [p for p in drafts.Look(kallisto).problems if p.code == "CS0502"]
    assert problem.file == "transcriptomics/salmon/node.yaml"


def test_a_cycle_of_two_drafts_shows_on_both(ada: User) -> None:
    a, b = new("node-a", ada), new("node-b", ada)
    link(a, "needs", "node-b", by=ada)
    link(b, "needs", "node-a", by=ada)
    assert "CS0504" in codes(drafts.Look(a).problems)
    assert "CS0504" in codes(drafts.Look(b).problems)


def test_a_discarded_draft_is_not_a_node(ada: User) -> None:
    a = new("node-a", ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    drafts.discard(a, by=ada)
    found = drafts.Look(b).problems
    assert "CS0501" in codes(found)
    assert "CA0224" not in codes(found)


def test_a_live_draft_of_an_indexed_node_is_just_a_node(ada: User) -> None:
    drafts.open_existing("tpm", by=ada)
    b = new("node-b", ada)
    link(b, "needs", "tpm", by=ada)
    assert about_links(drafts.Look(b).problems) == []


def test_a_draft_that_does_not_read_stays_out(ada: User) -> None:
    a = new("node-a", ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    latest = drafts.latest(a)
    latest.texts["node.yaml"] = "title: [\n"
    latest.save(update_fields=["texts"])
    found = drafts.Look(b).problems
    assert "CS0501" in codes(found)


def test_the_checklist_passes_verify_with_a_warning(ada: User) -> None:
    new("node-a", ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    [clean] = [item for item in drafts.Look(b).checklist if item.rule == "verifies clean"]
    assert clean.passed


def test_another_drafts_typo_never_blocks_this_one(ada: User) -> None:
    # #340: the other draft's CS0501 says "closest is zebra-reads" once zebra-reads is in place;
    # its wording changes, not its cause, so it stays the other draft's problem.
    zebra = new("zebra-reads", ada)
    other = new("other-node", ada)
    link(other, "goes-deeper", "zebra-read", by=ada)
    assert "closest is `zebra-reads`" in " ".join(p.message for p in drafts.Look(other).problems)
    assert about_links(drafts.Look(zebra).problems) == []


def test_a_draft_that_does_not_read_is_no_target(ada: User) -> None:
    # #341: a link to it is CS0501 only, never also CA0224.
    a = new("node-a", ada)
    b = new("node-b", ada)
    link(b, "needs", "node-a", by=ada)
    latest = drafts.latest(a)
    latest.texts["node.yaml"] = "title: [\n"
    latest.save(update_fields=["texts"])
    assert codes(drafts.Look(b).problems) == ["CS0501"]
