"""Django settings. Values that differ between environments come from `Env`; nothing else does.

M0 part 2 spec, P2.3.
"""

from code_api.config.auth import caches, social_providers
from code_api.config.env import database_from_url, export_for_libraries, load, secrets_dir
from code_api.config.landing import github_app
from code_api.config.limits import LINK_DAYS, MIN_PASSWORD

ENV = load()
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
    "code_api.installation",
    "code_api.accounts",
    "code_api.learning",
    "code_api.health",
    "code_api.content",
    "code_api.drafts",
    "code_api.review",
    "code_api.assist",
    "code_api.landing",
    "code_api.ai",
    "code_api.requests",
    "code_api.tracks",
    "code_api.jobs",
    "code_api.backups",
]

CODE_RELEASE = ENV.release

MIDDLEWARE = [
    "code_api.site.ReleaseHeader",
    "code_api.site.ClosedGate",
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
    "account_reset_password_from_key": f"{ENV.web_origin}/set-password#{{key}}",
    "account_confirm_email": f"{ENV.web_origin}/verify-email/{{key}}",
    "socialaccount_login_error": f"{ENV.web_origin}/sign-in/error",
}
# One address per account, verified at sign-up: changing one's email is out of
# M4.3 (#161). A reset for an unknown address mails nobody.
ACCOUNT_MAX_EMAIL_ADDRESSES = 1
ACCOUNT_EMAIL_UNKNOWN_ACCOUNTS = False
# A password link, mailed or an operator's (self-hosting part 5, A2): once, for three days, its
# secret after the `#`, which no browser sends and no log holds.
ACCOUNT_PASSWORD_RESET_TOKEN_GENERATOR = "code_api.accounts.links.LinkTokens"
PASSWORD_RESET_TIMEOUT = LINK_DAYS * 24 * 60 * 60
# The site's address, and what the Settings page sets where these are None (`code_api/site.py`).
CODE_WEB_ORIGIN = ENV.web_origin
CODE_SIGN_UP = ENV.sign_up
CODE_RUN_BY = ENV.run_by
CODE_SMTP_HOST = ENV.smtp_host
CODE_SMTP_PORT = ENV.smtp_port
CODE_SMTP_USER = ENV.smtp_user
CODE_SMTP_PASSWORD = None if ENV.smtp_password is None else ENV.smtp_password.get_secret_value()
CODE_SMTP_SECURITY = ENV.smtp_security
CODE_EMAIL_FROM = ENV.email_from
CODE_GITHUB_CLIENT_ID = ENV.github_client_id
CODE_GITHUB_CLIENT_SECRET = (
    None if ENV.github_client_secret is None else ENV.github_client_secret.get_secret_value()
)
CODE_CLOSED = ENV.closed
CODE_BACKUPS = ENV.backups
CODE_RECOVERY_KEY = None if ENV.recovery_key is None else ENV.recovery_key.get_secret_value()
CODE_SECRETS_DIR = secrets_dir()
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
SESSION_COOKIE_SECURE = ENV.https
CSRF_COOKIE_SECURE = ENV.https
CSRF_TRUSTED_ORIGINS = [ENV.web_origin]
# The scheme is the origin's, never a proxy's header, which a wrong proxy sends wrongly in silence:
# allauth builds GitHub's redirect address with it (self-hosting part 1, H1).
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https" if ENV.https else "http"

# The cache is Redis, so allauth's rate limits are shared by every worker (#161).
CACHES = caches(ENV)

# Mail, by the settings as they are at each send (`installation/mail.py`).
MAILERS = {"default": {"BACKEND": "code_api.installation.mail.Backend"}}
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
# Where published packages come from: an address, or `files` for by hand (self-hosting part 4, P5).
CODE_CONTENT_PACKAGES = ENV.content_packages
CODE_CONTENT_DEFAULT = ENV.content_default

# The GitHub App Studio lands as, where `.env` gives it (M4L.4); else the Settings page may.
CODE_GITHUB_APP = github_app(ENV)
CODE_CONTENT_REPOSITORY = ENV.content_repository
CODE_GITHUB_API_URL = ENV.github_api_url

# Celery (M0 part 4 spec, P4.2). No result backend: nothing reads task results yet.
CELERY_BROKER_URL = ENV.redis_url.get_secret_value()
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
