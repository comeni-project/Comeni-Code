"""GET /api/nodes/{node_id}: one node from the index, with its neighbours (M1 part 6 spec, M1P6.3).

Read-only: the index is written only by `rebuild_index`. Six queries per node, whatever its size;
its image files are served apart (M6IM.3). An id not in the index is a normal case (M1P5.3): 404, or
503 when no build was ever applied.
"""

from typing import Annotated

from django.http import HttpRequest, HttpResponse
from ninja import Query, Router

from code_api.content import problems, reads
from code_api.content.models import Node, NodeProblem
from code_api.content.schemas import (
    AnswerIn,
    AnswerOut,
    ExamPoolOut,
    NodeOut,
    TopicPoolOut,
)
from code_api.errors import DomainError, Message
from code_schema.problem_file import ProblemFile

router = Router(tags=["content"])
pools = Router(tags=["content"])
MAX_TOPICS = 15  # a test of 30 questions, two a topic (M8.7 spec, S1)


class NoSuchImage(DomainError):
    code, status = "CA0008", 404

    def __init__(self, node_id: str, file: str) -> None:
        super().__init__(f"{node_id} has no image {file}.")


@router.get(
    "/{node_id}",
    response={200: NodeOut, 404: Message, 503: Message},
    summary="A node and its neighbours",
)
def node(request: HttpRequest, node_id: str) -> NodeOut:
    found = reads.node(node_id)
    if found is None:
        raise reads.missing([node_id])
    return found


@router.get(
    "/{node_id}/exam",
    response={200: ExamPoolOut, 404: Message, 422: Message, 503: Message},
    summary="A node's exam pool",
)
def exam(request: HttpRequest, node_id: str, seed: str = "0") -> TopicPoolOut:
    """A question that varies is drawn from the seed: the same one always gives the same pool
    (M8.6 spec, V4)."""
    found = reads.exam(node_id, problems.seed_of(seed))
    if found is None:
        raise reads.missing([node_id])
    return found


@router.get(
    "/{node_id}/images/{file}",
    response={200: None, 404: Message, 503: Message},
    summary="A node's image file",
)
def image(request: HttpRequest, node_id: str, file: str) -> HttpResponse:
    """The file as it landed, cached a day: a new file lands under its node's new build (M6IM.3)."""
    found = reads.image(node_id, file)
    if found is None:
        if not Node.objects.filter(id=node_id).exists():
            raise reads.missing([node_id])
        raise NoSuchImage(node_id, file)
    data, media_type = found
    answer = HttpResponse(data, content_type=media_type)
    answer["Cache-Control"] = "public, max-age=86400"
    return answer


ANSWER_BYTES = 1_000_000  # the largest allowed problem's answer is ~660 KB (M6LP.4)


def _problem(
    node_id: str, seed: str, version: str, answer: str | None = None
) -> tuple[ProblemFile, int]:
    """The node's problem and the learner's seed, or why not, in the order M6LP.3 gives."""
    if not Node.objects.filter(id=node_id).exists():
        raise reads.missing([node_id])
    row = NodeProblem.objects.filter(node_id=node_id).first()
    if row is None:
        raise problems.NoProblem(node_id)
    found = problems.seed_of(seed)
    if answer is not None and len(answer.encode("utf-8", "surrogatepass")) > ANSWER_BYTES:
        raise problems.AnswerTooLong()
    problem = problems.stored(row)
    if problems.version(problem) != version:
        raise problems.ProblemChanged()
    return problem, found


@router.get(
    "/{node_id}/problem/dataset",
    response={200: None, 404: Message, 409: Message, 422: Message, 503: Message},
    summary="A learner's dataset for the node's problem",
)
def dataset(request: HttpRequest, node_id: str, seed: str = "", version: str = "") -> HttpResponse:
    """The file made from the seed: the same URL always gives the same bytes (M6LP.3)."""
    made = problems.dataset(*_problem(node_id, seed, version))
    answer = HttpResponse(made.text, content_type="text/plain; charset=utf-8")
    answer["Content-Disposition"] = f'attachment; filename="{made.name}"'
    answer["Cache-Control"] = "private, max-age=86400"
    return answer


@router.post(
    "/{node_id}/problem/answer",
    response={200: AnswerOut, 404: Message, 409: Message, 422: Message, 503: Message},
    summary="A learner's answer to the node's problem, checked by its kit",
)
def answer(request: HttpRequest, node_id: str, sent: AnswerIn) -> AnswerOut:
    """Right or not, the kit's sentence, the callouts its mistakes point to; nothing is kept."""
    found = _problem(node_id, sent.seed, sent.version, sent.answer)
    return problems.verdict(*found, sent.answer)


@pools.get(
    "",
    response={200: list[TopicPoolOut], 422: Message, 503: Message},
    summary="Several nodes' exam pools",
)
def exams(
    request: HttpRequest,
    node: Annotated[list[str], Query(min_length=1, max_length=MAX_TOPICS)],
    seed: str = "0",
) -> list[TopicPoolOut]:
    """What a self-test is put together from, in one request (M8.7 spec, S6). A node that is gone
    is left out."""
    found = reads.exams(node, problems.seed_of(seed))
    if not found:
        reads.require_built()
    return found
