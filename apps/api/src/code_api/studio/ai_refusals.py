"""Why a model's proposal, or an author's ask for one, is refused (M5.2 spec)."""

from collections.abc import Iterator
from contextlib import contextmanager

from code_api.errors import DomainError


class DraftingError(DomainError):
    """A refusal of AI drafting; a proposal the worker refuses keeps its code and sentence."""

    status = 422


class ModelRefused(DraftingError):
    """The gateway gave no answer: no model for the site, a cap, a failed call."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


class WrongTarget(DraftingError):
    """The ask or the reply names something other than one item this can draft."""

    code = "CA0500"


class BadSource(DraftingError):
    code = "CA0501"


class InvalidEdit(DraftingError):
    """What would be kept does not validate, or is not the item's shape."""

    code = "CA0502"


class Unresolved(DraftingError):
    """The conflicts with a person's edits were not each resolved."""

    code = "CA0503"


class CopyChanged(DraftingError):
    """The composer's working copy is not the one the proposal was made from."""

    code = "CA0506"


class ProposalClosed(DraftingError):
    """The proposal cannot take this step."""

    code = "CA0507"


class NoSuchPrompt(DraftingError):
    code = "CA0508"
    says = "This prompt version is unavailable."


class NoSuchProposal(DomainError):
    code, status = "CA0201", 404
    says = "No proposal in this draft has that id."


@contextmanager
def model_values() -> Iterator[None]:
    """Around code that reads a model's values: a wrong shape in them is a refusal of the edit,
    never a 500."""
    try:
        yield
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, StopIteration) as error:
        raise InvalidEdit(f"The proposed edit is invalid: {error}"[:500]) from error
