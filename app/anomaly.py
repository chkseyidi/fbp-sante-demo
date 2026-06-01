"""Module IA — détection d'anomalies dans les déclarations FBP.

Répond à l'exigence des AMI : « Module IA : détection d'anomalies dans les
déclarations » et « prédiction des cibles à vérifier (audit intelligent) ».

Trois règles explicables (sans dépendance externe) :
  1. Sur-déclaration  : écart (déclaré − vérifié) / déclaré au-delà d'un seuil.
  2. Pic statistique  : z-score de la quantité déclarée vs l'historique de
                        l'établissement pour le même indicateur.
  3. Sur-performance  : réalisation très supérieure à la cible (improbable).

Chaque déclaration suspecte reçoit un `score_risque` (0..1) et des `raisons`
lisibles, puis la liste est triée par risque décroissant → file d'audit.

Une détection multivariée optionnelle (IsolationForest, scikit-learn) est
fournie si la librairie est installée — sinon le moteur fonctionne sans.
"""
from __future__ import annotations

import statistics
from typing import Optional

from app.fbp_engine import Declaration, Indicateur


def detecter_anomalies(
    declarations: list[Declaration],
    indicateurs: dict[str, Indicateur],
    regles: dict,
    historique: Optional[dict[tuple[str, str], list[float]]] = None,
) -> list[dict]:
    """Retourne la liste des déclarations suspectes, triée par risque.

    `historique` : { (code_etab, code_indicateur): [quantités déclarées passées] }
    """
    seuils = regles["seuils_anomalie"]
    historique = historique or {}
    resultats: list[dict] = []

    for d in declarations:
        raisons: list[str] = []
        score_risque = 0.0

        # 1. Sur-déclaration (déclaré vs vérifié)
        if d.quantite_verifiee is not None and d.quantite_declaree > 0:
            ecart = (d.quantite_declaree - d.quantite_verifiee) / d.quantite_declaree
            if ecart > seuils["sur_declaration"]:
                raisons.append(
                    f"Sur-déclaration de {ecart:.0%} "
                    f"(déclaré {d.quantite_declaree:.0f}, vérifié {d.quantite_verifiee:.0f})"
                )
                score_risque += min(ecart, 1.0)

        # 2. Pic statistique vs historique de l'établissement.
        #    On exige À LA FOIS un z-score élevé ET un écart relatif matériel,
        #    pour ne pas signaler des variations triviales sur petits effectifs.
        hist = historique.get((d.etablissement, d.indicateur), [])
        if len(hist) >= 3:
            moyenne = statistics.mean(hist)
            ecart_type = statistics.pstdev(hist)
            deviation_relative = abs(d.quantite_declaree - moyenne) / moyenne if moyenne else 0.0
            if ecart_type > 0 and deviation_relative > seuils.get("deviation_min", 0.30):
                z = (d.quantite_declaree - moyenne) / ecart_type
                if abs(z) > seuils["zscore"]:
                    raisons.append(
                        f"Pic statistique (z = {z:+.1f}, {deviation_relative:+.0%} vs moyenne {moyenne:.0f})"
                    )
                    score_risque += min(abs(z) / 10.0, 1.0)

        # 3. Sur-performance vs cible
        ind = indicateurs.get(d.indicateur)
        if ind and ind.cible_mensuelle:
            taux = d.quantite_declaree / ind.cible_mensuelle
            if taux > seuils["sur_performance"]:
                raisons.append(f"Réalisation à {taux:.0%} de la cible (improbable)")
                score_risque += min(taux - 1.0, 1.0)

        if raisons:
            resultats.append(
                {
                    "etablissement": d.etablissement,
                    "indicateur": d.indicateur,
                    "periode": d.periode,
                    "quantite_declaree": d.quantite_declaree,
                    "quantite_verifiee": d.quantite_verifiee,
                    "score_risque": round(min(score_risque, 1.0), 3),
                    "raisons": raisons,
                }
            )

    resultats.sort(key=lambda r: r["score_risque"], reverse=True)
    return resultats


def detecter_anomalies_isolation_forest(
    declarations: list[Declaration],
    indicateurs: dict[str, Indicateur],
    contamination: float = 0.1,
) -> list[dict]:
    """Détection multivariée optionnelle via IsolationForest (scikit-learn).

    Lève ImportError si scikit-learn n'est pas installé : l'appelant doit
    retomber sur `detecter_anomalies`.
    """
    from sklearn.ensemble import IsolationForest  # import paresseux

    lignes, features = [], []
    for d in declarations:
        ind = indicateurs.get(d.indicateur)
        cible = ind.cible_mensuelle if ind else 0.0
        verifiee = d.quantite_verifiee if d.quantite_verifiee is not None else d.quantite_declaree
        ecart = (d.quantite_declaree - verifiee)
        taux = (d.quantite_declaree / cible) if cible else 0.0
        features.append([d.quantite_declaree, verifiee, ecart, taux])
        lignes.append(d)

    if len(features) < 5:
        return []

    modele = IsolationForest(contamination=contamination, random_state=42)
    pred = modele.fit_predict(features)            # -1 = anomalie
    scores = -modele.score_samples(features)       # plus élevé = plus suspect

    resultats = []
    for d, p, s in zip(lignes, pred, scores):
        if p == -1:
            resultats.append(
                {
                    "etablissement": d.etablissement,
                    "indicateur": d.indicateur,
                    "periode": d.periode,
                    "score_risque": round(float(s), 3),
                    "raisons": ["Profil atypique détecté (IsolationForest, multivarié)"],
                }
            )
    resultats.sort(key=lambda r: r["score_risque"], reverse=True)
    return resultats
