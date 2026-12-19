"""Sans DRH nommé, le visa RH d'un congé revient aux comptes à qui le DAAF a délégué le rôle ; avec un DRH, il revient au DRH."""

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command

from personnel.demande_acte import comptes_visa_rh
from personnel.models import Profil
from personnel.planification import _titulaires_drh


@pytest.mark.django_db
def test_visa_rh_selon_la_presence_du_drh():
    call_command("seed_demo")
    interimaire = User.objects.create_user("INTERIM-DRH", password="Sigrh-Dev-2026")
    Profil.objects.create(user=interimaire, fonction="Directeur", role="Directeur", interim_drh=True)
    delegue = User.objects.get(username="411904C")
    Profil.objects.filter(user=delegue).update(delegue_drh=True, superieur=interimaire)

    # Un DRH est nommé : lui seul vise, la délégation reste sans effet.
    titulaires = {compte.id for compte in _titulaires_drh()}
    assert titulaires
    assert {compte.id for compte in comptes_visa_rh()} == titulaires

    # Plus de DRH : le compte désigné par le DAAF donne le visa, aucun nom de structure n'y entre.
    Profil.objects.filter(user__in=_titulaires_drh()).update(role="Agent", structure=None)
    assert [compte.username for compte in comptes_visa_rh()] == ["411904C"]

    # Sans délégation, l'intérimaire a gardé le rôle : lui seul vise.
    Profil.objects.filter(user=delegue).update(delegue_drh=False)
    assert [compte.username for compte in comptes_visa_rh()] == ["INTERIM-DRH"]

    # Une délégation donnée sous un autre supérieur que l'intérimaire ne vaut pas.
    Profil.objects.filter(user=delegue).update(delegue_drh=True, superieur=None)
    assert [compte.username for compte in comptes_visa_rh()] == ["INTERIM-DRH"]

    # Sans intérimaire désigné, rien n'est déduit : personne ne vise.
    Profil.objects.filter(user=interimaire).update(interim_drh=False)
    assert comptes_visa_rh() == []


@pytest.mark.django_db
def test_secretaire_du_delegue_tient_le_secretariat_rh():
    from personnel.acte_conge import RH, acteurs_de, comptes_de

    call_command("seed_demo")
    Profil.objects.filter(user__in=_titulaires_drh()).update(role="Agent")  # pas de DRH nommé : la délégation joue
    interimaire = User.objects.create_user("INTERIM-DRH", password="Sigrh-Dev-2026")
    Profil.objects.create(user=interimaire, fonction="Directeur", role="Directeur", interim_drh=True)
    delegue = User.objects.get(username="411904C")
    Profil.objects.filter(user=delegue).update(delegue_drh=True, superieur=interimaire)
    compte = User.objects.create_user("SEC-SD", password="Sigrh-Dev-2026")
    Profil.objects.create(user=compte, fonction="Secrétaire", role="Secrétaire", superieur=delegue)
    autre = User.objects.create_user("SEC-AUTRE", password="Sigrh-Dev-2026")
    Profil.objects.create(user=autre, fonction="Secrétaire", role="Secrétaire")

    assert RH in acteurs_de(User.objects.get(pk=compte.pk))
    assert compte.pk in {c.pk for c in comptes_de(RH)}
    assert acteurs_de(User.objects.get(pk=autre.pk)) == set()


@pytest.mark.django_db
def test_sans_delegation_les_secretaires_du_daaf_jouent_les_deux_roles():
    from personnel.acte_conge import RH, SIGNATAIRE, acteurs_de
    call_command("seed_demo")
    Profil.objects.filter(user__in=_titulaires_drh()).update(role="Agent")
    daaf = User.objects.create_user("DAAF-1", password="Sigrh-Dev-2026")
    Profil.objects.create(user=daaf, fonction="Directeur des Affaires Administratives et Financières", role="Directeur", interim_drh=True)
    secretaire = User.objects.create_user("SEC-DAAF", password="Sigrh-Dev-2026")
    Profil.objects.create(user=secretaire, fonction="Secrétaire", role="Secrétaire", superieur=daaf)

    assert [compte.username for compte in comptes_visa_rh()] == ["DAAF-1"]
    assert acteurs_de(User.objects.get(pk=secretaire.pk)) == {RH, SIGNATAIRE}


@pytest.mark.django_db
def test_un_seul_compte_tient_la_delegation(client):
    from rest_framework.test import APIClient

    call_command("seed_demo")
    api = APIClient()
    reponse = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json")
    entete = {"HTTP_AUTHORIZATION": f"Token {reponse.json()['token']}"}
    Profil.objects.filter(user__username="411904C").update(delegue_drh=True)
    charge = api.get("/api/v1/utilisateurs/", **entete).json()
    compte = next(item for item in charge["utilisateurs"] if item["matricule"] == "318490K")
    donnees = {**compte, "delegue_drh": True}
    refus = api.patch("/api/v1/utilisateurs/318490K/", donnees, format="json", **entete)
    assert refus.status_code == 400 and "tient déjà le rôle" in refus.json()["detail"]

@pytest.mark.django_db
def test_le_calendrier_suit_le_nouveau_n_plus_un_de_l_agent():
    """Si le supérieur de l'agent change après le dépôt, le calendrier attend le nouveau N+1, pas l'ancien."""
    from rest_framework.test import APIClient

    from personnel.models import Notification, PlanConge, Profil

    call_command("seed_demo")
    api = APIClient()
    url = "/api/v1/conges/planification/"
    ancien, nouveau, agent = User.objects.get(username="349812K"), User.objects.get(username="318490K"), User.objects.get(username="394812H")
    Profil.objects.filter(user=agent).update(superieur=ancien)
    plan = PlanConge.objects.create(exercice=2026, agent=agent, debut="2026-07-06", fin="2026-08-04", palier="hierarchie", chez=ancien)

    Profil.objects.filter(user=agent).update(superieur=nouveau)
    connexion = api.post("/api/v1/auth/login/", {"matricule": "318490K", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    vue = api.get(f"{url}?exercice=2026", HTTP_AUTHORIZATION=f"Token {connexion}")
    assert vue.status_code == 200
    plan.refresh_from_db()
    assert plan.chez == nouveau and plan.palier == "hierarchie"
    assert Notification.objects.filter(destinataire=nouveau, titre="Calendrier de congés à valider").exists()

@pytest.mark.django_db
def test_la_demande_de_conge_en_cours_suit_le_nouveau_n_plus_un():
    """Le visa N+1 encore en attente passe au supérieur actuel de l'agent."""
    from personnel.demande_acte import etape_courante, matricule_n1, realigner_n1
    from personnel.models import Demande, VisaDemande

    call_command("seed_demo")
    ancien, nouveau, agent = User.objects.get(username="349812K"), User.objects.get(username="318490K"), User.objects.get(username="394812H")
    demande = Demande.objects.filter(agent__matricule=agent.username).first()
    if demande is None:
        pytest.skip("pas de demande type dans le jeu de démonstration")
    demande.visas.all().delete()
    VisaDemande.objects.create(demande=demande, ordre=2, instance="Supérieur hiérarchique", titulaire="Ancien", reference=f"n1:{ancien.username}", avis="En attente")
    Profil.objects.filter(user=agent).update(superieur=nouveau)
    realigner_n1()
    assert matricule_n1(etape_courante(demande)) == nouveau.username

@pytest.mark.django_db
def test_le_delegue_rh_qui_demande_un_conge_a_son_visa_rh_donne_par_le_daaf():
    """Le sous-directeur du personnel ne vise pas sa propre demande : le DAAF, son N+1, donne le visa RH avec le sien."""
    from rest_framework.test import APIClient

    from personnel.demande_acte import comptes_visa_rh_pour
    from personnel.models import Agent, Demande

    call_command("seed_demo")
    interimaire = User.objects.create_user("INTERIM-DRH", password="Sigrh-Dev-2026")
    Profil.objects.create(user=interimaire, fonction="Directeur", role="Directeur", interim_drh=True)
    Profil.objects.filter(user__username="411904C").update(delegue_drh=True, superieur=interimaire)
    Profil.objects.filter(user__in=_titulaires_drh()).exclude(user=interimaire).update(role="Agent", structure=None)
    Agent.objects.filter(matricule="411904C").update(conges_acquis=30, conges_consommes=0)
    assert [c.username for c in comptes_visa_rh_pour("411904C")] == ["INTERIM-DRH"]

    api = APIClient()

    def jeton(matricule):
        token = api.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
        return {"HTTP_AUTHORIZATION": f"Token {token}"}

    depot = api.post(
        "/api/v1/agents/411904C/conges/demande/",
        {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-12-14", "fin": "2026-12-18"},
        format="json", **jeton("411904C"),
    )
    assert depot.status_code == 201, depot.content
    demande = Demande.objects.filter(agent__matricule="411904C", categorie="conge").latest("id")
    daaf = jeton("INTERIM-DRH")
    assert any(ligne["reference"] == demande.reference for ligne in api.get("/api/v1/demandes-actes/", **daaf).json()["a_traiter"])
    visa = api.post(f"/api/v1/demandes-actes/{demande.reference}/decision/", {"sens": "valider"}, format="json", **daaf)
    assert visa.status_code == 200, visa.content
    avis = list(demande.visas.order_by("ordre").values_list("instance", "avis"))
    assert ("Supérieur hiérarchique", "Favorable") in avis
    assert [a for i, a in avis if i.startswith("Visa RH")] == ["Favorable"]
    # La demande n'attend plus aucun visa : elle passe au parcours de l'acte.
    demande.refresh_from_db()
    assert not demande.etape.startswith("Étape") or "Visa RH" not in demande.etape