import pytest
from django.contrib.auth.models import User
from django.core.management import call_command

from personnel.models import Profil
from personnel.utilisateurs import perimetre_matricules

pytestmark = pytest.mark.django_db


@pytest.fixture
def drh():
    call_command("seed_demo")
    return User.objects.get(username="DRH-2018-044")


def test_acces_tous_voit_tout_le_personnel(drh):
    Profil.objects.filter(user=drh).update(acces_personnel="tous")
    drh.refresh_from_db()
    assert perimetre_matricules(drh) is None


def test_acces_structure_limite_au_rattachement(drh):
    Profil.objects.filter(user=drh).update(acces_personnel="structure")
    drh = User.objects.get(pk=drh.pk)
    perimetre = perimetre_matricules(drh)
    assert perimetre is not None and drh.username in perimetre


def test_admin_voit_toujours_tout(drh):
    Profil.objects.filter(user=drh).update(administrateur=True, acces_personnel="structure")
    assert perimetre_matricules(User.objects.get(pk=drh.pk)) is None
