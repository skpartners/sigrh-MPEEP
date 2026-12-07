from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from personnel.models import Agent, CampagneBesoin, EntiteTutelle, FicheBesoin, Profil

pytestmark = pytest.mark.django_db


@pytest.fixture
def structures():
    """Le jeu de démonstration, plus une « DAAF » sans rattachement en double de la direction des Affaires financières du Cabinet."""
    call_command("seed_demo")
    gardee = EntiteTutelle.objects.get(code="daf")
    retiree = EntiteTutelle.objects.create(code="daaf", nom="DAAF", pole=gardee.pole, niveau="direction-centrale")
    EntiteTutelle.objects.create(code="sd-budget-test", nom="Sous-direction du Budget (test)", pole=gardee.pole, niveau="sous-direction", parent=retiree)
    for rang in range(2):
        Agent.objects.create(
            matricule=f"FUS-{rang}", nom="TEST", prenoms="Test", initiales="TT", corps="—", grade="—", echelon="—",
            structure="DAAF", direction="DAAF",
        )
    return gardee, retiree


def _fusionner(*options) -> str:
    sortie = StringIO()
    call_command("fusionner_structures", "--garder", "daf", "--retirer", "daaf", *options, stdout=sortie)
    return sortie.getvalue()


def test_l_apercu_ne_change_rien(structures):
    gardee, retiree = structures
    texte = _fusionner()
    assert "Aperçu" in texte and "structures rattachées déplacées : 1" in texte and "Agent.direction ×2" in texte
    assert EntiteTutelle.objects.filter(code="daaf").exists()
    assert EntiteTutelle.objects.get(code="sd-budget-test").parent_id == retiree.pk
    assert Agent.objects.filter(direction="DAAF").count() == 2


def test_la_fusion_deplace_les_structures_les_references_et_les_agents(structures):
    gardee, retiree = structures
    profil = Profil.objects.first()
    Profil.objects.filter(pk=profil.pk).update(structure=retiree)
    campagne = CampagneBesoin.objects.create(exercice=2027)
    fiche = FicheBesoin.objects.create(reference="FB-FUS", campagne=campagne, entite=retiree, profil="Attaché", volume=2, fonctionnaires=2, depose_le=timezone.now())

    assert "Fusion faite" in _fusionner("--appliquer")

    assert not EntiteTutelle.objects.filter(code="daaf").exists()
    assert EntiteTutelle.objects.get(code="sd-budget-test").parent_id == gardee.pk
    assert Profil.objects.get(pk=profil.pk).structure_id == gardee.pk
    fiche.refresh_from_db()
    assert fiche.entite_id == gardee.pk
    assert Agent.objects.filter(direction=gardee.nom, matricule__startswith="FUS-").count() == 2
    assert Agent.objects.filter(structure=gardee.nom, matricule__startswith="FUS-").count() == 2
    assert not Agent.objects.filter(direction="DAAF").exists()

    # Rejouée, la commande ne change plus rien.
    assert "déjà faite" in _fusionner("--appliquer")


def test_la_fusion_refuse_de_dupliquer_un_besoin(structures):
    gardee, retiree = structures
    campagne = CampagneBesoin.objects.create(exercice=2027)
    for reference, entite in (("FB-A", gardee), ("FB-B", retiree)):
        FicheBesoin.objects.create(reference=reference, campagne=campagne, entite=entite, profil="Attaché", volume=1, fonctionnaires=1, depose_le=timezone.now())
    with pytest.raises(CommandError, match="FB-B"):
        _fusionner("--appliquer")
    assert EntiteTutelle.objects.filter(code="daaf").exists()


def test_la_fusion_refuse_de_mettre_deux_soeurs_de_meme_nom_sous_la_structure_gardee(structures):
    gardee, retiree = structures
    # La structure gardée a déjà sa propre sous-direction du même nom (écrite autrement) : la fusion les mettrait côte à côte.
    EntiteTutelle.objects.create(code="sd-budget-daf", nom="Sous-direction du Budget  (TEST)", pole=gardee.pole, niveau="sous-direction", parent=gardee)
    for options in ((), ("--appliquer",)):
        with pytest.raises(CommandError, match=r"sd-budget-test.*sd-budget-daf|en double"):
            _fusionner(*options)
    # Rien n'a bougé : les deux sous-directions restent chacune sous leur direction.
    assert EntiteTutelle.objects.get(code="sd-budget-test").parent_id == retiree.pk
    assert EntiteTutelle.objects.get(code="sd-budget-daf").parent_id == gardee.pk
    assert EntiteTutelle.objects.filter(code="daaf").exists()
    # Une fois les deux sous-directions fusionnées, la fusion de la direction passe.
    call_command("fusionner_structures", "--garder", "sd-budget-daf", "--retirer", "sd-budget-test", "--appliquer", stdout=StringIO())
    assert "Fusion faite" in _fusionner("--appliquer")
    assert not EntiteTutelle.objects.filter(code="daaf").exists()


def test_meme_nom_refuse_deux_structures_de_noms_differents(structures):
    with pytest.raises(CommandError, match="pas le même nom"):
        _fusionner("--meme-nom", "--appliquer")
    assert EntiteTutelle.objects.filter(code="daaf").exists()


def test_meme_nom_fusionne_un_doublon_d_orthographe(structures):
    gardee, _retiree = structures
    # Le nom s'enregistre corrigé : « Financieres » devient « Financières », le même nom que la structure gardée.
    jumelle = EntiteTutelle.objects.create(code="daf-faute", nom="Direction des Affaires Financieres", pole=gardee.pole, niveau="direction-centrale", parent=gardee.parent)
    assert jumelle.nom == gardee.nom
    sortie = StringIO()
    call_command("fusionner_structures", "--garder", "daf", "--retirer", "daf-faute", "--meme-nom", "--appliquer", stdout=sortie)
    assert "Fusion faite" in sortie.getvalue()
    assert not EntiteTutelle.objects.filter(code="daf-faute").exists()


def test_la_fusion_refuse_les_codes_inutilisables(structures):
    with pytest.raises(CommandError, match="identiques"):
        call_command("fusionner_structures", "--garder", "daf", "--retirer", "daf")
    with pytest.raises(CommandError, match="Aucune structure de code « inconnue »"):
        call_command("fusionner_structures", "--garder", "inconnue", "--retirer", "daaf")
    with pytest.raises(CommandError, match="contenue"):
        call_command("fusionner_structures", "--garder", "sd-budget-test", "--retirer", "daaf")
