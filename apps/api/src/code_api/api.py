"""The JSON API: one NinjaAPI, mounted at /api/ (M0 part 3 spec, P3.2).

Each Django app adds its own Router here. The schema is at /api/openapi.json and the docs page at
/api/docs, in every environment.
"""

from ninja import NinjaAPI

from code_api.accounts.account_api import router as account_router
from code_api.accounts.api import router as accounts_router
from code_api.ai.settings_api import router as ai_router
from code_api.content.api import pools as pools_router
from code_api.content.api import router as content_router
from code_api.content.goals import router as goals_router
from code_api.content.routes import router as routes_router
from code_api.content.search import router as search_router
from code_api.content.search import topics_router
from code_api.drafts.api import router as drafts_router
from code_api.errors import install_refusals
from code_api.health.api import router as health_router
from code_api.learning.evidence_api import router as evidence_router
from code_api.studio.ai_api import router as drafting_router
from code_api.studio.api import router as studio_router
from code_api.studio.assistant_api import router as assistant_router
from code_api.studio.connecting_api import router as connecting_router
from code_api.studio.implementing_api import router as implementing_router
from code_api.studio.index_api import router as index_router
from code_api.studio.kits_api import figures as figure_kits_router
from code_api.studio.kits_api import questions as question_kits_router
from code_api.studio.kits_api import router as kits_router
from code_api.studio.landing_api import router as landing_router
from code_api.studio.request_api import public as request_public
from code_api.studio.request_api import staff as request_staff
from code_api.studio.review_api import router as review_router
from code_api.studio.skeleton_api import router as skeleton_router
from code_api.studio.tracks_api import public as explore
from code_api.studio.tracks_api import staff as tracks_staff
from code_api.vocabulary import OPENAPI

api = NinjaAPI(title="Comeni Code API", version="0.1.0", openapi_extra=OPENAPI)
install_refusals(api)
api.add_router("", accounts_router)
api.add_router("/account", account_router)
api.add_router("/account/evidence", evidence_router)
api.add_router("/health", health_router)
api.add_router("/nodes", content_router)
api.add_router("/exam", pools_router)
api.add_router("/routes", routes_router)
api.add_router("/search", search_router)
api.add_router("/topics", topics_router)
api.add_router("/goals", goals_router)
api.add_router("/studio/drafts", drafts_router)
api.add_router("/studio/drafts", studio_router)
api.add_router("/studio/drafts", drafting_router)
api.add_router("/studio/assistant", assistant_router)
api.add_router("/studio/landings", landing_router)
api.add_router("/studio/index", index_router)
api.add_router("/studio/problem-kits", kits_router)
api.add_router("/studio/question-kits", question_kits_router)
api.add_router("/studio/figure-kits", figure_kits_router)
api.add_router("/studio/ai", ai_router)
api.add_router("/studio/review", review_router)
api.add_router("/requests", request_public)
api.add_router("/studio/requests", request_staff)
api.add_router("/studio/implementing", implementing_router)
api.add_router("/routes/text", connecting_router)
api.add_router("/explore", explore)
api.add_router("/studio/tracks", tracks_staff)
api.add_router("/studio/skeletons", skeleton_router)
