"""Numérotation des références : plus grand numéro déjà attribué plus 1, jamais le nombre de lignes."""

import pytest

from personnel.models import TicketDsi
from personnel.outils import prochaine_reference

pytestmark = pytest.mark.django_db


def _ticket(reference: str) -> None:
    TicketDsi.objects.create(reference=reference, nom="Test", objet="Test")


def test_premiere_reference_de_la_serie():
    assert prochaine_reference(TicketDsi, "reference", "TKT-2026-", 4) == "TKT-2026-0001"


def test_suit_le_plus_grand_numero_et_non_le_nombre_de_lignes():
    # Une ligne supprimée laisse un trou : compter les lignes redonnerait un numéro déjà pris.
    _ticket("TKT-2026-0001")
    _ticket("TKT-2026-0003")
    assert prochaine_reference(TicketDsi, "reference", "TKT-2026-", 4) == "TKT-2026-0004"


def test_les_series_sont_independantes():
    _ticket("TKT-2025-0009")
    assert prochaine_reference(TicketDsi, "reference", "TKT-2026-", 4) == "TKT-2026-0001"
    assert prochaine_reference(TicketDsi, "reference", "TKT-2025-", 4) == "TKT-2025-0010"


def test_depasse_la_largeur_sans_casser():
    _ticket("TKT-2026-9999")
    assert prochaine_reference(TicketDsi, "reference", "TKT-2026-", 4) == "TKT-2026-10000"
