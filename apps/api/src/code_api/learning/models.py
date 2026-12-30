"""One row per evidence entry the browser wrote (M8.2 D1, D4; self-hosting part 2, A4)."""

from django.db import models

from code_api.accounts.services import User


class Evidence(models.Model):
    """An entry of one account's log, whole and unread: only the browser knows what one says. `seq`
    orders the whole table, so a browser asks for what is newer than the last it saw; `client_id`
    is the entry's own `id`, so a resend adds nothing."""

    seq = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="evidence")
    client_id = models.UUIDField()
    payload = models.TextField()  # the entry as JSON text; jsonb would refuse a NUL
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "client_id"], name="evidence_once_per_account")
        ]
        indexes = [models.Index(fields=["user", "seq"], name="evidence_by_account")]
