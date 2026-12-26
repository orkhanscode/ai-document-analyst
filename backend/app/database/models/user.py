from uuid import UUID

from sqlalchemy import Column, ForeignKey, MetaData, String, Table, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base

# Reference Supabase-owned auth without making Alembic manage its table.
_auth_users = Table(
    "users",
    MetaData(),
    Column("id", Uuid, primary_key=True),
    schema="auth",
)


class User(Base):
    __tablename__ = "users"

    # Supplied by Supabase Auth, never generated independently.
    id: Mapped[UUID] = mapped_column(
        ForeignKey(_auth_users.c.id, ondelete="CASCADE"),
        primary_key=True,
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))
