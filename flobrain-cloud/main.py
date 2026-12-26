from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.api_v1.api import api_router
from app.core.config import settings
from app.core.limits import BodySizeLimitMiddleware
from app.core.security import rate_limit, require_api_key

docs = settings.ENABLE_DOCS
app = FastAPI(
    title=settings.PROJECT_NAME,
    docs_url="/docs" if docs else None,
    redoc_url="/redoc" if docs else None,
    openapi_url="/openapi.json" if docs else None,
)

# Only listed origins, and no cookies: callers authenticate with the API key header.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)

# Outermost: stop oversized bodies before anything parses them.
app.add_middleware(BodySizeLimitMiddleware)

# Rate limit first so unauthenticated floods are cut off cheaply too.
app.include_router(
    api_router,
    prefix=settings.API_V1_STR,
    dependencies=[Depends(rate_limit), Depends(require_api_key)],
)


@app.get("/")
def root():
    return {"message": "Welcome to Caipo Backend"}
