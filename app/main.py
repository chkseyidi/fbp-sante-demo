"""API REST FBP + tableau de bord.

Expose le calcul des indicateurs FBP, la détection d'anomalies (IA) et
l'import/export, et sert un tableau de bord web. Lancement :

    uvicorn app.main:app --reload
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from dataclasses import asdict

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import anomaly, fbp_engine, importer, schemas
from app.config import charger_regles
from app.database import Base, SessionLocal, engine, get_db
from app.models import Declaration, Etablissement, Indicateur, ScoreQualite
from app.seed import seed

REGLES = charger_regles()
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Crée les tables et charge les données de démonstration au démarrage."""
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(
    title="Démo FBP Santé",
    description="Moteur d'indicateurs FBP + détection d'anomalies (audit intelligent).",
    version="0.1.0",
    lifespan=lifespan,
)


# --------------------------------------------------------------------------- #
# Helpers : ORM -> objets du moteur
# --------------------------------------------------------------------------- #
def _indicateurs(db: Session) -> dict[str, fbp_engine.Indicateur]:
    return {
        i.code: fbp_engine.Indicateur(
            code=i.code, libelle=i.libelle, type=i.type,
            tarif_unitaire=i.tarif_unitaire, cible_mensuelle=i.cible_mensuelle,
            domaine=i.domaine,
        )
        for i in db.scalars(select(Indicateur))
    }


def _declarations(db: Session, periode: str | None = None) -> list[fbp_engine.Declaration]:
    stmt = select(Declaration)
    if periode:
        stmt = stmt.where(Declaration.periode == periode)
    return [
        fbp_engine.Declaration(
            etablissement=d.etablissement_code, indicateur=d.indicateur_code,
            periode=d.periode, quantite_declaree=d.quantite_declaree,
            quantite_verifiee=d.quantite_verifiee,
        )
        for d in db.scalars(stmt)
    ]


def _score_qualite(db: Session, etab_code: str, periode: str) -> float:
    sq = db.scalar(
        select(ScoreQualite).where(
            ScoreQualite.etablissement_code == etab_code,
            ScoreQualite.periode == periode,
        )
    )
    return sq.score if sq else 0.0


def _historique(db: Session, periode: str) -> dict[tuple[str, str], list[float]]:
    """Historique des quantités déclarées AVANT `periode` (pour les z-scores)."""
    hist: dict[tuple[str, str], list[float]] = {}
    for d in db.scalars(select(Declaration).where(Declaration.periode < periode)):
        hist.setdefault((d.etablissement_code, d.indicateur_code), []).append(
            d.quantite_declaree
        )
    return hist


# --------------------------------------------------------------------------- #
# Endpoints de référence
# --------------------------------------------------------------------------- #
@app.get("/api/periodes")
def periodes(db: Session = Depends(get_db)):
    return sorted({d.periode for d in db.scalars(select(Declaration))})


@app.get("/api/etablissements")
def etablissements(db: Session = Depends(get_db)):
    return [
        {"code": e.code, "nom": e.nom, "zone": e.zone, "region": e.region}
        for e in db.scalars(select(Etablissement))
    ]


@app.get("/api/indicateurs")
def indicateurs(db: Session = Depends(get_db)):
    return [asdict(i) for i in _indicateurs(db).values()]


@app.get("/api/declarations", response_model=list[schemas.DeclarationOut])
def declarations(periode: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Declaration)
    if periode:
        stmt = stmt.where(Declaration.periode == periode)
    return [
        schemas.DeclarationOut(
            id=d.id, etablissement=d.etablissement_code, indicateur=d.indicateur_code,
            periode=d.periode, quantite_declaree=d.quantite_declaree,
            quantite_verifiee=d.quantite_verifiee,
        )
        for d in db.scalars(stmt)
    ]


@app.post("/api/declarations", response_model=schemas.DeclarationOut, status_code=201)
def creer_declaration(payload: schemas.DeclarationIn, db: Session = Depends(get_db)):
    if not db.get(Etablissement, payload.etablissement):
        raise HTTPException(404, f"Établissement inconnu : {payload.etablissement}")
    if not db.get(Indicateur, payload.indicateur):
        raise HTTPException(404, f"Indicateur inconnu : {payload.indicateur}")
    d = Declaration(
        etablissement_code=payload.etablissement, indicateur_code=payload.indicateur,
        periode=payload.periode, quantite_declaree=payload.quantite_declaree,
        quantite_verifiee=payload.quantite_verifiee,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return schemas.DeclarationOut(
        id=d.id, etablissement=d.etablissement_code, indicateur=d.indicateur_code,
        periode=d.periode, quantite_declaree=d.quantite_declaree,
        quantite_verifiee=d.quantite_verifiee,
    )


@app.post("/api/import")
async def importer_csv(fichier: UploadFile = File(...), db: Session = Depends(get_db)):
    """Importe des déclarations depuis un CSV normalisé (upsert par clé)."""
    try:
        lignes = importer.parser_csv((await fichier.read()).decode("utf-8"))
    except ValueError as e:
        raise HTTPException(400, str(e))

    insere = maj = 0
    for ligne in lignes:
        existante = db.scalar(
            select(Declaration).where(
                Declaration.etablissement_code == ligne["etablissement"],
                Declaration.indicateur_code == ligne["indicateur"],
                Declaration.periode == ligne["periode"],
            )
        )
        if existante:
            existante.quantite_declaree = ligne["quantite_declaree"]
            existante.quantite_verifiee = ligne["quantite_verifiee"]
            maj += 1
        else:
            db.add(Declaration(
                etablissement_code=ligne["etablissement"],
                indicateur_code=ligne["indicateur"], periode=ligne["periode"],
                quantite_declaree=ligne["quantite_declaree"],
                quantite_verifiee=ligne["quantite_verifiee"],
            ))
            insere += 1
    db.commit()
    return {"inserees": insere, "mises_a_jour": maj, "total": len(lignes)}


# --------------------------------------------------------------------------- #
# Cœur FBP : scores, anomalies, export
# --------------------------------------------------------------------------- #
def _calculer_scores(db: Session, periode: str) -> list[dict]:
    indicateurs_map = _indicateurs(db)
    etabs = list(db.scalars(select(Etablissement)))
    decls = _declarations(db, periode)
    par_etab: dict[str, list[fbp_engine.Declaration]] = {}
    for d in decls:
        par_etab.setdefault(d.etablissement, []).append(d)

    scores = []
    for e in etabs:
        etab = fbp_engine.Etablissement(e.code, e.nom, e.zone, e.region)
        score = fbp_engine.calculer_score(
            etab, indicateurs_map, par_etab.get(e.code, []),
            _score_qualite(db, e.code, periode), REGLES,
        )
        d = asdict(score)
        scores.append(d)
    scores.sort(key=lambda s: s["paiement_total"], reverse=True)
    return scores


@app.get("/api/fbp/scores", response_model=list[schemas.ScoreOut])
def fbp_scores(periode: str = Query(..., examples=["2026-04"]),
               db: Session = Depends(get_db)):
    return _calculer_scores(db, periode)


@app.get("/api/fbp/anomalies", response_model=list[schemas.AnomalieOut])
def fbp_anomalies(
    periode: str = Query(..., examples=["2026-04"]),
    methode: str = Query("regles", pattern="^(regles|iforest)$"),
    db: Session = Depends(get_db),
):
    indicateurs_map = _indicateurs(db)
    decls = _declarations(db, periode)
    if methode == "iforest":
        try:
            return anomaly.detecter_anomalies_isolation_forest(decls, indicateurs_map)
        except ImportError:
            pass  # scikit-learn absent : repli sur les règles explicables
    return anomaly.detecter_anomalies(decls, indicateurs_map, REGLES,
                                      _historique(db, periode))


@app.get("/api/fbp/export")
def fbp_export(periode: str, format: str = Query("csv", pattern="^(csv|json)$"),
               db: Session = Depends(get_db)):
    scores = _calculer_scores(db, periode)
    if format == "json":
        return JSONResponse(scores)
    contenu = importer.exporter_scores_csv(scores)
    return Response(
        contenu, media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=fbp_{periode}.csv"},
    )


# --------------------------------------------------------------------------- #
# Tableau de bord
# --------------------------------------------------------------------------- #
@app.get("/")
def dashboard():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
