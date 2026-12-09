from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session


def get_session(request: Request):
    with request.app.state.sessions() as session:
        yield session


def session_id(request: Request) -> str:
    return request.state.session_id


DB = Annotated[Session, Depends(get_session)]
Visitor = Annotated[str, Depends(session_id)]
