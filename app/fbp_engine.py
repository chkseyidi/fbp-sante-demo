"""Moteur de calcul des indicateurs FBP (Financement Basé sur la Performance).

Calcule, pour un établissement et une période donnés :
  - le paiement quantité   = Σ (quantité vérifiée × tarif unitaire)
  - le bonus qualité       = paiement quantité × pondération_qualité × score_qualité
  - l'ajustement équité    = × coefficient d'équité de la zone (rural/enclavé majorés)
  - le paiement total      = (quantité + bonus qualité) × coefficient d'équité

Les pondérations, coefficients et seuils sont entièrement paramétrables
(cf. config/fbp_rules.yaml). Code volontairement sans dépendance externe :
il s'exécute avec la bibliothèque standard Python.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# --------------------------------------------------------------------------- #
# Modèle de données (objets simples, indépendants de la base de données)
# --------------------------------------------------------------------------- #
@dataclass
class Indicateur:
    code: str
    libelle: str
    type: str                       # 'quantite' | 'qualite'
    tarif_unitaire: float = 0.0     # subvention unitaire (MRU) pour la quantité
    cible_mensuelle: float = 0.0    # cible attendue sur la période
    domaine: str = ""               # ex: maternité, vaccination, consultations


@dataclass
class Etablissement:
    code: str
    nom: str
    zone: str = "urbain"            # urbain | rural | enclave
    region: str = ""


@dataclass
class Declaration:
    etablissement: str              # code établissement
    indicateur: str                 # code indicateur
    periode: str                    # 'AAAA-MM'
    quantite_declaree: float = 0.0
    quantite_verifiee: Optional[float] = None   # None = pas encore contre-visité


@dataclass
class LigneDetail:
    indicateur: str
    libelle: str
    quantite_retenue: float
    tarif_unitaire: float
    montant: float
    taux_realisation: Optional[float]   # quantité / cible (None si pas de cible)


@dataclass
class ScoreFBP:
    etablissement: str
    nom: str
    periode: str
    paiement_quantite: float
    score_qualite: float            # 0..1
    coefficient_equite: float
    bonus_qualite: float
    paiement_total: float
    monnaie: str = "MRU"
    details: list[LigneDetail] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Calcul
# --------------------------------------------------------------------------- #
def coefficient_equite(zone: str, regles: dict) -> float:
    """Majoration appliquée aux zones difficiles d'accès (équité)."""
    return float(regles["coefficients_equite"].get(zone, 1.0))


def quantite_retenue(decl: Declaration) -> float:
    """Le paiement s'appuie sur la quantité VÉRIFIÉE si elle existe,
    sinon sur la quantité déclarée (déclaration non encore contrôlée)."""
    if decl.quantite_verifiee is not None:
        return float(decl.quantite_verifiee)
    return float(decl.quantite_declaree)


def calculer_score(
    etab: Etablissement,
    indicateurs: dict[str, Indicateur],
    declarations: list[Declaration],
    score_qualite: float,
    regles: dict,
) -> ScoreFBP:
    """Calcule le paiement FBP d'un établissement pour une période.

    `score_qualite` est exprimé sur 0..100 (issu d'une grille qualité) et
    normalisé en 0..1. `declarations` doit déjà être filtré sur la période.
    """
    score_qualite = max(0.0, min(float(score_qualite), 100.0)) / 100.0
    w_qualite = float(regles["ponderations"]["qualite"])
    coef = coefficient_equite(etab.zone, regles)

    paiement_quantite = 0.0
    details: list[LigneDetail] = []
    for d in declarations:
        ind = indicateurs.get(d.indicateur)
        if ind is None or ind.type != "quantite":
            continue
        q = quantite_retenue(d)
        montant = q * ind.tarif_unitaire
        paiement_quantite += montant
        taux = (q / ind.cible_mensuelle) if ind.cible_mensuelle else None
        details.append(
            LigneDetail(
                indicateur=ind.code,
                libelle=ind.libelle,
                quantite_retenue=q,
                tarif_unitaire=ind.tarif_unitaire,
                montant=round(montant, 2),
                taux_realisation=round(taux, 4) if taux is not None else None,
            )
        )

    bonus_qualite = paiement_quantite * w_qualite * score_qualite
    paiement_total = (paiement_quantite + bonus_qualite) * coef

    return ScoreFBP(
        etablissement=etab.code,
        nom=etab.nom,
        periode=declarations[0].periode if declarations else "",
        paiement_quantite=round(paiement_quantite, 2),
        score_qualite=round(score_qualite, 4),
        coefficient_equite=coef,
        bonus_qualite=round(bonus_qualite, 2),
        paiement_total=round(paiement_total, 2),
        monnaie=regles.get("monnaie", "MRU"),
        details=details,
    )


if __name__ == "__main__":  # démonstration rapide
    from app.config import REGLES_DEFAUT as R

    etab = Etablissement("CS001", "Centre de santé de Boghé", zone="rural", region="Brakna")
    inds = {
        "CONS": Indicateur("CONS", "Consultations curatives", "quantite", 150, 400, "consultations"),
        "ACCT": Indicateur("ACCT", "Accouchements assistés", "quantite", 2000, 40, "maternité"),
        "VACC": Indicateur("VACC", "Enfants complètement vaccinés", "quantite", 500, 80, "vaccination"),
    }
    decls = [
        Declaration("CS001", "CONS", "2026-04", 410, 395),
        Declaration("CS001", "ACCT", "2026-04", 38, 38),
        Declaration("CS001", "VACC", "2026-04", 75, 70),
    ]
    score = calculer_score(etab, inds, decls, score_qualite=82, regles=R)
    print(f"{score.nom} — {score.periode}")
    print(f"  Paiement quantité : {score.paiement_quantite:,.0f} {score.monnaie}")
    print(f"  Bonus qualité     : {score.bonus_qualite:,.0f} (qualité {score.score_qualite:.0%})")
    print(f"  Coefficient équité: ×{score.coefficient_equite}")
    print(f"  PAIEMENT TOTAL    : {score.paiement_total:,.0f} {score.monnaie}")
