"""Django settings. Values that differ between environments come from `Env`; nothing else does.

M0 part 2 spec, P2.3.
"""

from code_api.config.auth import caches, mailers, social_providers
from code_api.config.env import Env, database_from_url, export_for_libraries
from code_api.config.landing import github_app
from code_api.config.limits import MIN_PASSWORD
from code_api.health.heartbeat import HEARTBEAT_INTERVAL_SECONDS

ENV = Env()
export_for_libraries(ENV)

# AI (M5.1 spec, M5G.3): `.env`'s locked connection, and the key that seals the page's keys.
CODE_AI_MODEL = ENV.ai_model
CODE_AI_API_KEY = None if ENV.ai_api_key is None else ENV.ai_api_key.get_secret_value()
CODE_AI_BASE_URL = ENV.ai_base_url
CODE_SETTINGS_KEY = None if ENV.settings_key is None else ENV.settings_key.get_secret_value()
CODE_AI_CHATGPT_DIR = ENV.ai_chatgpt_dir

SECRET_KEY = ENV.secret_key.get_secret_value()
DEBUG = ENV.debug
ALLOWED_HOSTS = ENV.allowed_hosts

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    # Part 3 serves the API docs page from Ninja's bundled files, which needs staticfiles.
    "django.contrib.staticfiles",
    # Ninja in INSTALLED_APPS serves the docs page from its bundled files, not a CDN (part 2, P2.5).
    "ninja",
    # Accounts (M4.3 spec, M4A.3): allauth, headless, with GitHub as its one provider.
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.github",
    "allauth.headless",
    "code_api.accounts",
    "code_api.content",
    "code_api.drafts",
    "code_api.landing",
    "code_api.assist",
    "code_api.review",
    "code_api.requests",
    "code_api.tracks",
    "code_api.ai",
    "code_api.learning",
    "code_api.jobs",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves /static/ with DEBUG off, so the API docs page loads in every environment.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "code_api.config.urls"
WSGI_APPLICATION = "code_api.config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ],
        },
    },
]

DATABASES = {"default": database_from_url(ENV.database_url.get_secret_value())}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# allauth, headless and browser-only (M4A.3): its JSON API at /_allauth/browser/v1/, none of its
# HTML pages, and redirects back to the web app, whose screens arrive in M4.8.
HEADLESS_ONLY = True
HEADLESS_ADAPTER = "code_api.accounts.adapter.HeadlessAdapter"
HEADLESS_CLIENTS = ("browser",)
HEADLESS_FRONTEND_URLS = {
    "account_signup": f"{ENV.web_origin}/sign-up",
    "account_reset_password": f"{ENV.web_origin}/reset-password",
    "account_reset_password_from_key": f"{ENV.web_origin}/reset-password/{{key}}",
    "account_confirm_email": f"{ENV.web_origin}/verify-email/{{key}}",
    "socialaccount_login_error": f"{ENV.web_origin}/sign-in/error",
}
# One address per account, the invite's, verified at sign-up: changing one's email is out of
# M4.3 (#161). A reset for an unknown address mails nobody, since sign-up is invite-only.
ACCOUNT_MAX_EMAIL_ADDRESSES = 1
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
# Where invite links point (M4A.2).
CODE_WEB_ORIGIN = ENV.web_origin
# Sign-up only through an invite (M4A.2); the invite's link proved the address, so no second
# verification mail is sent.
ACCOUNT_ADAPTER = "code_api.accounts.adapter.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "code_api.accounts.adapter.SocialAccountAdapter"
# GitHub never signs a person into an existing account by matching its email: only a linked
# GitHub account signs in (M4A.2).
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
# Every account verifies its address (M8.1 D1): a mailed 6-digit code, or GitHub's verified one.
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_SIGNUP_FORM_CLASS = "code_api.accounts.forms.SignupForm"
# nginx appends the address it saw; allauth's rate limits key on it (as #501 did for requests).
ALLAUTH_TRUSTED_PROXY_COUNT = ENV.trusted_proxy_count
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
SOCIALACCOUNT_PROVIDERS = social_providers(ENV)

# The session and CSRF cookies (M4A.3): HttpOnly, Lax, two weeks; Secure on a hosted stack.
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 14 * 24 * 60 * 60
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = ENV.secure_cookies
CSRF_COOKIE_SECURE = ENV.secure_cookies
CSRF_TRUSTED_ORIGINS = [ENV.web_origin]
# Behind nginx (and a hosted stack's TLS), the scheme comes from the proxy, so allauth builds
# GitHub's redirect URI with https; nginx sets the header itself, so a client cannot forge it.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# The cache is Redis, so allauth's rate limits are shared by every worker (#161).
CACHES = caches(ENV)

# Mail: the console unless an SMTP host is set.
MAILERS = mailers(ENV)
DEFAULT_FROM_EMAIL = ENV.email_from
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": MIN_PASSWORD},  # as Sign up says (#559)
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = ENV.static_root

# The content folder `manage.py rebuild_index` reads; `--root` overrides it (M1P6.2).
CODE_CONTENT_ROOT = ENV.content_root

# The GitHub App Studio lands as (M4L.4); None while landing is off.
CODE_GITHUB_APP = github_app(ENV)

# Celery (M0 part 4 spec, P4.2). No result backend: nothing reads task results yet.
CELERY_BROKER_URL = ENV.redis_url.get_secret_value()
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
# Autodiscovery searches INSTALLED_APPS only; task modules outside a Django app are named here, or a
# worker rejects their tasks as unregistered (found by hand in the part 4 scratch build).
CELERY_IMPORTS = (
    "code_api.health.tasks",
    "code_api.jobs.tasks",
    "code_api.landing.services",
    "code_api.assist.services",
)
# Seconds between looks at open and failed landings' pull requests (M4L.4).
WATCH_LANDINGS_SECONDS = 120
# Seconds between looks at the content repository's main (M4F.4).
FOLLOW_SECONDS = 300
CELERY_BEAT_SCHEDULE = {
    # Part 9 (J4): an unfinished model run past its deadline is written stuck; superseded runs go.
    "jobs-mark-stuck": {"task": "code_api.jobs.tasks.mark_stuck", "schedule": 60},
    "jobs-prune": {"task": "code_api.jobs.tasks.prune", "schedule": 24 * 60 * 60},
    "health-heartbeat": {
        "task": "code_api.health.tasks.heartbeat",
        "schedule": HEARTBEAT_INTERVAL_SECONDS,
    },
    "studio-watch-landings": {
        "task": "code_api.landing._batch.watch_landings",
        "schedule": WATCH_LANDINGS_SECONDS,
    },
    "studio-follow-main": {
        "task": "code_api.landing._follow.follow_main",
        "schedule": FOLLOW_SECONDS,
    },
    # Accounts unverified for seven days are deleted, once a day (M8.1 D1).
    "accounts-prune-unverified": {
        "task": "code_api.accounts.tasks.prune_unverified",
        "schedule": 24 * 60 * 60,
    },
}
