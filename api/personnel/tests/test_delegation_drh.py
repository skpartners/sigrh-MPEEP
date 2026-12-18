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
