"""allauth's sign-up form gains the 13-or-older confirmation (M8.1 D2)."""

from typing import Any

from django import forms
from django.http import HttpRequest
from django.utils import timezone


class SignupForm(forms.Form):
    """Required ticked; allauth refuses the sign-up (400) when it is missing or false."""

    thirteen_or_older = forms.BooleanField(required=True)

    def signup(self, request: HttpRequest, user: Any) -> None:
        user.age_confirmed_at = timezone.now()
        user.save(update_fields=["age_confirmed_at"])
