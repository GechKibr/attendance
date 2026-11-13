from app.schemas.auth import SessionOut
from app.schemas.common import Id, InputModel

__all__ = ["SessionOut", "SessionRevokeRequest"]


class SessionRevokeRequest(InputModel):
    id: Id
