"""Chargement des règles FBP paramétrables.

Les règles (pondérations, coefficients d'équité, seuils d'anomalie) sont lues
depuis config/fbp_rules.yaml si PyYAML est disponible ; sinon les valeurs par
défaut ci-dessous sont utilisées. Cela rend le moteur exécutable sans aucune
dépendance externe.
"""
from __future__ import annotations

import os

REGLES_DEFAUT: dict = {
    "monnaie": "MRU",
    "ponderations": {
        "qualite": 0.25,          # poids du bonus qualité
    },
    "coefficients_equite": {       # majoration des zones difficiles (équité)
        "urbain": 1.00,
        "rural": 1.15,
        "enclave": 1.30,
    },
    "seuils_anomalie": {
        "sur_declaration": 0.15,   # écart déclaré/vérifié > 15 %
        "zscore": 2.5,             # pic statistique vs historique
        "deviation_min": 0.30,     # + écart relatif > 30 % (évite le bruit sur petits effectifs)
        "sur_performance": 1.50,   # réalisé/cible > 150 %
    },
}

CHEMIN_REGLES = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "config", "fbp_rules.yaml"
)


def charger_regles(chemin: str = CHEMIN_REGLES) -> dict:
    """Charge les règles depuis YAML, avec repli sur les valeurs par défaut."""
    try:
        import yaml  # type: ignore

        with open(chemin, "r", encoding="utf-8") as f:
            regles = yaml.safe_load(f)
        if isinstance(regles, dict):
            return regles
    except Exception:
        pass
    return REGLES_DEFAUT
