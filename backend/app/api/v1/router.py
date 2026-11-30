from fastapi import APIRouter

from app.api.v1 import auth, media, public, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(media.router)
api_router.include_router(public.router)
