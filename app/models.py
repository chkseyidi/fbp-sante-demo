"""Modèle relationnel (SQLAlchemy ORM).

Établissements, indicateurs FBP, déclarations mensuelles d'activité et scores
qualité. Volontairement compact mais représentatif d'un socle FBP réel.
"""
from __future__ import annotations

from sqlalchemy import Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Etablissement(Base):
    __tablename__ = "etablissements"

    code: Mapped[str] = mapped_column(String, primary_key=True)
    nom: Mapped[str] = mapped_column(String, nullable=False)
    zone: Mapped[str] = mapped_column(String, default="urbain")   # urbain|rural|enclave
    region: Mapped[str] = mapped_column(String, default="")

    declarations: Mapped[list["Declaration"]] = relationship(back_populates="etab")
    qualites: Mapped[list["ScoreQualite"]] = relationship(back_populates="etab")


class Indicateur(Base):
    __tablename__ = "indicateurs"

    code: Mapped[str] = mapped_column(String, primary_key=True)
    libelle: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, default="quantite")  # quantite|qualite
    tarif_unitaire: Mapped[float] = mapped_column(Float, default=0.0)
    cible_mensuelle: Mapped[float] = mapped_column(Float, default=0.0)
    domaine: Mapped[str] = mapped_column(String, default="")


class Declaration(Base):
    __tablename__ = "declarations"
    __table_args__ = (
        UniqueConstraint("etablissement_code", "indicateur_code", "periode",
                         name="uq_decl"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    etablissement_code: Mapped[str] = mapped_column(ForeignKey("etablissements.code"))
    indicateur_code: Mapped[str] = mapped_column(ForeignKey("indicateurs.code"))
    periode: Mapped[str] = mapped_column(String, index=True)        # 'AAAA-MM'
    quantite_declaree: Mapped[float] = mapped_column(Float, default=0.0)
    quantite_verifiee: Mapped[float | None] = mapped_column(Float, nullable=True)

    etab: Mapped["Etablissement"] = relationship(back_populates="declarations")
    indicateur: Mapped["Indicateur"] = relationship()


class ScoreQualite(Base):
    __tablename__ = "scores_qualite"
    __table_args__ = (
        UniqueConstraint("etablissement_code", "periode", name="uq_qualite"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    etablissement_code: Mapped[str] = mapped_column(ForeignKey("etablissements.code"))
    periode: Mapped[str] = mapped_column(String, index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)        # 0..100

    etab: Mapped["Etablissement"] = relationship(back_populates="qualites")
