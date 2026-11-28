from fastapi import APIRouter, status

from app.api.deps import AuthDep, DbDep, MetaDep
from app.schemas.common import Message
from app.schemas.consent import ConsentSummaryOut, ConsentUpdateIn
from app.schemas.user import AgeAttestationIn, DeleteAccountIn, UserOut, UserPatch
from app.services.consent_service import ConsentService
from app.services.user_service import UserService

router = APIRouter(prefix="/users/me", tags=["users"])


@router.get("")
async def get_me(auth: AuthDep) -> UserOut:
    return UserOut.from_user(auth.user)


@router.patch("")
async def patch_me(body: UserPatch, auth: AuthDep, db: DbDep, meta: MetaDep) -> UserOut:
    return await UserService(db, meta).update_me(auth.user, body)


@router.delete("", status_code=status.HTTP_202_ACCEPTED)
async def delete_me(body: DeleteAccountIn, auth: AuthDep, db: DbDep, meta: MetaDep) -> Message:
    await UserService(db, meta).request_deletion(auth.user, body)
    return Message(message="Account deletion scheduled. You have been signed out.")


@router.post("/age-attestation")
async def attest_age(_body: AgeAttestationIn, auth: AuthDep, db: DbDep, meta: MetaDep) -> UserOut:
    return await UserService(db, meta).attest_age(auth.user)


@router.get("/consents")
async def get_consents(auth: AuthDep, db: DbDep) -> ConsentSummaryOut:
    return await ConsentService(db).summary(auth.user)


@router.post("/consents")
async def update_consents(
    body: ConsentUpdateIn, auth: AuthDep, db: DbDep, meta: MetaDep
) -> ConsentSummaryOut:
    return await ConsentService(db).apply(auth.user, body.changes, meta)
