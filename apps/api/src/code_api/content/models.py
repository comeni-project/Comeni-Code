"""The index: approved content, derived from the files and never edited (spec M1P5.4).

A node is one document, its `Node` as JSON (one-representation spec, N3); nothing queries it by a
field, so it has no columns but its id, folder and digest. Its images' bytes are kept beside it.
Only `code_api.content.index` writes these models, and nothing outside the index holds a foreign
key into it, so a rebuild replaces it wholesale.
"""

from django.db import models
from django.utils import timezone


class Region(models.Model):
    id = models.TextField(primary_key=True)
    name = models.TextField()
    # regions.yaml's order, which routes use to break ties (W3.3).
    position = models.PositiveIntegerField()


class Provider(models.Model):
    """providers.yaml, as Region mirrors regions.yaml, so a draft's resources are checked against
    it as CI checks files (M4W.2)."""

    id = models.TextField(primary_key=True)
    name = models.TextField()
    position = models.PositiveIntegerField()
    licences = models.JSONField(default=list)
    embed = models.BooleanField(default=False)
    players = models.JSONField(default=list)


class Node(models.Model):
    id = models.TextField(primary_key=True)
    # The node's folder, relative to the content root.
    folder = models.TextField()
    # Its files' SHA-256 (`NodeFiles.digest`): the node's version, wherever its folder is.
    digest = models.TextField(default="")
    # The `Node` as JSON text: jsonb would reorder a figure's keys and drop a number's exponent.
    document = models.TextField()


class NodeName(models.Model):
    """names.yaml: every name of a node that was renamed or removed, its first included, and its
    id. A node never renamed has none; an id with names and no node was removed."""

    name = models.TextField(primary_key=True)
    node_id = models.TextField()


class NodeImage(models.Model):
    """One image file of a node, served to learners (M6.3 spec, M6IM.3); its credit is in the
    node's document."""

    node = models.ForeignKey(Node, on_delete=models.CASCADE, related_name="images")
    file = models.TextField()
    media_type = models.TextField()
    sha256 = models.CharField(max_length=64)  # as a draft names it (#354)
    data = models.BinaryField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["node", "file"], name="content_image_once")]


class ContentPackage(models.Model):
    """A published package this site keeps (self-hosting part 4, P6): the one in use, and a newer
    one it could not read. Only `code_api.content._packages` writes them."""

    version = models.PositiveIntegerField(unique=True)
    commit = models.TextField()
    data = models.BinaryField()
    # Where it came from and what that address called it, so asking again costs no download. Empty
    # when it was given by hand.
    address = models.TextField(blank=True)
    etag = models.TextField(blank=True)
    kept_at = models.DateTimeField(auto_now_add=True)
    # When its site last heard that nothing newer is out, or was given it (self-hosting part 7, I8).
    asked_at = models.DateTimeField(default=timezone.now)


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
    # The kind of source it came from: "github" (main), "package" or "folder"; empty before M4.7
    # (M4F.2).
    source = models.TextField(blank=True)
    version = models.PositiveIntegerField(null=True)  # a package's
    # The shape of the documents it wrote (`_builds.FORMAT`): a build of another shape, left by an
    # older deploy, is read as none and built again (#597).
    format = models.TextField(blank=True)
    # The code that read the content (`_builds.reader`): its refusal binds no newer code (#613).
    reader = models.TextField(blank=True)
    node_count = models.PositiveIntegerField()
    # The validator's messages, exactly as it words them; empty when applied.
    problems = models.JSONField(default=list)
