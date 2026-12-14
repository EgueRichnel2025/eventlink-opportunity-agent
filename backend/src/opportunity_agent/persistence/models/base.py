"""Declarative SQLAlchemy metadata shared by persistence mappings."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base metadata registry for PostgreSQL persistence mappings."""
