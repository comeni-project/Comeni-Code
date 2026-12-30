"""The JSON API: one NinjaAPI, mounted at /api/ (M0 part 3 spec, P3.2).

Each app names its routers and their prefixes in its `AppConfig` (`routes`); they are mounted here
in the order the apps are installed, so this module names no app (part 10 spec, A3.5). The schema is
at /api/openapi.json and the docs page at /api/docs, in every environment.
"""

from django.apps import apps
from django.utils.module_loading import import_string
from ninja import NinjaAPI, Router

from code_api.authoring import only_where_written
from code_api.errors import install_refusals
from code_api.mounts import Mount
from code_api.vocabulary import OPENAPI

api = NinjaAPI(title="Comeni Code API", version="0.1.0", openapi_extra=OPENAPI)
install_refusals(api)


def mount(api: NinjaAPI, named: Mount) -> None:
    router: Router = import_string(named.router)
    if named.writing:
        # Refused per request, never left out, so the schema is the same on every site.
        router.add_decorator(only_where_written(api), mode="view")
    api.add_router(named.prefix, router)


for config in apps.get_app_configs():
    for named in getattr(config, "routes", ()):
        mount(api, named)
