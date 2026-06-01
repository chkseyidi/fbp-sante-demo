"""Jeu de données de démonstration (établissements, indicateurs, déclarations).

Génère plusieurs mois d'activité réaliste pour 5 formations sanitaires
mauritaniennes, avec quelques anomalies volontairement injectées afin que le
module IA ait quelque chose à détecter dans la démo.
"""
from __future__ import annotations

import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Declaration, Etablissement, Indicateur, ScoreQualite

random.seed(42)

ETABLISSEMENTS = [
    ("CS001", "Centre de santé de Boghé", "rural", "Brakna"),
    ("CS002", "Poste de santé de Nouadhibou", "urbain", "Dakhlet Nouadhibou"),
    ("CS003", "Centre de santé de Sélibaby", "enclave", "Guidimaka"),
    ("CS004", "Hôpital de Kiffa", "urbain", "Assaba"),
    ("CS005", "Poste de santé de Tichitt", "enclave", "Tagant"),
]

INDICATEURS = [
    ("CONS", "Consultations curatives", "quantite", 150, 400, "consultations"),
    ("ACCT", "Accouchements assistés", "quantite", 2000, 40, "maternité"),
    ("CPN",  "Consultations prénatales (CPN4)", "quantite", 400, 90, "maternité"),
    ("VACC", "Enfants complètement vaccinés", "quantite", 500, 80, "vaccination"),
    ("PF",   "Nouvelles utilisatrices planification familiale", "quantite", 350, 60, "PF"),
]

PERIODES = ["2026-01", "2026-02", "2026-03", "2026-04"]

# Anomalies volontairement injectées sur la dernière période (pour la démo IA).
# clé = (établissement, indicateur, période) -> (quantité_déclarée, quantité_vérifiée)
ANOMALIES_INJECTEES = {
    ("CS003", "CONS", "2026-04"): (1050, 430),   # sur-déclaration massive (Sélibaby)
    ("CS005", "VACC", "2026-04"): (210, 190),    # pic improbable de vaccinations (Tichitt)
}


def _verifiee(declaree: float) -> float:
    """Quantité vérifiée = déclarée avec un léger abattement réaliste (0–6 %)."""
    return round(declaree * (1 - random.uniform(0.0, 0.06)))


def seed(db: Session) -> None:
    if db.scalar(select(Etablissement).limit(1)):
        return  # déjà initialisé

    for code, nom, zone, region in ETABLISSEMENTS:
        db.add(Etablissement(code=code, nom=nom, zone=zone, region=region))
    for code, lib, typ, tarif, cible, dom in INDICATEURS:
        db.add(Indicateur(code=code, libelle=lib, type=typ,
                          tarif_unitaire=tarif, cible_mensuelle=cible, domaine=dom))
    db.flush()  # garantit que les parents existent avant les déclarations (FK)

    for etab in ETABLISSEMENTS:
        for periode in PERIODES:
            db.add(ScoreQualite(etablissement_code=etab[0], periode=periode,
                                score=round(random.uniform(65, 95), 1)))
            for ind in INDICATEURS:
                cle = (etab[0], ind[0], periode)
                if cle in ANOMALIES_INJECTEES:
                    declaree, verifiee = ANOMALIES_INJECTEES[cle]
                else:
                    cible = ind[4]
                    declaree = round(cible * random.uniform(0.85, 1.05))  # activité normale
                    verifiee = _verifiee(declaree)
                db.add(Declaration(
                    etablissement_code=etab[0], indicateur_code=ind[0],
                    periode=periode, quantite_declaree=declaree,
                    quantite_verifiee=verifiee,
                ))
    db.commit()


if __name__ == "__main__":
    from app.database import Base, SessionLocal, engine

    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        seed(session)
    print("Base initialisée avec les données de démonstration.")
