"""Import / export des déclarations FBP (format CSV normalisé).

Répond à l'exigence : « Import/Export depuis/vers fichiers normalisés FBP ».
Utilise uniquement la bibliothèque standard (module csv).
"""
from __future__ import annotations

import csv
import io

COLONNES = [
    "etablissement",
    "indicateur",
    "periode",
    "quantite_declaree",
    "quantite_verifiee",
]


def parser_csv(contenu: str) -> list[dict]:
    """Transforme un CSV (texte) en liste de déclarations validées."""
    lecteur = csv.DictReader(io.StringIO(contenu))
    manquantes = set(COLONNES[:4]) - set(lecteur.fieldnames or [])
    if manquantes:
        raise ValueError(f"Colonnes manquantes dans le CSV : {sorted(manquantes)}")

    lignes: list[dict] = []
    for i, row in enumerate(lecteur, start=2):  # ligne 1 = en-têtes
        try:
            verifiee = row.get("quantite_verifiee", "").strip()
            lignes.append(
                {
                    "etablissement": row["etablissement"].strip(),
                    "indicateur": row["indicateur"].strip(),
                    "periode": row["periode"].strip(),
                    "quantite_declaree": float(row["quantite_declaree"]),
                    "quantite_verifiee": float(verifiee) if verifiee else None,
                }
            )
        except (ValueError, KeyError) as e:
            raise ValueError(f"Ligne {i} invalide : {e}") from e
    return lignes


def exporter_scores_csv(scores: list[dict]) -> str:
    """Sérialise les scores FBP calculés en CSV (pour paiement / archivage)."""
    sortie = io.StringIO()
    champs = [
        "etablissement", "nom", "periode", "paiement_quantite",
        "score_qualite", "coefficient_equite", "bonus_qualite",
        "paiement_total", "monnaie",
    ]
    writer = csv.DictWriter(sortie, fieldnames=champs, extrasaction="ignore")
    writer.writeheader()
    for s in scores:
        writer.writerow(s)
    return sortie.getvalue()
