from fastapi import APIRouter

from app.api.v1 import (
    auth,
    billing,
    captures,
    destinations,
    library,
    media,
    photoshoots,
    public,
    references,
    users,
)

api_router = APIRouter()
for module in (
    auth,
    users,
    media,
    references,
    destinations,
    library,
    photoshoots,
    captures,
    billing,
    public,
):
    api_router.include_router(module.router)
