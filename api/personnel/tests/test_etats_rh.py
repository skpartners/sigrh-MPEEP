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

    from personnel.models import Profil

    compte = User.objects.create_user(username="ADMIN-etats", password="Sigrh-Dev-2026")
    Profil.objects.create(user=compte, fonction="Administrateur", role="Administrateur", administrateur=True)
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


def test_les_etats_comptent_par_direction_generale_et_cabinet_detaille(admin):
    """Les effectifs par structure se présentent comme dans le tableau croisé : une ligne par direction générale, le Cabinet
    détaillé par ses directions, rien au-dessous. La fiche d'un agent garde son rattachement exact."""
    from personnel.models import EntiteTutelle

    cabinet = EntiteTutelle.objects.get(code="cabinet")
    dgpe = EntiteTutelle.objects.get(code="dgpe")
    drh = EntiteTutelle.objects.get(nom="Direction des Ressources Humaines", parent=cabinet)
    EntiteTutelle.objects.create(code="sd-test-drh", nom="Sous-direction Test DRH", pole=drh.pole, niveau="sous-direction", parent=drh)
    EntiteTutelle.objects.create(code="sd-test-dgpe", nom="Sous-direction Test DGPE", pole=dgpe.pole, niveau="sous-direction", parent=dgpe)

    def agent(matricule, **rattachement):
        Agent.objects.create(matricule=matricule, nom="TEST", prenoms="Test", initiales="TT", corps="—", grade="—", echelon="—", **rattachement)

    agent("ET-1", structure=drh.nom, direction=drh.nom, sous_direction="Sous-direction Test DRH")
    agent("ET-2", structure="Cabinet", direction="Cabinet")
    agent("ET-3", structure=dgpe.nom, direction=dgpe.nom, sous_direction="Sous-direction Test DGPE")
    agent("ET-4", structure="Direction Inconnue", direction="Direction Inconnue")

    etats = admin.get("/api/v1/dashboard/etats/").json()
    lignes = {structure["libelle"]: structure for programme in etats["socio_demographie"]["par_programme"] for structure in programme["structures"]}
    # Une sous-direction ne fait pas une ligne : ses agents sont comptés avec leur direction, ceux de la direction générale avec elle.
    assert "Sous-direction Test DRH" not in lignes and "Sous-direction Test DGPE" not in lignes and "Direction Inconnue" not in lignes
    assert lignes[drh.nom]["total"] >= 1
    assert lignes["Cabinet (hors directions)"]["total"] >= 1
    assert lignes[dgpe.nom]["total"] >= 1
    assert lignes["Hors organigramme"]["total"] >= 1
    permis = (
        {e.nom for e in EntiteTutelle.objects.filter(niveau="direction-generale")}
        | {e.nom for e in EntiteTutelle.objects.filter(parent=cabinet)}
        | {e.nom for e in EntiteTutelle.objects.filter(niveau="direction-centrale", parent__niveau="ministere")}
        | {"Cabinet (hors directions)", "Hors organigramme"}
    )
    assert set(lignes) <= permis
    # La liste des agents d'une ligne nomme chacun par son rattachement exact.
    fiche = next(a for a in lignes[drh.nom]["agents"] if a["matricule"] == "ET-1")
    assert fiche["structure"] == "Sous-direction Test DRH"
    # L'état par emploi, grade et genre compte sous les mêmes structures, et ne perd personne.
    detail = etats["autres"]["detail"]
    assert {ligne["structure"] for ligne in detail} == set(lignes)
    assert sum(ligne["effectif"] for ligne in detail) == Agent.objects.count()


def test_les_responsables_se_presentent_par_direction_generale_et_cabinet_detaille(admin):
    """Le responsable d'une sous-direction ou d'un service figure sur la ligne de sa direction, avec la structure qu'il dirige ;
    celui d'une direction générale sur la ligne de cette direction générale."""
    from django.contrib.auth.models import User

    from personnel.models import EntiteTutelle, Profil

    cabinet = EntiteTutelle.objects.get(code="cabinet")
    dgpe = EntiteTutelle.objects.get(code="dgpe")
    drh = EntiteTutelle.objects.get(nom="Direction des Ressources Humaines", parent=cabinet)
    sous_direction = EntiteTutelle.objects.create(code="sd-resp-drh", nom="Sous-direction Test Responsable", pole=drh.pole, niveau="sous-direction", parent=drh)
    service = EntiteTutelle.objects.create(code="sv-resp-dgpe", nom="Service Test Responsable", pole=dgpe.pole, niveau="service", parent=dgpe)

    def responsable(matricule, structure, role):
        compte = User.objects.create_user(username=matricule, password="Sigrh-Dev-2026", first_name="Test", last_name=matricule)
        Profil.objects.create(user=compte, fonction=role, role=role, structure=structure)

    responsable("RESP-SD", sous_direction, "Sous directeur")
    responsable("RESP-SV", service, "Chef de service")
    responsable("RESP-DG", dgpe, "Directeur général")

    donnees = admin.get("/api/v1/dashboard/etats/").json()["autres"]["responsables"]
    lignes = {ligne["structure"]: ligne for ligne in donnees["structures"]}
    # Aucune sous-direction ni aucun service ne fait une ligne : leur responsable est sur la ligne de leur direction.
    assert "Sous-direction Test Responsable" not in lignes and "Service Test Responsable" not in lignes
    ligne_drh = {r["matricule"]: r for r in lignes[drh.nom]["responsables"]}
    assert ligne_drh["RESP-SD"]["structure"] == "Sous-direction Test Responsable"
    ligne_dgpe = {r["matricule"]: r for r in lignes[dgpe.nom]["responsables"]}
    assert ligne_dgpe["RESP-SV"]["structure"] == "Service Test Responsable"
    assert ligne_dgpe["RESP-DG"]["structure"] == ""  # il dirige la ligne elle-même
    # Le responsable de la structure elle-même passe avant ceux des structures qu'elle contient.
    assert lignes[dgpe.nom]["responsables"][0]["matricule"] == "RESP-DG"
    permis = (
        {e.nom for e in EntiteTutelle.objects.filter(niveau="direction-generale")}
        | {e.nom for e in EntiteTutelle.objects.filter(parent=cabinet)}
        | {e.nom for e in EntiteTutelle.objects.filter(niveau="direction-centrale", parent__niveau="ministere")}
        | {"Cabinet (hors directions)"}
    )
    assert set(lignes) <= permis
    assert donnees["structures_pourvues"] == len(donnees["structures"]) <= donnees["structures_total"]
    assert donnees["agents"] == sum(len(ligne["responsables"]) for ligne in donnees["structures"])
