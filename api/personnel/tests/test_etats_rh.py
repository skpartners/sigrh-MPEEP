import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from personnel.models import Agent

pytestmark = pytest.mark.django_db


def _client(matricule: str) -> APIClient:
    client = APIClient()
    token = client.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    return client


@pytest.fixture
def api():
    call_command("seed_demo")
    return _client("DRH-2018-044")


@pytest.fixture
def admin(api):
    """L'administrateur : seul compte dont le tableau de bord couvre tout le ministère."""
    from django.contrib.auth.models import User

    from personnel.models import Organisme, Profil

    compte = User.objects.create_user(username="ADMIN-etats", password="Sigrh-Dev-2026")
    Profil.objects.create(user=compte, fonction="Administrateur", role="Administrateur", organisme=Organisme.objects.first(), administrateur=True)
    return _client("ADMIN-etats")


def test_etats_socio_demographiques_somment_l_effectif(admin):
    corps = admin.get("/api/v1/dashboard/etats/").json()
    assert corps["perimetre"] is False
    socio = corps["socio_demographie"]
    total = Agent.objects.count()
    assert socio["total"] == total and socio["hommes"] + socio["femmes"] == total
    for cle in ("par_categorie", "par_grade", "par_statut", "par_famille", "par_tranche_age"):
        assert sum(l["total"] for l in socio[cle]) == total, cle
        assert all(l["hommes"] + l["femmes"] == l["total"] for l in socio[cle])
    assert sum(p["total"] for p in socio["par_programme"]) == total
    assert all(sum(s["total"] for s in p["structures"]) == p["total"] for p in socio["par_programme"])
    assert all(l["libelle"].startswith("Catégorie") or l["libelle"] == "Non renseigné" for l in socio["par_categorie"])
    for cle in ("par_categorie", "par_grade", "par_statut", "par_famille", "par_tranche_age"):
        for ligne in socio[cle]:
            assert len(ligne["agents"]) == ligne["total"], cle
            assert sum(agent["sexe"] == "Femme" for agent in ligne["agents"]) == ligne["femmes"]
            assert all(agent["nom_complet"] and agent["structure"] and agent["matricule"] for agent in ligne["agents"])
    for programme in socio["par_programme"]:
        assert len(programme["agents"]) == programme["total"]
        assert all(len(structure["agents"]) == structure["total"] for structure in programme["structures"])


def test_sorties_de_carriere_projection_et_agents_admis(api):
    corps = api.get("/api/v1/dashboard/etats/?debut=2024&fin=2040").json()["sorties"]
    avec_date = Agent.objects.exclude(date_naissance=None).count()
    assert corps["admis"]["debut"] == 2024 and corps["admis"]["fin"] == 2040
    assert len(corps["admis"]["par_annee"]) == 17
    assert sum(a["total"] for a in corps["admis"]["par_annee"]) == len(corps["admis"]["agents"])
    assert len(corps["admis"]["agents"]) <= avec_date
    assert all(a["date_limite"][:4] == str(a["annee"]) for a in corps["admis"]["agents"])
    assert corps["projection"][-1]["libelle"].isdigit() and len(corps["projection"]) >= 11
    for ligne in corps["projection"]:
        assert len(ligne["agents"]) == ligne["total"]
        assert sum(agent["sexe"] == "Femme" for agent in ligne["agents"]) == ligne["femmes"]
        assert sum(agent["categorie_a"] for agent in ligne["agents"]) == ligne["cadres_a"]
        assert all(agent["nom_complet"] and agent["structure"] and agent["date_limite"] and agent["age_limite"] for agent in ligne["agents"])
    assert api.get("/api/v1/dashboard/etats/?debut=2030&fin=2024").status_code == 400


def test_responsables_et_detail_par_emploi_et_perimetre(api, admin):
    autres = admin.get("/api/v1/dashboard/etats/").json()["autres"]
    assert autres["responsables"]["structures_pourvues"] >= 1
    assert any("Direction des Ressources Humaines" == l["structure"] for l in autres["responsables"]["structures"])
    assert sum(l["effectif"] for l in autres["detail"]) == Agent.objects.count()
    assert all(len(l["agents"]) == l["effectif"] and all(a["nom_complet"] and a["structure"] for a in l["agents"]) for l in autres["detail"])
    # Le DRH ne voit que son périmètre, structures comprises.
    drh = api.get("/api/v1/dashboard/etats/").json()
    assert drh["perimetre"] is True and 0 < drh["socio_demographie"]["total"] < Agent.objects.count()
    assert sum(l["effectif"] for l in drh["autres"]["detail"]) == drh["socio_demographie"]["total"]
    assert drh["autres"]["responsables"]["structures_total"] < autres["responsables"]["structures_total"]
    # Un agent simple ne voit que son périmètre.
    assert _client("318490K").get("/api/v1/dashboard/etats/").status_code == 403  # un agent simple n'a pas le tableau de bord
    from personnel.models import ModuleHabilitation, Profil
    from personnel.utilisateurs import _defaut_role

    profil = Profil.objects.get(user__username="318490K")
    modules = ModuleHabilitation.objects.all()
    fonction = modules.get(libelle="Statistiques & RBAC").fonctions.get(libelle="Tableau de bord")
    profil.habilitations = _defaut_role(profil.role, len(modules))
    profil.precisions = {str(fonction.pk): "lecture"}
    profil.save()
    restreint = _client("318490K").get("/api/v1/dashboard/etats/").json()
    assert restreint["perimetre"] is True and restreint["socio_demographie"]["total"] < Agent.objects.count()
