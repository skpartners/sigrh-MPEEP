"""Départ à la retraite : la règle unique de toute l'application.

L'âge limite suit le grade : 60 ans de D1 à A3 (et sans grade renseigné), 65 ans de A4 à A7. Les agents qui atteignent
cet âge au cours d'une année partent ensemble, le 31 décembre de cette année, et non à leur date d'anniversaire.
Un âge repoussé par décret (porté sur le dossier de retraite) suit la même règle : départ au 31 décembre.
"""

from datetime import date

GRADES_65_ANS = frozenset({"A4", "A5", "A6", "A7"})
AGE_LIMITE = 60
AGE_LIMITE_CADRES_SUPERIEURS = 65


def age_limite(grade: str | None) -> int:
    """Âge limite statutaire du grade : 65 ans à partir de A4, 60 ans en dessous."""
    return AGE_LIMITE_CADRES_SUPERIEURS if (grade or "").strip().upper() in GRADES_65_ANS else AGE_LIMITE


def date_depart(naissance: date, age: int) -> date:
    """Le 31 décembre de l'année où l'agent atteint `age` : tous les départs d'une année sont groupés."""
    return date(naissance.year + age, 12, 31)


def annee_depart(naissance: date | None, grade: str | None) -> int | None:
    """Année du départ statutaire (None sans date de naissance)."""
    return naissance.year + age_limite(grade) if naissance else None
