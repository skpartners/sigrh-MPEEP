"""Documents du profil agent : « Vu » à l'ouverture, « Lu » quand l'agent le confirme ; l'émetteur suit les deux."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from personnel.models import Agent, LecturePublication, Profil, Publication

pytestmark = pytest.mark.django_db


def _compte(matricule: str, role: str = "Agent") -> User:
    user = User.objects.create_user(username=matricule, password="x", first_name=matricule, last_name="Test")
    Profil.objects.create(user=user, fonction=role, role=role)
    Agent.objects.create(matricule=matricule, nom=matricule, prenoms="Test", initiales="T", corps="Corps", grade="B1", echelon="1", structure="Service")
    return user


def _client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def _evenements(user: User, identifiant: int) -> dict:
    return next(item for item in _client(user).get("/api/v1/evenements/").json()["evenements"] if item["id"] == identifiant)


@pytest.fixture
def note():
    return Publication.objects.create(
        reference="REF/TEST/VL", nature="note", urgence="normal", intitule="Note à lire", corps="Texte.", statut="diffuse", accuse=True, perimetre="tous",
    )


def test_vu_a_l_ouverture_puis_lu_a_la_confirmation(note):
    agent = _compte("AG-01")
    assert (_evenements(agent, note.id)["vue"], _evenements(agent, note.id)["lue"]) == (False, False)

    assert _client(agent).post(f"/api/v1/evenements/{note.id}/vu/").json() == {"id": note.id, "vue": True, "lue": False}
    assert (_evenements(agent, note.id)["vue"], _evenements(agent, note.id)["lue"]) == (True, False)
    # Ouvrir plusieurs fois ne change rien, et ne vaut jamais « lu ».
    assert _client(agent).post(f"/api/v1/evenements/{note.id}/vu/").json()["lue"] is False

    confirme = _client(agent).post(f"/api/v1/evenements/{note.id}/lu/")
    assert confirme.json() == {"id": note.id, "vue": True, "lue": True}
    premiere = LecturePublication.objects.get(publication=note, lecteur=agent)
    assert premiere.lu_le is not None and premiere.lu_le >= premiere.vue_le
    # Une seconde confirmation ne déplace pas la date ; une réouverture n'annule pas le « lu ».
    _client(agent).post(f"/api/v1/evenements/{note.id}/lu/")
    _client(agent).post(f"/api/v1/evenements/{note.id}/vu/")
    assert LecturePublication.objects.get(publication=note, lecteur=agent).lu_le == premiere.lu_le


def test_lu_sans_ouverture_vaut_aussi_vu(note):
    agent = _compte("AG-02")
    assert _client(agent).post(f"/api/v1/evenements/{note.id}/lu/").json() == {"id": note.id, "vue": True, "lue": True}
    assert LecturePublication.objects.filter(publication=note, lecteur=agent, lu_le__isnull=False).count() == 1


def test_le_registre_distingue_les_vues_et_les_lues(note):
    from personnel import communication

    premier, deuxieme, _troisieme = _compte("AG-11"), _compte("AG-12"), _compte("AG-13")
    _client(premier).post(f"/api/v1/evenements/{note.id}/vu/")
    _client(deuxieme).post(f"/api/v1/evenements/{note.id}/lu/")

    registre = communication._tableau()
    ligne = next(item for item in registre["publications"] if item["id"] == note.id)
    assert ligne["emargements"] == 2 and ligne["lus"] == 1
    assert ligne["taux_lu"] < ligne["taux"]
    indicateurs = registre["indicateurs"]
    assert indicateurs["signes"] >= 2 and indicateurs["lus"] >= 1 and indicateurs["taux_lu"] <= indicateurs["taux_lecture"]
