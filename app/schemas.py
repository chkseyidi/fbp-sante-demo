"""Schémas Pydantic (validation des entrées/sorties de l'API REST)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class DeclarationIn(BaseModel):
    etablissement: str
    indicateur: str
    periode: str                       # 'AAAA-MM'
    quantite_declaree: float
    quantite_verifiee: Optional[float] = None


class DeclarationOut(DeclarationIn):
    id: int


class LigneDetailOut(BaseModel):
    indicateur: str
    libelle: str
    quantite_retenue: float
    tarif_unitaire: float
    montant: float
    taux_realisation: Optional[float]


class ScoreOut(BaseModel):
    etablissement: str
    nom: str
    periode: str
    paiement_quantite: float
    score_qualite: float
    coefficient_equite: float
    bonus_qualite: float
    paiement_total: float
    monnaie: str
    details: list[LigneDetailOut]


class AnomalieOut(BaseModel):
    etablissement: str
    indicateur: str
    periode: str
    quantite_declaree: Optional[float] = None
    quantite_verifiee: Optional[float] = None
    score_risque: float
    raisons: list[str]
