"""The index: approved content as tables, derived from the files and never edited (spec M1P5.4).

Only `code_api.content.index` writes these models. Nothing outside the index holds a foreign key
into it — other tables name a node by its id (M1P5.3) — so a rebuild can replace it wholesale.
Strings are TextField: the validator owns every length rule, and a second copy of a rule here
would turn a clean rebuild into a database error the day the two disagree.
"""

from django.db import models

from code_schema import Level
from code_schema.vocabulary import (
    ANSWER_KINDS,
    DISPLAYS,
    RESOURCE_KINDS,
    AnswerKind,
    Display,
    ResourceKind,
)


class Region(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField()
    # regions.yaml's order, which routes use to break ties (W3.3).
    position = models.PositiveIntegerField()


class Node(models.Model):
    id = models.TextField(primary_key=True)
    title = models.TextField()
    claim = models.TextField()
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="nodes")
    level = models.TextField(choices=[(level.value, level.value) for level in Level])
    minutes = models.PositiveIntegerField()
    # The body as blocks, in order (spec M4B.5), written by code_schema.block_json. The raw body
    # is not kept: nothing read it once the blocks were stored (spec M4R.4).
    blocks = models.JSONField(default=list)
    # The node's folder, relative to the content root: for "edit on GitHub" later.
    folder = models.TextField()
    provenance = models.JSONField(null=True, blank=True)


class Link(models.Model):
    class Kind(models.TextChoices):
        NEEDS = "needs"
        GOES_DEEPER = "goes-deeper"
        RELATED = "related"

    source = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="links_out")
    target = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="links_in")
    kind = models.TextField(choices=Kind.choices)
    reason = models.TextField()
    # The author's order within one kind of link.
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "kind", "target"], name="content_link_once")
        ]


class Provider(models.Model):
    """providers.yaml, as Region mirrors regions.yaml: whole since M4.4, licences, embedding and
    players too, so a draft's resources are checked against it as CI checks files (M4W.2)."""

    id = models.TextField(primary_key=True)
    name = models.TextField()
    position = models.PositiveIntegerField()
    # The whole registry entry, so a draft's resources are checked as CI checks files (M4W.2).
    licences = models.JSONField(default=list)
    embed = models.BooleanField(default=False)
    players = models.JSONField(default=list)


class Resource(models.Model):
    """One outside resource a node points at (M3P1.2). The Learn it section, in order."""

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="resources")
    position = models.PositiveIntegerField()
    kind: models.TextField[ResourceKind, ResourceKind] = models.TextField(
        choices=[(kind, kind) for kind in RESOURCE_KINDS]
    )
    provider = models.ForeignKey(Provider, on_delete=models.PROTECT, related_name="resources")
    url = models.TextField()
    video = models.TextField(blank=True)  # player:id, for an embedded video (M3P5.3)
    part = models.TextField(blank=True)
    covers = models.TextField()
    licence = models.TextField()
    display: models.TextField[Display, Display] = models.TextField(
        choices=[(display, display) for display in DISPLAYS]
    )
    level = models.TextField(choices=[(level.value, level.value) for level in Level])


class NodeImage(models.Model):
    """One image of a node: its record and its file, served to learners (M6.3 spec, M6IM.3)."""

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="images")
    position = models.PositiveIntegerField()
    file = models.TextField()
    alt = models.TextField()
    author = models.TextField()
    source = models.TextField(null=True)  # optional (#360)
    licence = models.TextField()
    media_type = models.TextField()
    sha256 = models.CharField(max_length=64, default="")  # as a draft names it (#354)
    data = models.BinaryField()


class NodeFigure(models.Model):
    """One figure of a node: its file's text as written, for drafts and review, and what the page
    draws, read from it: the component, alt text, data, derived values and source (M6FG.5)."""

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="figures")
    position = models.PositiveIntegerField()
    stem = models.TextField()
    text = models.TextField()
    component = models.TextField()
    alt = models.TextField()
    data = models.JSONField()
    derived = models.JSONField(default=dict)
    source = models.JSONField(null=True)  # {title, url}, when the data came from elsewhere
    interact = models.JSONField(null=True)  # its task, when it asks a question (M6FA.1)


class NodeProblem(models.Model):
    """A node's problem (M6.7 spec, M6PR.6): its file as written, the fields a listing needs, and
    the sample computed from its seed. No learner endpoint sends it until M6.8."""

    node = models.OneToOneField(Node, on_delete=models.CASCADE, related_name="problem")
    text = models.TextField()
    title = models.TextField()
    rung = models.PositiveSmallIntegerField()
    kit = models.TextField()
    sample_dataset = models.TextField()
    sample_output = models.TextField()


class Question(models.Model):
    """One try question (M3P1.3). Its options and hints are ordered lists inside the row."""

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="questions")
    position = models.PositiveIntegerField()
    # The author's id, unique within the node; `id` is the row's own key.
    question_id = models.TextField()
    kind: models.TextField[AnswerKind, AnswerKind] = models.TextField(
        choices=[(kind, kind) for kind in ANSWER_KINDS]
    )
    ask = models.TextField()
    options = models.JSONField(default=list)
    # The number as text (content.numbers): a float column wrote 1000000 back as 1000000.0, and
    # jsonb drops an exponent; text gives the node's files back byte for byte (M4W.2, #173).
    answer = models.TextField(null=True)
    unit = models.TextField(blank=True)
    tolerance = models.TextField(null=True)
    # A sequence's other right forms and whether it is matched exactly; an order's steps in the
    # right order (M4.8c spec, M4Q.5). A figure question's `answer` is its figure and `accept`
    # the selections that figure computes (M6.6b spec, M6FA.3).
    accept = models.JSONField(default=list)
    exact = models.BooleanField(default=False)
    steps = models.JSONField(default=list)
    hints = models.JSONField(default=list)
    rationale = models.TextField()
    figure = models.TextField(null=True)  # a figure's stem, drawn above the ask (M6FG.1)


class ExamQuestion(models.Model):
    """One exam question (spec M4E.5, M4.8c spec M4Q.5): a title, a claim and a stem of blocks,
    an answer of any kind, no hints, a level.

    Its own table, so a listing of a node's try questions never needs a filter to stay one.
    Options hold text, right, misconception and plain; `level` is null when it is the node's own;
    `stem` holds the stem's blocks as `Node.blocks` holds a body.
    """

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="exam")
    position = models.PositiveIntegerField()
    question_id = models.TextField()
    kind: models.TextField[AnswerKind, AnswerKind] = models.TextField(
        choices=[(kind, kind) for kind in ANSWER_KINDS]
    )
    title = models.TextField(default="")
    claim = models.TextField(blank=True, default="")
    stem = models.JSONField(default=list)
    options = models.JSONField(default=list)
    # The number as text (content.numbers): a float column wrote 1000000 back as 1000000.0, and
    # jsonb drops an exponent; text gives the node's files back byte for byte (M4W.2, #173).
    answer = models.TextField(null=True)
    unit = models.TextField(blank=True)
    tolerance = models.TextField(null=True)
    accept = models.JSONField(default=list)
    exact = models.BooleanField(default=False)
    steps = models.JSONField(default=list)
    level = models.TextField(choices=[(level.value, level.value) for level in Level], null=True)
    rationale = models.TextField()
    # A varied question's kit and params, in place of the answer (M8.6 spec, V1), as JSON text:
    # jsonb reorders keys, and a file is written back as its author ordered it.
    variants = models.TextField(null=True)


class IndexBuild(models.Model):
    """One rebuild attempt, kept. The live index is the latest applied build (M1P5.5)."""

    class Outcome(models.TextChoices):
        APPLIED = "applied"
        REFUSED = "refused"

    created_at = models.DateTimeField(auto_now_add=True)
    outcome = models.TextField(choices=Outcome.choices)
    # SHA-256 of the files the index is made of, in hex.
    digest = models.TextField()
    # The content commit, when the caller knows it; the rebuild never runs git.
    commit = models.TextField(blank=True)
    # The kind of source it came from: "github" (main) or "folder"; empty before M4.7 (M4F.2).
    source = models.TextField(blank=True)
    node_count = models.PositiveIntegerField()
    # The validator's messages, exactly as it words them; empty when applied.
    problems = models.JSONField(default=list)
