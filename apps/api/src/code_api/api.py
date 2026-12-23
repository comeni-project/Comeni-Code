"""The JSON API: one NinjaAPI, mounted at /api/ (M0 part 3 spec, P3.2).

Each app names its routers and their prefixes in its `AppConfig` (`routes`); they are mounted here
in the order the apps are installed, so this module names no app (part 10 spec, A3.5). The schema is
at /api/openapi.json and the docs page at /api/docs, in every environment.
"""

from django.apps import apps
from django.utils.module_loading import import_string
from ninja import NinjaAPI

from code_api.errors import install_refusals
from code_api.vocabulary import OPENAPI

api = NinjaAPI(title="Comeni Code API", version="0.1.0", openapi_extra=OPENAPI)
install_refusals(api)
for config in apps.get_app_configs():
    for prefix, router in getattr(config, "routes", ()):
        api.add_router(prefix, import_string(router))
