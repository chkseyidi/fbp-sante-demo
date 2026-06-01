"""Tests unitaires de la détection d'anomalies (module IA)."""
from app.anomaly import detecter_anomalies
from app.config import REGLES_DEFAUT as R
from app.fbp_engine import Declaration, Indicateur


INDS = {"CONS": Indicateur("CONS", "Consultations", "quantite", 150, 400)}


def test_sur_declaration_detectee():
    decls = [Declaration("CS001", "CONS", "2026-04", 1000, 400)]  # 60 % d'écart
    res = detecter_anomalies(decls, INDS, R)
    assert len(res) == 1
    assert any("Sur-déclaration" in r for r in res[0]["raisons"])


def test_declaration_normale_non_signalee():
    decls = [Declaration("CS001", "CONS", "2026-04", 390, 380)]  # écart ~2,5 %
    hist = {("CS001", "CONS"): [380, 390, 385, 395]}
    res = detecter_anomalies(decls, INDS, R, hist)
    assert res == []


def test_pic_statistique_detecte():
    decls = [Declaration("CS001", "CONS", "2026-04", 900, 900)]
    hist = {("CS001", "CONS"): [400, 410, 395, 405, 400]}
    res = detecter_anomalies(decls, INDS, R, hist)
    assert any("Pic statistique" in r for r in res[0]["raisons"])


def test_resultats_tries_par_risque():
    decls = [
        Declaration("CS001", "CONS", "2026-04", 600, 480),    # sur-déclaration 20 %
        Declaration("CS002", "CONS", "2026-04", 1200, 300),   # sur-déclaration 75 % + sur-performance
    ]
    res = detecter_anomalies(decls, INDS, R)
    assert len(res) == 2
    assert res[0]["etablissement"] == "CS002"                 # le plus risqué en tête
    assert res[0]["score_risque"] >= res[1]["score_risque"]
