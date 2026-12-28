"""What the call sites used, from the record of every call (M5.1 spec, M5G.6)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum

from code_api.ai.models import AICall
from code_api.ai.schemas import CallOut, PersonUsageOut, SiteUsageOut, UsageOut
from code_api.ai.sites import SITES, site

RANGES = {"today": 1, "week": 7, "month": 30}


def usage(asked: str) -> UsageOut:
    """What the call sites used over `asked` (today, week or month; else month)."""
    days = RANGES.get(asked, 30)
    since = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=days - 1
    )
    calls = AICall.objects.filter(at__gte=since)
    totals = calls.aggregate(
        tokens_in=Sum("tokens_in"), tokens_out=Sum("tokens_out"), cost=Sum("cost")
    )
    cost: Decimal | None = totals["cost"]
    by_site = [
        SiteUsageOut(
            site=row["site"],
            label=site(row["site"]).label if row["site"] in {s.key for s in SITES} else row["site"],
            calls=row["n"],
            cost=None if row["cost"] is None else f"{row['cost']:.2f}",
            priced="billed" if row["cost"] is not None else "plan" if row["plan"] else "local",
        )
        for row in calls.values("site")
        .annotate(
            n=Count("id"),
            cost=Sum("cost"),
            plan=Count("id", filter=Q(model__startswith="chatgpt/")),
        )
        .order_by("-n")
    ]
    by_person = [
        PersonUsageOut(
            name="learners, together" if row["user__email"] is None else row["user__email"],
            calls=row["n"],
        )
        for row in calls.values("user__email").annotate(n=Count("id")).order_by("-n")
    ]
    recent = [
        CallOut(
            at=call.at,
            site=call.site,
            who="a learner" if call.user is None else call.user.email,
            model=call.model,
            tokens=call.tokens_in + call.tokens_out,
            duration_ms=call.duration_ms,
            outcome=call.outcome,
            code=call.code,
        )
        for call in calls.select_related("user").order_by("-at", "-id")[:20]
    ]
    return UsageOut(
        range=asked if asked in RANGES else "month",  # type: ignore[arg-type]
        calls=calls.count(),
        tokens=(totals["tokens_in"] or 0) + (totals["tokens_out"] or 0),
        cost=None if cost is None else f"{cost:.2f}",
        plan_calls=calls.filter(model__startswith="chatgpt/").count(),
        refused=calls.exclude(outcome="answered").count(),
        by_site=by_site,
        by_person=by_person,
        recent=recent,
    )
