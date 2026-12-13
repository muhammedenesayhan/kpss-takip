"""Kullanıcı (users) tablosu veritabanı erişim katmanı."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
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

    def delete(self, user: User) -> None:
        self._db.delete(user)

    def list_paginated(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        role: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        filters = []
        if role is not None:
            filters.append(User.role == role)
        if is_active is not None:
            filters.append(User.is_active.is_(is_active))

        count_stmt = select(func.count(User.id))
        items_stmt = select(User).order_by(User.created_at.desc(), User.id.asc())
        for cond in filters:
            count_stmt = count_stmt.where(cond)
            items_stmt = items_stmt.where(cond)

        total = int(self._db.execute(count_stmt).scalar_one())
        offset = (page - 1) * page_size
        items = list(self._db.scalars(items_stmt.offset(offset).limit(page_size)).all())
        return items, total
