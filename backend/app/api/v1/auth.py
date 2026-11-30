import uuid

from fastapi import APIRouter, status

from app.api.deps import AuthDep, ContainerDep, DbDep, MetaDep
from app.schemas.auth import (
    EmailIn,
    GuestIn,
    GuestUpgradeIn,
    LoginIn,
    LogoutIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    SessionOut,
    SocialIn,
    TokenIn,
    TokenPair,
)
from app.schemas.common import Message
from app.schemas.user import UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> TokenPair:
    return await AuthService(db, c, meta).register(body)


@router.post("/login")
async def login(body: LoginIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> TokenPair:
    return await AuthService(db, c, meta).login(body)


@router.post("/refresh")
async def refresh(body: RefreshIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> TokenPair:
    return await AuthService(db, c, meta).refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(_body: LogoutIn, auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep) -> None:
    await AuthService(db, c, meta).logout(auth.user, auth.session_id)


@router.post("/logout-all")
async def logout_all(auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep) -> Message:
    count = await AuthService(db, c, meta).logout_all(auth.user)
    return Message(message=f"Signed out of {count} session(s)")


@router.post("/guest", status_code=status.HTTP_201_CREATED)
async def guest(body: GuestIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> TokenPair:
    return await AuthService(db, c, meta).create_guest(body)


@router.post("/guest/upgrade")
async def guest_upgrade(
    body: GuestUpgradeIn, auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep
) -> UserOut:
    return await AuthService(db, c, meta).upgrade_guest(auth.user, body)


@router.post("/social")
async def social(body: SocialIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> TokenPair:
    return await AuthService(db, c, meta).social_sign_in(body)


@router.post("/verify-email")
async def verify_email(body: TokenIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> Message:
    await AuthService(db, c, meta).verify_email(body.token)
    return Message(message="Email verified")


@router.post("/resend-verification", status_code=status.HTTP_202_ACCEPTED)
async def resend_verification(auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep) -> Message:
    await AuthService(db, c, meta).resend_verification(auth.user)
    return Message(message="If your email is unverified, a new link has been sent")


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(body: EmailIn, db: DbDep, c: ContainerDep, meta: MetaDep) -> Message:
    await AuthService(db, c, meta).forgot_password(str(body.email))
    return Message(message="If an account exists for this email, a reset link has been sent")


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordIn, db: DbDep, c: ContainerDep, meta: MetaDep
) -> Message:
    await AuthService(db, c, meta).reset_password(body)
    return Message(message="Password updated. Please sign in again.")


@router.get("/sessions")
async def list_sessions(
    auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep
) -> list[SessionOut]:
    return await AuthService(db, c, meta).list_sessions(auth.user, auth.session_id)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: uuid.UUID, auth: AuthDep, db: DbDep, c: ContainerDep, meta: MetaDep
) -> None:
    await AuthService(db, c, meta).revoke_session(auth.user, session_id)
