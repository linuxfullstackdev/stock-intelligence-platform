"""FastAPI dependencies shared by every domain router."""

from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, sessionmaker

from sip_platform.core.exceptions import AuthenticationError


def get_db_session(request: Request) -> Iterator[Session]:
    """Yield a scoped SQLAlchemy Session or fail closed (503) if database is unconfigured."""
    factory: sessionmaker[Session] | None = getattr(request.app.state, "session_factory", None)
    if factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database session factory is not configured.",
        )
    session = factory()
    try:
        yield session
    finally:
        session.close()


DbSessionDep = Annotated[Session, Depends(get_db_session)]


def get_actor_user_id(request: Request) -> UUID:
    """Return the signed-in user's ID, set by the app's role check. Fail closed if it is absent."""
    actor: UUID | None = getattr(request.state, "actor_user_id", None)
    if actor is None:
        raise AuthenticationError("Authentication is required.")
    return actor


ActorUserIdDep = Annotated[UUID, Depends(get_actor_user_id)]
