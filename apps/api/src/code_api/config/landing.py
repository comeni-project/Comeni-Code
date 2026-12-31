"""The GitHub App Studio lands as (M4.6 spec, M4L.4), as `.env` gives it; an operator may link one
on the Settings page instead (settings 1, S5)."""

from dataclasses import dataclass, field

from code_api.config.env import Env


@dataclass(frozen=True)
class GitHubApp:
    app_id: str
    installation_id: str
    private_key: str = field(repr=False)  # a traceback never prints it
    repository: str
    api_url: str
    # When a linked App was last checked. A token carries the permissions of when it was traded, so
    # a check that finds new ones makes every process trade again.
    checked: str = ""


def github_app(env: Env) -> GitHubApp | None:
    """None while landing is off. A key pasted on one line keeps `\\n` for its line breaks."""
    if env.github_app_id is None or env.github_app_installation_id is None:
        return None
    assert env.github_app_private_key is not None  # `_app_whole` holds all three together
    return GitHubApp(
        app_id=env.github_app_id,
        installation_id=env.github_app_installation_id,
        private_key=env.github_app_private_key.get_secret_value().replace("\\n", "\n"),
        repository=env.content_repository,
        api_url=env.github_api_url,
    )
