"""Accounts (M4.3 spec, M4A.1): a user keyed by email and a public id, with one ranked role."""

import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.crypto import salted_hmac

from code_api.accounts.roles import Role, can_act_as


class UserManager(BaseUserManager["User"]):
    def create_user(self, email: str, password: str | None = None, **fields: Any) -> User:
        # In lower case, as allauth looks one up: any other could never sign in.
        user = self.model(email=email.strip().lower(), **fields)
        user.set_password(password)  # None stores an unusable password: GitHub-only accounts
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **fields: Any) -> User:
        from allauth.account.models import EmailAddress

        fields |= {"is_staff": True, "is_superuser": True, "role": Role.OPERATOR}
        user = self.create_user(email, password, **fields)
        # One verified address, as everyone else has, so the one-address rule holds for an
        # operator made from the command line too (#163).
        EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
        AccessEvent.objects.create(account=user, kind=AccessKind.ADDED, role_to=Role.OPERATOR)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    """A member of the team; from M8, a learner too (a blank role).

    `public_id` is the key for #101: what an OIDC provider would issue as `sub`, and what the API
    and anything outside the database name a user by. The integer key stays internal.
    """

    # Unique as written, for Django's sign-in check, and case-insensitively, by the constraint.
    email = models.EmailField(unique=True)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=16, choices=Role.choices, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    # When sign-up confirmed 13 or older (M8.1 D2); null for whoever an operator added.
    age_confirmed_at = models.DateTimeField(null=True, blank=True)
    # When the account was anonymised (M8.1 D4); the row stays for Studio's history.
    deleted_at = models.DateTimeField(null=True, blank=True)
    # Raised to end every session for good: Django alone only hides them while the account is
    # inactive, so reactivating it would sign its old browsers in again (#651).
    sessions_ended = models.PositiveIntegerField(default=0)
    # Signed into every password link (`links.LinkTokens`) and raised to end those made before.
    link_count = models.PositiveIntegerField(default=0)

    objects: ClassVar[UserManager] = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique")
        ]

    def _get_session_auth_hash(self, secret: str | None = None) -> str:
        held: str = super()._get_session_auth_hash(secret)  # type: ignore[misc]
        if not self.sessions_ended:
            return held
        value = f"{held}:{self.sessions_ended}"
        signed = salted_hmac("code_api.sessions", value, secret=secret, algorithm="sha256")
        return signed.hexdigest()

    def can_act_as(self, wanted: Role) -> bool:
        return can_act_as(self.role, wanted)

    @property
    def called(self) -> str:
        """The name a list of changes uses; a removed account has none."""
        return "Former member" if self.deleted_at else self.name or self.email

    def __str__(self) -> str:
        return self.email


class AccessKind(models.TextChoices):
    ADDED = "added"  # with a password link
    LINK = "link"
    ROLE = "role"
    DEACTIVATED = "deactivated"
    REACTIVATED = "reactivated"
    REMOVED = "removed"

    @classmethod
    def links(cls) -> tuple[str, ...]:
        """The changes that made a password link."""
        return (cls.ADDED, cls.LINK)


class AccessEvent(models.Model):
    """One change to who may do what, and who made it (self-hosting part 5, A9). Append-only; no
    `by` is the command line."""

    account = models.ForeignKey(User, on_delete=models.CASCADE, related_name="access_events")
    by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="access_changes"
    )
    kind = models.CharField(max_length=16, choices=AccessKind.choices)
    role_from = models.CharField(max_length=16, blank=True)
    role_to = models.CharField(max_length=16, blank=True)
    at = models.DateTimeField(default=timezone.now)

    def __str__(self) -> str:
        return f"{self.account_id} {self.kind}"
