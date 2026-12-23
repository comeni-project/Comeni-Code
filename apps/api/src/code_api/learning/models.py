"""One row per evidence entry the browser wrote (M8.2 D1, D4)."""

from django.db import models

from code_api.accounts.services import User


class Evidence(models.Model):
    """An entry of one account's log. `seq` orders the whole table, so a browser asks for what is
    newer than the last it saw; `client_id` is the browser's id, so a resend adds nothing."""

    seq = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="evidence")
    client_id = models.UUIDField()
    at = models.DateTimeField()  # the browser's clock
    node = models.TextField()  # a node id; never a foreign key, as content changes
    kind = models.TextField()
    payload = models.JSONField()  # the entry as written, `v` included
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "client_id"], name="evidence_once_per_account")
        ]
        indexes = [models.Index(fields=["user", "seq"], name="evidence_by_account")]
