"""Règle de départ à la retraite : âge limite selon le grade, départ groupé au 31 décembre."""

from datetime import date

import pytest

from personnel.retraite import age_limite, annee_depart, date_depart


@pytest.mark.parametrize(
    ("grade", "age"),
    [
        ("D1", 60),
        ("C3", 60),
        ("B3", 60),
        ("A1", 60),
        ("A3", 60),
        ("A4", 65),
        ("a5", 65),
        (" A7 ", 65),
        ("", 60),
        (None, 60),
    ],
)
def test_age_limite_selon_le_grade(grade, age):
    assert age_limite(grade) == age


def test_depart_au_31_decembre_de_l_annee_de_la_limite():
    # Né en janvier ou en décembre : tous partent ensemble le 31 décembre de l'année des 60 ans.
    assert date_depart(date(1966, 1, 2), 60) == date(2026, 12, 31)
    assert date_depart(date(1966, 12, 30), 60) == date(2026, 12, 31)
    # Né un 29 février : aucune date impossible.
    assert date_depart(date(1964, 2, 29), 65) == date(2029, 12, 31)


def test_annee_de_depart():
    assert annee_depart(date(1966, 5, 10), "A3") == 2026
    assert annee_depart(date(1966, 5, 10), "A4") == 2031
    assert annee_depart(None, "A4") is None
