"""Composition d'équipe : N ajoute, N+1 confirme ; N+1 ajoute, N+2 confirme ; un supérieur ajoute d'autorité."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from personnel.models import Agent, Notification, Profil, RattachementEquipe

pytestmark = pytest.mark.django_db

URL = "/api/v1/equipe/rattachements/"


def _compte(matricule: str, role: str = "Chef de service", superieur: User | None = None) -> User:
    user = User.objects.create_user(username=matricule, password="x", first_name=matricule, last_name="Test")
    Profil.objects.create(user=user, fonction=role, role=role, superieur=superieur)
    return user


def _client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def chaine():
    """N+2 au sommet, N+1 en dessous, N en dessous encore, et trois agents sans équipe."""
    n2 = _compte("N2-01", "Directeur")
    n1 = _compte("N1-01", "Sous directeur", n2)
    n = _compte("N0-01", "Chef de service", n1)
    agents = [_compte(f"AG-0{i}", "Agent") for i in range(1, 4)]
    return n2, n1, n, agents


def test_n_ajoute_puis_n_plus_un_confirme(chaine):
    n2, n1, n, (a1, *_reste) = chaine
    cree = _client(n).post(URL, {"membre": a1.username}, format="json")
    assert cree.status_code == 201
    assert cree.json()["statut"] == "en_attente" and cree.json()["valideur"]["matricule"] == n1.username
    # Tant que N+1 n'a pas confirmé, l'agent ne relève pas de N.
    a1.profil.refresh_from_db()
    assert a1.profil.superieur_id is None
    assert Notification.objects.filter(destinataire=n1, titre="Un ajout d'équipe à confirmer").exists()

    liste = _client(n1).get(URL).json()
    assert [ligne["membre"]["matricule"] for ligne in liste["a_valider"]] == [a1.username]
    assert _client(n).get(URL).json()["en_attente"][0]["membre"]["matricule"] == a1.username

    # Ni l'auteur de la demande ni un homologue ne la confirment.
    identifiant = cree.json()["id"]
    assert _client(n).post(f"{URL}{identifiant}/decision/", {"decision": "valider"}, format="json").status_code == 403
    confirme = _client(n1).post(f"{URL}{identifiant}/decision/", {"decision": "valider"}, format="json")
    assert confirme.status_code == 200 and confirme.json()["statut"] == "valide"
    a1.profil.refresh_from_db()
    assert a1.profil.superieur_id == n.pk
    assert Notification.objects.filter(destinataire=n, titre="Ajout confirmé").exists()
    assert _client(n1).post(f"{URL}{identifiant}/decision/", {"decision": "valider"}, format="json").status_code == 409


def test_n_plus_un_ajoute_et_n_plus_deux_confirme(chaine):
    n2, n1, n, (_a1, a2, _a3) = chaine
    cree = _client(n1).post(URL, {"membre": a2.username}, format="json")
    assert cree.status_code == 201 and cree.json()["valideur"]["matricule"] == n2.username
    # N, qui est en dessous, ne confirme pas l'ajout de son supérieur.
    assert _client(n).post(f"{URL}{cree.json()['id']}/decision/", {"decision": "valider"}, format="json").status_code == 403
    assert _client(n2).post(f"{URL}{cree.json()['id']}/decision/", {"decision": "valider"}, format="json").status_code == 200
    a2.profil.refresh_from_db()
    assert a2.profil.superieur_id == n1.pk


def test_au_sommet_l_ajout_prend_effet_tout_de_suite(chaine):
    n2, _n1, _n, (_a1, _a2, a3) = chaine
    cree = _client(n2).post(URL, {"membre": a3.username}, format="json")
    assert cree.status_code == 201 and cree.json()["statut"] == "valide" and cree.json()["valideur"] is None
    a3.profil.refresh_from_db()
    assert a3.profil.superieur_id == n2.pk


def test_un_superieur_ajoute_d_autorite_dans_l_equipe_d_un_collaborateur(chaine):
    n2, n1, n, (a1, *_reste) = chaine
    ancien = _compte("CH-99", "Chef de service", n2)
    a1.profil.superieur = ancien
    a1.profil.save()
    # N+1 ajoute d'office à l'équipe de N : aucune confirmation, N est prévenu, l'ancien supérieur aussi.
    cree = _client(n1).post(URL, {"membre": a1.username, "responsable": n.username}, format="json")
    assert cree.status_code == 201 and cree.json()["statut"] == "valide" and cree.json()["d_autorite"] is True
    a1.profil.refresh_from_db()
    assert a1.profil.superieur_id == n.pk
    assert Notification.objects.filter(destinataire=n, titre="Un agent est ajouté à votre équipe").exists()
    assert Notification.objects.filter(destinataire=ancien, titre="Un agent change d'équipe").exists()
    # Un collaborateur ne peut pas ajouter d'autorité dans l'équipe de son supérieur.
    refuse = _client(n).post(URL, {"membre": _compte("AG-09", "Agent").username, "responsable": n1.username}, format="json")
    assert refuse.status_code == 403


def test_refus_motive_et_annulation(chaine):
    n2, n1, n, (a1, a2, _a3) = chaine
    cree = _client(n).post(URL, {"membre": a1.username}, format="json").json()
    sans_motif = _client(n1).post(f"{URL}{cree['id']}/decision/", {"decision": "refuser"}, format="json")
    assert sans_motif.status_code == 400
    refuse = _client(n1).post(f"{URL}{cree['id']}/decision/", {"decision": "refuser", "motif": "Cet agent reste au service courrier."}, format="json")
    assert refuse.status_code == 200 and refuse.json()["statut"] == "refuse"
    a1.profil.refresh_from_db()
    assert a1.profil.superieur_id is None
    assert Notification.objects.filter(destinataire=n, titre="Ajout refusé").exists()

    autre = _client(n).post(URL, {"membre": a2.username}, format="json").json()
    assert _client(n1).delete(f"{URL}{autre['id']}/").status_code == 403
    assert _client(n).delete(f"{URL}{autre['id']}/").status_code == 204
    assert RattachementEquipe.objects.get(pk=autre["id"]).statut == "annule"


def test_garde_fous_de_l_ajout(chaine):
    n2, n1, n, (a1, *_reste) = chaine
    # Un agent simple n'a pas d'équipe.
    assert _client(a1).post(URL, {"membre": n.username}, format="json").status_code == 403
    assert _client(a1).get(URL).json()["peut_ajouter"] is False
    # On n'ajoute ni son supérieur, ni soi-même, ni quelqu'un qui n'a pas de compte.
    assert _client(n).post(URL, {"membre": n1.username}, format="json").status_code == 400
    assert _client(n).post(URL, {"membre": n.username}, format="json").status_code == 400
    assert _client(n).post(URL, {"membre": "INCONNU"}, format="json").status_code == 400
    # Deux demandes identiques ne s'empilent pas ; un agent déjà rattaché n'est pas rajouté.
    assert _client(n).post(URL, {"membre": a1.username}, format="json").status_code == 201
    assert _client(n).post(URL, {"membre": a1.username}, format="json").status_code == 409
    a1.profil.superieur = n
    a1.profil.save()
    RattachementEquipe.objects.all().delete()
    assert _client(n).post(URL, {"membre": a1.username}, format="json").status_code == 409


def test_recherche_des_candidats(chaine):
    n2, n1, n, (a1, *_reste) = chaine
    Agent.objects.create(
        matricule=a1.username, nom="Koffi", prenoms="Awa", initiales="KA", corps="Corps", grade="B1", echelon="1", structure="Service courrier",
    )
    trouves = _client(n).get(f"{URL}candidats/?q=koffi").json()
    assert [ligne["matricule"] for ligne in trouves] == [a1.username]
    assert _client(n).get(f"{URL}candidats/?q=k").json() == []
    assert _client(a1).get(f"{URL}candidats/?q=koffi").json() == []
