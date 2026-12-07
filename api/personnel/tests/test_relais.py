"""Communication personnalisée : le document passe par les responsables choisis, qui le relaient dans leur structure."""

import pytest
from django.contrib.auth.models import User
from rest_framework.test import APIClient

from personnel.models import Agent, EntiteTutelle, LecturePublication, Notification, PoleMinisteriel, Profil, Publication, RelaiPublication

pytestmark = pytest.mark.django_db

REGISTRE = "/api/v1/communication/"


def _compte(matricule: str, role: str, structure: EntiteTutelle | None = None) -> User:
    user = User.objects.create_user(username=matricule, password="x", first_name=matricule, last_name="Test")
    Profil.objects.create(user=user, fonction=role, role=role, structure=structure)
    Agent.objects.create(
        matricule=matricule, nom=matricule, prenoms="Test", initiales="T", corps="Corps", grade="B1", echelon="1",
        structure=structure.nom if structure else "Ailleurs", fonction=role,
    )
    return user


def _client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture(autouse=True)
def habilite(monkeypatch):
    """La rédaction d'une communication demande une habilitation : on la donne, ce n'est pas ce que ces tests vérifient."""
    monkeypatch.setattr("personnel.communications._droit", lambda user: "saisie")


@pytest.fixture
def monde():
    pole = PoleMinisteriel.objects.create(code="pole-t", nom="Pôle T")
    ministere = EntiteTutelle.objects.create(code="min-t", nom="Ministère T", pole=pole, niveau="ministere")
    dga = EntiteTutelle.objects.create(code="dga-t", nom="Direction Générale A", pole=pole, niveau="direction-generale", parent=ministere)
    dgb = EntiteTutelle.objects.create(code="dgb-t", nom="Direction Générale B", pole=pole, niveau="direction-generale", parent=ministere)
    direction_a1 = EntiteTutelle.objects.create(code="da1-t", nom="Direction A1", pole=pole, niveau="direction-centrale", parent=dga)
    gestionnaire = _compte("DRH-T", "DRH")
    dg_a = _compte("DGA-T", "Directeur général", dga)
    dg_b = _compte("DGB-T", "Directeur général", dgb)
    directeur_a1 = _compte("DA1-T", "Directeur", direction_a1)
    agent_a = _compte("AGA-T", "Agent", dga)
    agent_a1 = _compte("AGA1-T", "Agent", direction_a1)
    agent_b = _compte("AGB-T", "Agent", dgb)
    return dict(
        gestionnaire=gestionnaire, dg_a=dg_a, dg_b=dg_b, directeur_a1=directeur_a1, agent_a=agent_a, agent_a1=agent_a1, agent_b=agent_b, dga=dga, dgb=dgb,
    )


def _rediger(monde, **plus) -> dict:
    corps = {
        "nature": "note", "urgence": "normal", "perimetre": "responsables", "intitule": "Recensement des admis au concours professionnel",
        "corps": "Un courrier a été signé.", "responsables": [monde["dg_a"].username], "message_relais": "Veuillez relayer à votre personnel.",
        "diffuser": "true", **plus,
    }
    reponse = _client(monde["gestionnaire"]).post(REGISTRE, corps, format="json")
    assert reponse.status_code == 201, reponse.content
    return reponse.json()


def _diffuser(monde, identifiant: int) -> None:
    visa = _client(monde["gestionnaire"])
    # Seul le DRH vise : le gestionnaire de l'essai l'est (rôle « DRH »).
    assert visa.post(f"{REGISTRE}{identifiant}/viser/").status_code == 200


def test_la_liste_des_responsables_a_cocher_exclut_les_agents_et_l_emetteur(monde):
    reponse = _client(monde["gestionnaire"]).get(f"{REGISTRE}responsables/")
    assert reponse.status_code == 200
    matricules = {item["matricule"] for item in reponse.json()["responsables"]}
    assert matricules == {"DGA-T", "DGB-T", "DA1-T"}
    dga = next(item for item in reponse.json()["responsables"] if item["matricule"] == "DGA-T")
    assert dga["structure"] == "Direction Générale A" and dga["niveau"] == "direction-generale"


def test_seuls_les_responsables_choisis_sont_prevenus_avant_le_relais(monde):
    ligne = _rediger(monde)
    assert ligne["perimetre"] == "responsables" and ligne["relais"]["responsables"][0]["nom"]
    # Rien ne part avant le visa du DRH.
    assert not Notification.objects.filter(titre="Une communication à relayer").exists()
    _diffuser(monde, ligne["id"])

    assert Notification.objects.filter(destinataire=monde["dg_a"], titre="Une communication à relayer").count() == 1
    # Ni le personnel de la DGA, ni l'autre direction générale, ni les autres responsables ne reçoivent rien.
    for autre in ("agent_a", "agent_a1", "agent_b", "dg_b", "directeur_a1"):
        assert not Notification.objects.filter(destinataire=monde[autre]).exists()
        evenements = _client(monde[autre]).get("/api/v1/evenements/").json()["evenements"]
        assert ligne["id"] not in {item["id"] for item in evenements}

    evenements = _client(monde["dg_a"]).get("/api/v1/evenements/").json()["evenements"]
    recue = next(item for item in evenements if item["id"] == ligne["id"])
    assert recue["a_relayer"] is True and recue["relais_message"] == "Veuillez relayer à votre personnel." and recue["deja_relaye"] is False


def test_le_responsable_relaie_a_tout_le_personnel_de_sa_structure(monde):
    ligne = _rediger(monde)
    _diffuser(monde, ligne["id"])
    dg = _client(monde["dg_a"])

    avant = dg.get(f"/api/v1/evenements/{ligne['id']}/relais/").json()
    assert avant["structure"]["nom"] == "Direction Générale A" and avant["personnel_relaye"] is False
    assert {item["matricule"] for item in avant["candidats"]} == {"DA1-T"}  # ses responsables, pas ceux de l'autre direction générale

    fait = dg.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "personnel", "message": "Merci de répondre."}, format="json")
    assert fait.status_code == 201 and fait.json()["prevenus"] >= 2
    for destinataire in ("agent_a", "agent_a1", "directeur_a1"):
        assert Notification.objects.filter(destinataire=monde[destinataire], titre="Nouvelle communication de la DRH").exists()
        evenements = _client(monde[destinataire]).get("/api/v1/evenements/").json()["evenements"]
        assert ligne["id"] in {item["id"] for item in evenements}
    # L'autre direction générale n'est pas touchée ; un second relais à la même structure est refusé.
    assert not Notification.objects.filter(destinataire=monde["agent_b"]).exists()
    assert dg.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "personnel"}, format="json").status_code == 409

    suivi = _client(monde["gestionnaire"]).get(REGISTRE).json()
    registre = next(item for item in suivi["publications"] if item["id"] == ligne["id"])
    assert registre["cible"] >= 4  # le responsable choisi, puis le personnel de sa structure
    assert registre["relais"]["responsables"][0]["relaye"] is True
    assert registre["relais"]["diffusions"][0]["structure"] == "Direction Générale A"


def test_le_responsable_relaie_a_des_responsables_de_sa_structure_qui_relaient_a_leur_tour(monde):
    ligne = _rediger(monde)
    _diffuser(monde, ligne["id"])
    dg = _client(monde["dg_a"])

    # Un responsable d'une autre structure ne se choisit pas.
    refus = dg.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "responsables", "responsables": ["DGB-T"]}, format="json")
    assert refus.status_code == 400
    ok = dg.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "responsables", "responsables": ["DA1-T"], "message": "Suivez la collecte."}, format="json")
    assert ok.status_code == 201 and ok.json()["prevenus"] == 1
    assert dg.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "responsables", "responsables": ["DA1-T"]}, format="json").status_code == 409
    assert RelaiPublication.objects.get(publication_id=ligne["id"], destinataire=monde["directeur_a1"]).expediteur == monde["dg_a"]

    # Le directeur, à son tour, relaie à son personnel : les agents de sa direction seulement.
    directeur = _client(monde["directeur_a1"])
    assert directeur.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "personnel"}, format="json").status_code == 201
    evenements = _client(monde["agent_a1"]).get("/api/v1/evenements/").json()["evenements"]
    assert ligne["id"] in {item["id"] for item in evenements}
    evenements = _client(monde["agent_a"]).get("/api/v1/evenements/").json()["evenements"]
    assert ligne["id"] not in {item["id"] for item in evenements}  # le personnel de la DGA directe attend encore le relais du DG


def test_on_ne_relaie_que_ce_qui_vous_a_ete_confie(monde):
    ligne = _rediger(monde)
    _diffuser(monde, ligne["id"])
    for intrus in ("dg_b", "agent_a", "gestionnaire"):
        client = _client(monde[intrus])
        assert client.get(f"/api/v1/evenements/{ligne['id']}/relais/").status_code == 403
        assert client.post(f"/api/v1/evenements/{ligne['id']}/relayer/", {"portee": "personnel"}, format="json").status_code == 403
    # Sans portée, ou avant la diffusion, rien ne part.
    assert _client(monde["dg_a"]).post(f"/api/v1/evenements/{ligne['id']}/relayer/", {}, format="json").status_code == 400
    brouillon = _rediger(monde, diffuser="false", responsables=["DGB-T"])
    assert _client(monde["dg_b"]).post(f"/api/v1/evenements/{brouillon['id']}/relayer/", {"portee": "personnel"}, format="json").status_code == 403


def test_une_communication_personnalisee_demande_au_moins_un_responsable(monde):
    reponse = _client(monde["gestionnaire"]).post(
        REGISTRE,
        {"nature": "note", "urgence": "normal", "perimetre": "responsables", "intitule": "Sans destinataire", "corps": "x", "responsables": ["AGA-T", "INCONNU"]},
        format="json",
    )
    assert reponse.status_code == 400  # un agent simple n'est pas un responsable à cocher
    assert not Publication.objects.filter(intitule="Sans destinataire").exists()


def test_un_document_officiel_public_touche_tout_le_monde_sans_relais(monde):
    ligne = _rediger(monde, publique="true", responsables=[], intitule="Décret portant formation continue")
    assert ligne["perimetre"] == "tous" and ligne["publique"] is True
    assert not RelaiPublication.objects.exists()
    _diffuser(monde, ligne["id"])
    for destinataire in ("agent_a", "agent_b", "dg_b"):
        evenements = _client(monde[destinataire]).get("/api/v1/evenements/").json()["evenements"]
        assert ligne["id"] in {item["id"] for item in evenements}
    # Public : lisible sans connexion, avec sa pièce.
    publique = APIClient().get("/api/v1/public/communications/")
    assert publique.status_code == 200 and any(item["titre"] == "Décret portant formation continue" for item in publique.json())


def test_le_vu_d_un_relais_se_suit_dans_le_registre(monde):
    ligne = _rediger(monde)
    _diffuser(monde, ligne["id"])
    suivi = lambda: next(i for i in _client(monde["gestionnaire"]).get(REGISTRE).json()["publications"] if i["id"] == ligne["id"])["relais"]["responsables"][0]  # noqa: E731
    assert suivi()["vu"] is False
    _client(monde["dg_a"]).post(f"/api/v1/evenements/{ligne['id']}/vu/")
    assert suivi()["vu"] is True and LecturePublication.objects.filter(publication_id=ligne["id"], lecteur=monde["dg_a"]).exists()
