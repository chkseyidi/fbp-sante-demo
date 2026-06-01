# Démo FBP Santé — moteur d'indicateurs & audit intelligent

Application de démonstration **open source** illustrant un module de
**Financement Basé sur la Performance (FBP)** appliqué à la santé :
calcul automatique des indicateurs (quantité, qualité, équité), **détection
d'anomalies par IA** dans les déclarations, import/export normalisé et
tableau de bord web.

> Projet construit comme **preuve technique** dans le cadre des avis à
> manifestation d'intérêt du Projet INAYA élargi (Ministère de la Santé,
> Mauritanie) — postes *Développeur Web & Backend* et *Mobile & Front-End*.
> Les données sont **fictives** et servent uniquement à la démonstration.

---

## Fonctionnalités (et correspondance avec les AMI)

| Exigence de l'AMI | Implémentation |
|---|---|
| « Calcul automatique des indicateurs FBP (quantité, qualité, équité) » | `app/fbp_engine.py` — paiement quantité (sur quantité **vérifiée**), bonus qualité, coefficient d'équité par zone |
| « Règles paramétrables (pondérations, seuils, périodes) » | `config/fbp_rules.yaml` — rechargé sans modifier le code |
| « Module IA : détection d'anomalies dans les déclarations » | `app/anomaly.py` — règles explicables (sur-déclaration, pic statistique, sur-performance) + **IsolationForest** optionnel |
| « Prédiction des cibles à vérifier (audit intelligent) » | Score de risque + tri décroissant ⇒ file d'audit |
| « Import/Export depuis/vers fichiers normalisés FBP » | `app/importer.py` — CSV (upsert) et export CSV/JSON |
| « API REST sécurisable, microservices » | `app/main.py` — FastAPI (OpenAPI/Swagger auto) |
| « Tableaux de bord financiers » | `static/index.html` — KPI, graphiques (Chart.js), responsive |
| « PostgreSQL (obligatoire), SQLite » | SQLAlchemy 2.0 — SQLite par défaut, PostgreSQL via `DATABASE_URL` |
| « Tests (Pytest), couverture logique métier » | `tests/` — moteur de calcul + détection d'anomalies |

## Architecture

```
app/
  fbp_engine.py   moteur de calcul FBP (stdlib pur, testable)
  anomaly.py      détection d'anomalies — règles + IsolationForest (optionnel)
  config.py       chargement des règles paramétrables (YAML)
  models.py       modèle relationnel (SQLAlchemy)
  schemas.py      validation Pydantic
  importer.py     import/export CSV
  seed.py         données de démonstration (avec anomalies injectées)
  main.py         API REST FastAPI + service du tableau de bord
config/fbp_rules.yaml   pondérations, équité, seuils d'anomalie
static/index.html       tableau de bord web
tests/                  tests unitaires (pytest)
```

## Démarrage

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Tableau de bord : <http://localhost:8000/>
- Documentation interactive de l'API (Swagger) : <http://localhost:8000/docs>

La base SQLite et les données de démonstration sont créées automatiquement au
premier lancement.

## Principaux points d'API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/fbp/scores?periode=2026-04` | Paiements FBP calculés par établissement |
| GET | `/api/fbp/anomalies?periode=2026-04&methode=regles\|iforest` | Déclarations suspectes (audit) |
| GET | `/api/fbp/export?periode=2026-04&format=csv\|json` | Export des paiements |
| POST | `/api/declarations` | Saisie d'une déclaration |
| POST | `/api/import` | Import d'un CSV normalisé (`data/sample_declarations.csv`) |

## Modèle de calcul FBP

```
paiement_quantité = Σ (quantité_vérifiée × tarif_unitaire)
bonus_qualité     = paiement_quantité × pondération_qualité × score_qualité
paiement_total    = (paiement_quantité + bonus_qualité) × coefficient_équité(zone)
```

Le paiement s'appuie sur la quantité **vérifiée** (contre-visite) lorsqu'elle
existe, conformément à la logique FBP (vérification avant paiement).

## Détection d'anomalies (audit intelligent)

Trois règles **explicables**, complétées par une détection multivariée
optionnelle (IsolationForest) :

1. **Sur-déclaration** — écart (déclaré − vérifié) / déclaré au-delà d'un seuil.
2. **Pic statistique** — z-score de la quantité vs l'historique de l'établissement.
3. **Sur-performance** — réalisation très supérieure à la cible (improbable).

Chaque déclaration suspecte reçoit un **score de risque** et des **raisons
lisibles**, puis la liste est triée pour prioriser les contre-visites.

## Tests

```bash
pytest -q
```

## Licence

MIT — usage libre à des fins de démonstration et d'évaluation.
