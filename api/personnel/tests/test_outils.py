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


def test_tronquer_nettoie_et_coupe():
    from personnel.outils import tronquer

    assert tronquer("  bonjour  ", 4) == "bonj"
    assert tronquer(None, 10) == ""
    assert tronquer(12, 10) == "12"


def test_date_stricte():
    from datetime import date

    import pytest

    from personnel.outils import date_stricte

    assert date_stricte("") is None
    assert date_stricte(None) is None
    assert date_stricte(" 2026-12-20 ") == date(2026, 12, 20)
    with pytest.raises(ValueError, match="AAAA-MM-JJ"):
        date_stricte("20/12/2026")


@pytest.mark.django_db
def test_notifier_coupe_aux_longueurs_du_modele_et_ignore_l_absent():
    from django.contrib.auth.models import User

    from personnel.models import Notification
    from personnel.outils import notifier

    notifier(None, "Titre", "Message")
    assert Notification.objects.count() == 0
    compte = User.objects.create_user("notif-test", password="x")
    notifier(compte, "T" * 300, "M" * 400, "/app/" + "x" * 300)
    n = Notification.objects.get(destinataire=compte)
    assert (len(n.titre), len(n.message), len(n.lien)) == (160, 280, 200)
    assert n.categorie == Notification.Categorie.SYSTEME
