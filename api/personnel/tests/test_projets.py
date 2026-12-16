"""Projets et études RH : organes, membres par matricule, communications du projet et visibilité des membres."""

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from personnel.models import Agent, EntiteTutelle, Notification, PoleMinisteriel, Profil, ProjetRH

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_isolee(settings, tmp_path):
    """Les pièces jointes de ces tests vont dans un dossier jetable, pas dans le dossier média du projet."""
    settings.MEDIA_ROOT = tmp_path

RACINE = "/api/v1/projets/"


def _compte(matricule: str, role: str, avec_compte: bool = True) -> User | None:
    Agent.objects.create(matricule=matricule, nom=f"Nom{matricule}", prenoms="Prénom", initiales="NP", corps="Corps", grade="B1", echelon="1", structure="Service", fonction=role)
    if not avec_compte:
        return None
    user = User.objects.create_user(username=matricule, password="x", first_name=matricule, last_name="Test")
    # La GRH revient au DRH : le directeur des tests dirige la DRH.
    structure = None
    if role == "Directeur":
        structure = EntiteTutelle.objects.filter(code="drh").first()
        if structure is None:
            pole = PoleMinisteriel.objects.first() or PoleMinisteriel.objects.create(code="pole-test", nom="Pôle de test", ordre=1)
            structure = EntiteTutelle.objects.create(code="drh", nom="Direction des Ressources Humaines", pole=pole, niveau="direction-centrale")
    Profil.objects.create(user=user, fonction=role, role=role, structure=structure)
    return user


def _client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def equipe():
    return {
        "directeur": _compte("DIR-P", "Directeur"),
        "membre_a": _compte("MA-P", "Agent"),
        "membre_b": _compte("MB-P", "Agent"),
        "etranger": _compte("ET-P", "Agent"),
    } | {"sans_compte": _compte("SC-P", "Agent", avec_compte=False)}


def _creer_projet(equipe) -> dict:
    reponse = _client(equipe["directeur"]).post(RACINE, {"intitule": "Recensement des emplois", "nature": "projet", "echeance": "2027-03-31"}, format="json")
    assert reponse.status_code == 201, reponse.content
    return reponse.json()


def test_le_gestionnaire_cree_un_projet_et_ses_organes(equipe):
    projet = _creer_projet(equipe)
    assert projet["intitule"] == "Recensement des emplois" and projet["peut_gerer"] is True and projet["organes_detail"] == []

    chef = _client(equipe["directeur"])
    assert chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "Comité technique"}, format="json").status_code == 201
    assert chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "comité technique"}, format="json").status_code == 409  # même nom, casse comprise
    assert chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": ""}, format="json").status_code == 400
    liste = chef.get(RACINE).json()
    assert liste["peut_gerer"] is True and liste["projets"][0]["organes"] == 1


def test_membres_par_matricule_avec_notification_et_matricules_inconnus(equipe):
    projet = _creer_projet(equipe)
    chef = _client(equipe["directeur"])
    organe = chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "GTT"}, format="json").json()["organes_detail"][0]

    ajout = chef.post(
        f"{RACINE}organes/{organe['id']}/membres/", {"matricules": ["MA-P", "MB-P", "SC-P", "INCONNU-1"], "fonction": "Rapporteur"}, format="json",
    )
    assert ajout.status_code == 201
    corps = ajout.json()
    assert corps["ajoutes"] == 3 and corps["inconnus"] == ["INCONNU-1"] and corps["prevenus"] == 2  # le membre sans compte n'est pas prévenu en ligne
    membres = {item["matricule"]: item for item in corps["organes_detail"][0]["membres"]}
    assert membres["MA-P"]["nom_complet"] and membres["MA-P"]["role"] == "Rapporteur" and membres["MA-P"]["compte"] is True
    assert membres["SC-P"]["compte"] is False
    assert Notification.objects.filter(destinataire=equipe["membre_a"], lien=f"/app/projets-etudes-rh?projet={projet['id']}").exists()

    # Une seconde saisie ne duplique personne ; un membre se retire.
    encore = chef.post(f"{RACINE}organes/{organe['id']}/membres/", {"matricules": "MA-P; MB-P"}, format="json").json()
    assert encore["ajoutes"] == 0 and encore["deja"] == ["MA-P", "MB-P"]
    assert chef.delete(f"{RACINE}membres/{membres['MB-P']['id']}/").status_code == 200
    assert chef.get(f"{RACINE}{projet['id']}/").json()["membres"] == 2


def test_recherche_d_un_agent_par_nom_ou_matricule(equipe):
    chef = _client(equipe["directeur"])
    assert [item["matricule"] for item in chef.get(f"{RACINE}agents/?q=NomMA").json()] == ["MA-P"]
    assert chef.get(f"{RACINE}agents/?q=SC-P").json()[0]["compte"] is False
    assert chef.get(f"{RACINE}agents/?q=M").json() == []  # deux caractères au moins
    assert _client(equipe["membre_a"]).get(f"{RACINE}agents/?q=NomMA").status_code == 403


def test_communiquer_a_tous_les_membres_ou_a_certains_organes(equipe):
    projet = _creer_projet(equipe)
    chef = _client(equipe["directeur"])
    gtt = chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "GTT"}, format="json").json()["organes_detail"][0]
    comite = chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "Comité technique"}, format="json").json()["organes_detail"][1]
    chef.post(f"{RACINE}organes/{gtt['id']}/membres/", {"matricules": ["MA-P"]}, format="json")
    chef.post(f"{RACINE}organes/{comite['id']}/membres/", {"matricules": ["MA-P", "MB-P", "SC-P"]}, format="json")
    Notification.objects.all().delete()

    tous = chef.post(
        f"{RACINE}{projet['id']}/communications/",
        {"objet": "Séance du 12 décembre", "message": "La séance se tient à 9 h.", "fichier": SimpleUploadedFile("ordre.pdf", b"%PDF-1.4 test", content_type="application/pdf")},
        format="multipart",
    )
    assert tous.status_code == 201
    assert tous.json()["prevenus"] == 2 and tous.json()["sans_compte"] == 1
    assert tous.json()["communications"][0]["destinataires"] == "Tous les membres du projet" and tous.json()["communications"][0]["piece_nom"] == "ordre.pdf"

    seul = chef.post(f"{RACINE}{projet['id']}/communications/", {"objet": "Point GTT", "message": "Réunion restreinte.", "organes": [gtt["id"]]}, format="multipart")
    assert seul.status_code == 201 and seul.json()["prevenus"] == 1
    assert Notification.objects.filter(destinataire=equipe["membre_b"], titre__startswith="Projet").count() == 1  # pas prévenu du message du GTT

    # Sans objet ou sans membre, rien ne part.
    assert chef.post(f"{RACINE}{projet['id']}/communications/", {"objet": "", "message": "x"}, format="json").status_code == 400
    vide = _client(equipe["directeur"]).post(RACINE, {"intitule": "Étude sans membres", "nature": "etude"}, format="json").json()
    assert chef.post(f"{RACINE}{vide['id']}/communications/", {"objet": "Bonjour", "message": "x"}, format="json").status_code == 400


def test_un_membre_ne_voit_que_ses_projets_ses_organes_et_ses_messages(equipe):
    projet = _creer_projet(equipe)
    autre = _client(equipe["directeur"]).post(RACINE, {"intitule": "Étude confidentielle", "nature": "etude"}, format="json").json()
    chef = _client(equipe["directeur"])
    gtt = chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "GTT"}, format="json").json()["organes_detail"][0]
    comite = chef.post(f"{RACINE}{projet['id']}/organes/", {"nom": "Comité technique"}, format="json").json()["organes_detail"][1]
    chef.post(f"{RACINE}organes/{gtt['id']}/membres/", {"matricules": ["MA-P"]}, format="json")
    chef.post(f"{RACINE}organes/{comite['id']}/membres/", {"matricules": ["MB-P"]}, format="json")
    reponse = chef.post(
        f"{RACINE}{projet['id']}/communications/",
        {"objet": "Réservé au comité", "message": "Texte.", "organes": [comite["id"]], "fichier": SimpleUploadedFile("note.pdf", b"%PDF-1.4 x", content_type="application/pdf")},
        format="multipart",
    ).json()
    chef.post(f"{RACINE}{projet['id']}/communications/", {"objet": "Pour tous", "message": "Texte."}, format="multipart")
    piece = reponse["communications"][-1]["id"] if reponse["communications"][-1]["objet"] == "Réservé au comité" else reponse["communications"][0]["id"]

    membre = _client(equipe["membre_a"])
    liste = membre.get(RACINE).json()
    assert liste["peut_gerer"] is False and [item["intitule"] for item in liste["projets"]] == ["Recensement des emplois"]
    detail = membre.get(f"{RACINE}{projet['id']}/").json()
    assert [organe["nom"] for organe in detail["organes_detail"]] == ["GTT"]  # pas le comité où il ne siège pas
    assert [item["objet"] for item in detail["communications"]] == ["Pour tous"]
    assert membre.get(f"{RACINE}{autre['id']}/").status_code == 404
    assert membre.get(f"{RACINE}communications/{piece}/piece/").status_code == 403
    assert _client(equipe["membre_b"]).get(f"{RACINE}communications/{piece}/piece/").status_code == 200

    # Il ne gère rien.
    assert membre.post(RACINE, {"intitule": "Mon projet"}, format="json").status_code == 403
    assert membre.post(f"{RACINE}{projet['id']}/organes/", {"nom": "X"}, format="json").status_code == 403
    assert membre.patch(f"{RACINE}{projet['id']}/", {"statut": "termine"}, format="json").status_code == 403
    assert _client(equipe["etranger"]).get(RACINE).json()["projets"] == []


def test_modifier_un_projet(equipe):
    projet = _creer_projet(equipe)
    chef = _client(equipe["directeur"])
    modifie = chef.patch(f"{RACINE}{projet['id']}/", {"statut": "termine", "intitule": "Recensement 2026", "echeance": ""}, format="json")
    assert modifie.status_code == 200 and modifie.json()["statut_libelle"] == "Terminé" and modifie.json()["echeance"] is None
    assert chef.patch(f"{RACINE}{projet['id']}/", {"statut": "inconnu"}, format="json").status_code == 400
    assert chef.patch(f"{RACINE}{projet['id']}/", {"echeance": "31/03/2027"}, format="json").status_code == 400
    assert ProjetRH.objects.get(pk=projet["id"]).intitule == "Recensement 2026"
