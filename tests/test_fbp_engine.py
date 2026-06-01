"""Tests unitaires du moteur de calcul FBP."""
from app.config import REGLES_DEFAUT as R
from app.fbp_engine import Declaration, Etablissement, Indicateur, calculer_score


INDS = {
    "CONS": Indicateur("CONS", "Consultations", "quantite", 150, 400),
    "ACCT": Indicateur("ACCT", "Accouchements", "quantite", 2000, 40),
}


def test_paiement_quantite_utilise_la_quantite_verifiee():
    etab = Etablissement("CS001", "Test", zone="urbain")
    decls = [Declaration("CS001", "CONS", "2026-04", 400, 380)]
    score = calculer_score(etab, INDS, decls, score_qualite=0, regles=R)
    # 380 vérifiés × 150 = 57 000 ; qualité 0 ⇒ pas de bonus ; urbain ⇒ ×1.0
    assert score.paiement_quantite == 57000
    assert score.bonus_qualite == 0
    assert score.paiement_total == 57000


def test_bonus_qualite_et_coefficient_equite():
    etab = Etablissement("CS003", "Enclavé", zone="enclave")
    decls = [Declaration("CS003", "CONS", "2026-04", 400, 400)]
    score = calculer_score(etab, INDS, decls, score_qualite=80, regles=R)
    base = 400 * 150                         # 60 000
    bonus = base * 0.25 * 0.80               # 12 000
    total = (base + bonus) * 1.30            # enclave ⇒ ×1.30
    assert score.paiement_quantite == base
    assert round(score.bonus_qualite) == round(bonus)
    assert round(score.paiement_total) == round(total)


def test_quantite_declaree_si_non_verifiee():
    etab = Etablissement("CS002", "Sans vérif", zone="urbain")
    decls = [Declaration("CS002", "ACCT", "2026-04", 30, None)]
    score = calculer_score(etab, INDS, decls, score_qualite=0, regles=R)
    assert score.paiement_quantite == 30 * 2000


def test_taux_realisation_calcule():
    etab = Etablissement("CS001", "Test", zone="urbain")
    decls = [Declaration("CS001", "CONS", "2026-04", 200, 200)]
    score = calculer_score(etab, INDS, decls, score_qualite=50, regles=R)
    assert score.details[0].taux_realisation == 0.5    # 200 / 400
