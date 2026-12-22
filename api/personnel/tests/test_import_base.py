"""Chargement de la base du personnel telle que l'administration la tient : colonnes devinées, constat, normalisation, mémoire."""

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APIClient

from personnel.import_base import analyser, charger, lire_date, separer_nom_prenoms
from personnel.models import Agent, CorrespondanceColonne
from personnel.statistiques import _xlsx

pytestmark = pytest.mark.django_db
ENTETES = ["MLE", "NOM ET PRENOMS", "GENRE", "EMPLOI", "GRADE", "STRUCTURES", "DATE DE NAISSANCE", "LIEU DE NAISSANCE", "STATUT", "PROGRAMME"]


def _classeur(*lignes, entetes=ENTETES):
    return _xlsx({"base": [entetes, *lignes]})


LIGNES = (
    ["9001A", "KONE   awa marie", "F", "ATTACHE DES FINANCES", "A3", "DAAF", "14/03/1981", "ABIDJAN", "FONCTIONNAIRE", "ADMINISTRATION GENERALE"],
    ["9002B", "ACHIEPO NEE GUEDE FLORA", "f", "attaché des finances", "NON DEFINI", "DAAF", "pas une date", "2036", "CONTRACTUEL", ""],
    ["", "SANS MATRICULE Jean", "M", "", "", "", "", "", "", ""],
    ["9001A", "DOUBLON Paul", "M", "", "", "", "", "", "", ""],
    ["9003C", "TRAORE Moussa", "?", "", "", "", "", "", "", ""],
)


@pytest.fixture
def monde():
    call_command("seed_demo")
    return None


def test_les_colonnes_sont_devinees_et_le_constat_dit_ce_qui_ne_va_pas(monde):
    a = analyser(_classeur(*LIGNES))
    champs = {c["entete"]: c["champ"] for c in a["colonnes"]}
    assert champs["MLE"] == "matricule" and champs["GENRE"] == "sexe" and champs["NOM ET PRENOMS"] == "nom_prenoms"
    assert champs["DATE DE NAISSANCE"] == "date_naissance" and champs["PROGRAMME"] == "programme"
    assert a["lignes_lues"] == 5 and a["agents_valides"] == 2 and a["lignes_ecartees"] == 3
    codes = {c["code"] for c in a["constats"]}
    assert {"matricule_manquant", "matricule_double", "sexe_invalide", "date_illisible_date_naissance", "lieu_numerique", "nom_douteux", "remplissages"} <= codes
    kone = next(p for p in a["apercu"] if p["matricule"] == "9001A")
    assert (kone["nom"], kone["prenoms"], kone["sexe"], kone["emploi"]) == ("KONE", "Awa Marie", "F", "Attaché des finances")


def test_analyser_n_ecrit_rien(monde):
    avant = Agent.objects.count(), User.objects.count()
    analyser(_classeur(*LIGNES))
    assert (Agent.objects.count(), User.objects.count()) == avant and CorrespondanceColonne.objects.count() == 0


def test_une_colonne_non_devinee_se_choisit_et_se_memorise(monde):
    entetes = ["N° AGENT", *ENTETES[1:]]
    classeur = _classeur(*[["X" + l[0]] + l[1:] for l in LIGNES[:1]], entetes=entetes)
    assert "Matricule" in analyser(classeur)["champs_manquants"]
    choix = {"N° AGENT": "matricule"}
    assert analyser(classeur, choix=choix)["champs_manquants"] == []
    charger(classeur, None, choix, User.objects.first())
    assert CorrespondanceColonne.objects.get(entete="n agent").champ == "matricule"
    # Au chargement suivant, plus rien à choisir.
    suivante = analyser(classeur)
    assert suivante["champs_manquants"] == [] and next(c for c in suivante["colonnes"] if c["entete"] == "N° AGENT")["origine"] == "memorise"


def test_le_chargement_ecarte_les_lignes_bloquantes_et_cree_les_comptes(monde):
    r = charger(_classeur(*LIGNES), None, None, User.objects.first())
    assert r["crees"] == 2 and r["ecartees"] == 3 and r["comptes_crees"] == 2
    agent = Agent.objects.get(matricule="9002B")
    assert (agent.nom, agent.nom_jeune_fille, agent.sexe, agent.type_agent) == ("ACHIEPO", "GUEDE", "F", "Contractuel")
    assert agent.date_naissance is None and agent.lieu_naissance == ""
    assert User.objects.get(username="9001A").check_password("9001A@2026")
    # Rejouer met à jour sans doublon, et une cellule vide n'efface rien.
    r2 = charger(_classeur(*LIGNES), None, None, User.objects.first())
    assert r2["crees"] == 0 and r2["mis_a_jour"] == 2 and Agent.objects.filter(matricule="9001A").count() == 1
    assert Agent.objects.get(matricule="9001A").date_naissance.isoformat() == "1981-03-14"


def test_dates_et_noms():
    assert lire_date(44927.0)[0].isoformat() == "2023-01-01"
    assert lire_date("\t15/06/2026")[0].isoformat() == "2026-06-15"
    assert lire_date("NC") == (None, "") and lire_date("hier")[1]
    assert separer_nom_prenoms("ACHIEPO NEE GUEDE GUEDEDA FLORA")[:3] == ("ACHIEPO", "GUEDEDA FLORA", "GUEDE")
    assert separer_nom_prenoms("DE LA CRUZ Jean")[0] == "DE LA"


def test_les_routes_sont_reservees_a_ceux_qui_peuvent_modifier(monde):
    api = APIClient()
    contenu = _classeur(*LIGNES)
    adresse = "/api/v1/parametres/effectif/base/analyser/"
    assert api.post(adresse, {"fichier": SimpleUploadedFile("b.xlsx", contenu)}).status_code == 401
    jeton = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {jeton}"}
    reponse = api.post(adresse, {"fichier": SimpleUploadedFile("b.xlsx", contenu)}, **auth)
    assert reponse.status_code == 200 and reponse.json()["agents_valides"] == 2 and "plans" not in reponse.json()
    assert api.post(adresse, {}, **auth).status_code == 400
