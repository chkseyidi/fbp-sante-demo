"""Connexion base de données (SQLAlchemy 2.0).

SQLite par défaut (zéro configuration, idéal mini-serveur rural). Bascule vers
PostgreSQL via la variable d'environnement DATABASE_URL pour la production.
"""
from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./fbp.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    """Dépendance FastAPI : fournit une session et la referme proprement."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
