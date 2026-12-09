"""Kullanıcı (users) tablosu veritabanı erişim katmanı."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


class UserRepository:
    """User ORM modeli üzerinde salt veri erişimi işlemlerini yürütür."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self._db.get(User, user_id)

    def get_by_email(self, normalized_email: str) -> User | None:
        stmt = select(User).where(User.email == normalized_email)
        return self._db.scalars(stmt).first()

    def add(self, user: User) -> User:
        self._db.add(user)
        return user
