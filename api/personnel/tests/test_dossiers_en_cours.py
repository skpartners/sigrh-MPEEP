"""Dossiers en cours et imputation : enregistrement, chaîne d'imputations, statuts, relances et visibilité."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from personnel.models import Agent, DossierEnCours, EntiteTutelle, ImputationDossier, Notification, PoleMinisteriel, Profil

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_isolee(settings, tmp_path):
    """Les pièces jointes de ces tests vont dans un dossier jetable, pas dans le dossier média du projet."""
    settings.MEDIA_ROOT = tmp_path

RACINE = "/api/v1/dossiers/"


def _compte(matricule: str, role: str) -> User:
    user = User.objects.create_user(username=matricule, password="x", first_name=matricule, last_name="Test")
    Profil.objects.create(user=user, fonction=role, role=role)
    Agent.objects.create(matricule=matricule, nom=f"Nom{matricule}", prenoms="Prénom", initiales="NP", corps="Corps", grade="B1", echelon="1", structure="Cabinet", fonction=role)
    return user


def _rattacher(user: User, **champs) -> None:
    """Pose le supérieur ou la structure sur le profil que le compte porte déjà (le client de test réutilise cette instance)."""
    for cle, valeur in champs.items():
        setattr(user.profil, cle, valeur)
    user.profil.save()


def _client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def monde():
    """Le directeur encadre sa secrétaire et l'agent A, qui encadre l'agent B. L'étranger ne relève de personne."""
    comptes = {
        "secretaire": _compte("SEC-D", "Secrétaire"),
        "drh": _compte("DRH-D", "DRH"),
        "directeur": _compte("DIR-D", "Directeur"),
        "agent_a": _compte("AGA-D", "Agent"),
        "agent_b": _compte("AGB-D", "Agent"),
        "etranger": _compte("ET-D", "Agent"),
    }
    for cle, superieur in (("secretaire", "directeur"), ("agent_a", "directeur"), ("agent_b", "agent_a")):
        _rattacher(comptes[cle], superieur=comptes[superieur])
    return comptes


def _enregistrer(monde, **plus) -> dict:
    corps = {
        "objet": "Demande de communiqué sur la procédure disciplinaire", "provenance": "Direction générale partenaire", "traitement": "Préparer la réponse",
        "delai": (timezone.localdate() + timedelta(days=5)).isoformat(), "impute_a": ["AGA-D"], "instruction": "À traiter en priorité.", "impute_par": "DIR-D",
        "responsable_suivi": "DIR-D", **plus,
    }
    reponse = _client(monde["secretaire"]).post(RACINE, corps, format="multipart")
    assert reponse.status_code == 201, reponse.content
    return reponse.json()


def test_la_secretaire_enregistre_le_dossier_et_l_impute_pour_le_compte_du_directeur(monde):
    dossier = _enregistrer(monde, fichier=SimpleUploadedFile("courrier.pdf", b"%PDF-1.4 x", content_type="application/pdf"))
    assert dossier["reference"].startswith("DOS-") and dossier["statut"] == "en_attente" and dossier["piece_nom"] == "courrier.pdf"
    imputation = dossier["imputations"][0]
    assert imputation["de"]["matricule"] == "DIR-D" and imputation["a"]["matricule"] == "AGA-D"
    assert imputation["saisie_par"]["matricule"] == "SEC-D"  # la trace garde qui a saisi pour le compte du directeur
    assert imputation["instruction"] == "À traiter en priorité."
    # L'agent est prévenu, le responsable du suivi aussi.
    assert Notification.objects.filter(destinataire__username="AGA-D", titre="Un dossier vous est imputé", lien=f"/app/mon-espace/dossiers?dossier={dossier['id']}").exists()
    assert Notification.objects.filter(destinataire__username="DIR-D", titre="Dossier : vous êtes désigné").exists()

    agent = _client(monde["agent_a"])
    liste = agent.get(RACINE).json()
    assert liste["peut_enregistrer"] is False
    ligne = liste["dossiers"][0]
    assert ligne["a_traiter_par_moi"] is True and "impute_a_moi" in ligne["roles"] and ligne["jours_restants"] == 5
    assert agent.get(f"{RACINE}{dossier['id']}/piece/").status_code == 200  # il peut télécharger le dossier imputé
    # Un simple agent n'enregistre pas de dossier.
    assert agent.post(RACINE, {"objet": "Mon dossier"}, format="json").status_code == 403


def test_un_dossier_n_est_visible_que_de_ceux_qui_y_participent(monde):
    dossier = _enregistrer(monde)
    for participant in ("secretaire", "directeur", "agent_a", "drh"):
        assert [item["id"] for item in _client(monde[participant]).get(RACINE).json()["dossiers"]] == [dossier["id"]]
    for tiers in ("agent_b", "etranger"):
        assert _client(monde[tiers]).get(RACINE).json()["dossiers"] == []
        assert _client(monde[tiers]).get(f"{RACINE}{dossier['id']}/").status_code == 404
        assert _client(monde[tiers]).get(f"{RACINE}{dossier['id']}/piece/").status_code == 404


def test_imputation_en_chaine_avec_instruction_et_decompte(monde):
    dossier = _enregistrer(monde)
    agent = _client(monde["agent_a"])
    # Ouvrir le dossier pose la date de vue et éteint la notification.
    assert agent.get(f"{RACINE}{dossier['id']}/").json()["imputations"][0]["vue_le"]
    assert Notification.objects.get(destinataire=monde["agent_a"], titre="Un dossier vous est imputé").lue is True

    # L'agent impute à son tour à un autre : la chaîne se prolonge, chacun voit l'état.
    suite = agent.post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["AGB-D"], "instruction": "Rassemble les pièces."}, format="json")
    assert suite.status_code == 201
    chaine = [(item["de"]["matricule"], item["a"]["matricule"]) for item in suite.json()["imputations"]]
    assert chaine == [("DIR-D", "AGA-D"), ("AGA-D", "AGB-D")]
    assert _client(monde["agent_b"]).get(RACINE).json()["dossiers"][0]["id"] == dossier["id"]
    assert agent.post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["AGB-D"]}, format="json").status_code == 409  # déjà en cours chez lui
    assert agent.post(f"{RACINE}{dossier['id']}/imputer/", {"a": []}, format="json").status_code == 400

    # Le décompte part de l'imputation : on vieillit une imputation pour le vérifier.
    ImputationDossier.objects.filter(a_user=monde["agent_b"]).update(imputee_le=timezone.now() - timedelta(days=4))
    imputations = _client(monde["agent_b"]).get(f"{RACINE}{dossier['id']}/").json()["imputations"]
    assert next(item for item in imputations if item["a"]["matricule"] == "AGB-D")["jours"] == 4


def test_statuts_provisoire_definitif_et_nouveau_depart(monde):
    dossier = _enregistrer(monde)
    url = f"{RACINE}{dossier['id']}/statut/"
    agent, directeur = _client(monde["agent_a"]), _client(monde["directeur"])

    assert agent.post(url, {"statut": "en_cours"}, format="json").json()["statut"] == "en_cours"
    # Traité provisoirement : la suite attendue est obligatoire, le dossier n'est pas bouclé.
    assert agent.post(url, {"statut": "traite_provisoire"}, format="json").status_code == 400
    provisoire = agent.post(url, {"statut": "traite_provisoire", "texte": "Attente de l'avis de la DGP."}, format="json")
    assert provisoire.status_code == 200 and provisoire.json()["statut_libelle"] == "Traité, suite attendue"
    assert provisoire.json()["droits"]["imputer"] is True
    # Le définitif revient à ceux qui suivent, ont imputé ou ont enregistré : pas à l'agent qui exécute.
    assert agent.post(url, {"statut": "traite"}, format="json").status_code == 403
    definitif = directeur.post(url, {"statut": "traite", "texte": "Réponse envoyée."}, format="json")
    assert definitif.json()["statut"] == "traite" and definitif.json()["droits"]["imputer"] is False
    assert all(item["terminee_le"] for item in definitif.json()["imputations"])
    assert DossierEnCours.objects.get(pk=dossier["id"]).traite_le is not None
    assert agent.post(f"{RACINE}{dossier['id']}/avancement/", {"texte": "Encore une note"}, format="json").status_code == 409

    # Rouvrir : nouveau départ, le décompte repart ; l'agent d'exécution ne le rouvre pas.
    assert agent.post(url, {"statut": "en_cours"}, format="json").status_code == 403
    rouvert = directeur.post(url, {"statut": "en_cours"}, format="json")
    assert rouvert.status_code == 200 and rouvert.json()["cycle"] == 2 and rouvert.json()["statut"] == "en_cours" and rouvert.json()["jours_ouvert"] == 0
    natures = [ligne["nature"] for ligne in rouvert.json()["journal"]]
    assert natures[0] == "enregistrement" and natures.count("statut") >= 4


def test_relance_prochaine_echeance_et_retard(monde):
    dossier = _enregistrer(monde, delai=(timezone.localdate() - timedelta(days=2)).isoformat())
    ligne = _client(monde["directeur"]).get(RACINE).json()["dossiers"][0]
    assert ligne["en_retard"] is True and ligne["jours_restants"] == -2

    Notification.objects.all().delete()
    relance = _client(monde["directeur"]).post(
        f"{RACINE}{dossier['id']}/relancer/", {"texte": "Où en êtes-vous ?", "prochaine_relance": (timezone.localdate() - timedelta(days=1)).isoformat()}, format="json",
    )
    assert relance.status_code == 200 and relance.json()["prevenus"] == 1 and relance.json()["a_relancer"] is True
    assert Notification.objects.filter(destinataire=monde["agent_a"], titre="Relance : dossier à traiter", urgente=True).exists()
    assert relance.json()["journal"][-1]["nature"] == "relance"
    # L'agent qui exécute ne relance pas, et ne relance personne s'il n'y a personne.
    assert _client(monde["agent_a"]).post(f"{RACINE}{dossier['id']}/relancer/", {}, format="json").status_code == 403
    sans_imputation = _client(monde["secretaire"]).post(RACINE, {"objet": "Courrier non imputé"}, format="multipart").json()
    assert _client(monde["secretaire"]).post(f"{RACINE}{sans_imputation['id']}/relancer/", {}, format="json").status_code == 400


def test_terminer_sa_part_et_avancement(monde):
    dossier = _enregistrer(monde, cloture_auto=False)  # la clôture automatique a son propre test
    agent = _client(monde["agent_a"])
    note = agent.post(f"{RACINE}{dossier['id']}/avancement/", {"texte": "Dossier lu, je rédige."}, format="json")
    assert note.status_code == 200 and note.json()["statut"] == "en_cours"  # la première note vaut prise en charge
    assert agent.post(f"{RACINE}{dossier['id']}/avancement/", {"texte": ""}, format="json").status_code == 400

    imputation = note.json()["imputations"][0]
    assert _client(monde["directeur"]).post(f"{RACINE}imputations/{imputation['id']}/terminer/", {}, format="json").status_code == 404  # pas la sienne
    fini = agent.post(f"{RACINE}imputations/{imputation['id']}/terminer/", {"texte": "Projet de réponse rédigé."}, format="json")
    assert fini.status_code == 200 and fini.json()["imputations"][0]["terminee_le"] and fini.json()["a_traiter_par_moi"] is False
    assert agent.post(f"{RACINE}imputations/{imputation['id']}/terminer/", {}, format="json").status_code == 409
    assert Notification.objects.filter(destinataire=monde["directeur"], titre="Dossier : une part est terminée").exists()


def test_compteur_de_la_boussole(monde):
    _enregistrer(monde)
    _enregistrer(monde, objet="Second dossier", delai=(timezone.localdate() - timedelta(days=1)).isoformat())
    assert _client(monde["agent_a"]).get(f"{RACINE}compteur/").json() == {"ouverts": 2, "a_traiter": 2, "en_retard": 1, "a_relancer": 0}
    assert _client(monde["etranger"]).get(f"{RACINE}compteur/").json()["ouverts"] == 0

    from personnel.dossiers_en_cours import compter
    from personnel.tableau_de_bord import kpis

    etats = {
        "effectifs": {"total": 0, "fonctionnaires": 0, "contractuels": 0, "femmes": 0, "hommes": 0},
        "absences": {"a_decider": 0, "conges": {"a_instruire": 0}},
        "formation": {"agents_en_cours": 0, "sessions_ouvertes": 0, "inscrits": 0, "agents_formes": 0},
    }
    libelles = [item["libelle"] for item in kpis(2026, etats, True, compter(monde["agent_a"]))]
    assert "Dossiers en cours" in libelles
    assert "Dossiers en cours" not in [item["libelle"] for item in kpis(2026, etats, True, compter(monde["etranger"]))]


def _matricules(personnes: list[dict]) -> list[str]:
    return sorted(item["matricule"] for item in personnes)


def test_on_ne_voit_que_ses_collaborateurs_pour_imputer(monde):
    # Le directeur voit ceux qui relèvent de lui, directement ou non ; ni lui-même ni un étranger à sa chaîne.
    liste = _client(monde["directeur"]).get(f"{RACINE}destinataires/").json()
    assert _matricules(liste["collaborateurs"]) == ["AGA-D", "AGB-D", "SEC-D"] and liste["services"] == []
    # L'agent A n'a qu'un collaborateur ; un agent sans équipe n'a personne à qui imputer.
    assert _matricules(_client(monde["agent_a"]).get(f"{RACINE}destinataires/").json()["collaborateurs"]) == ["AGB-D"]
    assert _client(monde["etranger"]).get(f"{RACINE}destinataires/").json()["collaborateurs"] == []

    # La secrétaire saisit pour le compte du directeur : elle voit son périmètre à lui, pas le sien.
    secretaire = _client(monde["secretaire"])
    assert _matricules(secretaire.get(f"{RACINE}destinataires/?de=DIR-D").json()["collaborateurs"]) == ["AGA-D", "AGB-D", "SEC-D"]
    assert secretaire.get(f"{RACINE}destinataires/").json()["collaborateurs"] == []
    # Elle ne saisit pas au nom d'un de ses collègues, ni d'un étranger.
    assert secretaire.get(f"{RACINE}destinataires/?de=AGA-D").status_code == 403
    assert secretaire.get(f"{RACINE}destinataires/?de=ET-D").status_code == 403
    # Au nom de qui peut-elle imputer, en plus de son propre nom ? De ses supérieurs.
    assert _matricules(secretaire.get(f"{RACINE}destinataires/?usage=de").json()["collaborateurs"]) == ["DIR-D"]
    # Les responsables possibles d'un dossier : le décideur, celui qui enregistre et leurs collaborateurs.
    assert _matricules(secretaire.get(f"{RACINE}destinataires/?usage=responsable&de=DIR-D").json()["collaborateurs"]) == ["AGA-D", "AGB-D", "DIR-D", "SEC-D"]
    # On ne désigne pas un responsable au nom de n'importe qui : à défaut, c'est dans son propre périmètre.
    assert _matricules(secretaire.get(f"{RACINE}destinataires/?usage=responsable&de=ET-D").json()["collaborateurs"]) == ["SEC-D"]


def test_une_imputation_hors_du_perimetre_est_refusee(monde):
    secretaire = _client(monde["secretaire"])
    corps = {"objet": "Courrier hors périmètre", "impute_par": "DIR-D", "impute_a": ["ET-D"]}
    refus = secretaire.post(RACINE, corps, format="multipart")
    assert refus.status_code == 400 and "ne fait pas partie de vos collaborateurs" in refus.json()["detail"]
    assert DossierEnCours.objects.count() == 0
    # Imputer au nom de quelqu'un dont on n'est pas le collaborateur est refusé aussi.
    assert secretaire.post(RACINE, {**corps, "impute_par": "AGA-D", "impute_a": ["AGB-D"]}, format="multipart").status_code == 403
    # Le responsable du suivi ou de l'exécution se choisit dans le même périmètre.
    assert secretaire.post(RACINE, {"objet": "X", "impute_par": "DIR-D", "responsable_suivi": "ET-D"}, format="multipart").status_code == 400
    assert secretaire.post(RACINE, {"objet": "X", "impute_par": "DIR-D", "responsable_execution": "ET-D"}, format="multipart").status_code == 400

    # Une fois le dossier enregistré, chacun n'impute qu'à ses propres collaborateurs.
    dossier = _enregistrer(monde)
    agent = _client(monde["agent_a"])
    refus = agent.post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["ET-D"]}, format="json")
    assert refus.status_code == 400 and not ImputationDossier.objects.filter(a_user__username="ET-D").exists()
    assert agent.post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["DIR-D"]}, format="json").status_code == 400  # pas vers le haut non plus
    # Même refus lors de la modification du responsable.
    assert _client(monde["secretaire"]).patch(f"{RACINE}{dossier['id']}/", {"responsable_execution": "ET-D"}, format="json").status_code == 400


def test_imputer_a_un_service_confie_le_dossier_a_son_responsable(monde):
    pole = PoleMinisteriel.objects.create(code="pole-dossiers", nom="Pôle")
    direction = EntiteTutelle.objects.create(code="dir-dossiers", nom="Direction des dossiers", pole=pole, niveau="direction-centrale")
    sous_direction = EntiteTutelle.objects.create(code="sd-dossiers", nom="Sous-direction des études", pole=pole, niveau="sous-direction", parent=direction)
    autre = EntiteTutelle.objects.create(code="dir-autre", nom="Autre direction", pole=pole, niveau="direction-centrale")
    chef, chef_autre = _compte("CHEF-D", "Chef de service"), _compte("CHEF-AUTRE", "Chef de service")
    _rattacher(monde["directeur"], structure=direction)
    _rattacher(chef, structure=sous_direction)
    _rattacher(chef_autre, structure=autre)

    services = _client(monde["directeur"]).get(f"{RACINE}destinataires/").json()["services"]
    assert [(item["nom"], _matricules(item["responsables"])) for item in services] == [(sous_direction.nom, ["CHEF-D"])]
    assert _client(monde["etranger"]).get(f"{RACINE}destinataires/").json()["services"] == []

    secretaire = _client(monde["secretaire"])
    dossier = secretaire.post(RACINE, {"objet": "Dossier pour un service", "impute_par": "DIR-D", "impute_services": [sous_direction.id], "instruction": "Pour étude."}, format="multipart")
    assert dossier.status_code == 201, dossier.content
    part = dossier.json()["imputations"][0]
    assert part["a"]["matricule"] == "CHEF-D" and part["a_service"] == sous_direction.nom
    assert f"service {sous_direction.nom}" in dossier.json()["journal"][-1]["texte"]
    assert Notification.objects.filter(destinataire=chef, titre="Un dossier vous est imputé").exists()

    # Un service d'une autre direction, ou inexistant, est refusé ; un service s'ajoute aussi après coup.
    assert secretaire.post(RACINE, {"objet": "X", "impute_par": "DIR-D", "impute_services": [autre.id]}, format="multipart").status_code == 400
    assert secretaire.post(RACINE, {"objet": "X", "impute_par": "DIR-D", "impute_services": ["abc"]}, format="multipart").status_code == 400
    deuxieme = _enregistrer(monde, objet="Deuxième dossier", impute_a=["AGA-D"])
    ajout = secretaire.post(f"{RACINE}{deuxieme['id']}/imputer/", {"services": [sous_direction.id], "impute_par": "DIR-D"}, format="json")
    assert ajout.status_code == 201 and ajout.json()["imputations"][-1]["a"]["matricule"] == "CHEF-D"


def test_les_cases_du_bordereau_et_les_references_du_courrier(monde):
    dossier = _enregistrer(
        monde, reference_courrier="N° 2026/0456/DGPE", date_courrier="2026-11-25", instructions_cochees=["etude", "urgence", "inconnue"], instruction="À traiter avant jeudi.",
    )
    assert dossier["reference_courrier"] == "N° 2026/0456/DGPE" and dossier["date_courrier"] == "2026-11-25"
    # Les cases reconnues sont gardées dans l'ordre du bordereau ; les clés inconnues sont ignorées.
    assert dossier["imputations"][0]["instructions_cochees"] == ["urgence", "etude"]
    assert "Urgence signalée, Étude" in dossier["journal"][-1]["texte"]
    # Le bordereau, tel que l'écran le montre : cases cochées, collaborateurs désignés, observations de celui qui impute.
    fiche = dossier["fiche"]
    assert fiche["instructions"][0][0] == {"cle": "urgence", "libelle": "Urgence signalée", "coche": True}
    assert [case["cle"] for colonne in fiche["instructions"] for case in colonne if case["coche"]] == ["urgence", "etude"]
    assert [personne["nom"] for personne in fiche["collaborateurs"]] == ["NOMAGA-D Prénom"] and fiche["observations"] == "À traiter avant jeudi."
    assert fiche["decideur"] == "NOMDIR-D Prénom" and fiche["services"] == []
    assert _client(monde["secretaire"]).post(RACINE, {"objet": "X", "date_courrier": "25/11/2026"}, format="multipart").status_code == 400
    # Les références se corrigent après coup, avec la trace.
    corrige = _client(monde["secretaire"]).patch(f"{RACINE}{dossier['id']}/", {"reference_courrier": "N° 2026/0457/DGPE", "date_courrier": "2026-11-26"}, format="json").json()
    assert corrige["reference_courrier"] == "N° 2026/0457/DGPE" and "Référence du courrier" in corrige["journal"][-1]["texte"] and "Date du courrier" in corrige["journal"][-1]["texte"]
    # La liste des cases du bordereau est donnée à l'écran : quatre colonnes de trois.
    colonnes = _client(monde["secretaire"]).get(RACINE).json()["instructions"]
    assert [len(colonne) for colonne in colonnes] == [3, 3, 3, 3] and colonnes[0][0] == {"cle": "urgence", "libelle": "Urgence signalée"}


def test_le_bordereau_d_imputation_en_pdf(monde):
    from personnel.dossiers_fiche import construire
    from personnel.dossiers_en_cours import _Fiches

    pole = PoleMinisteriel.objects.create(code="pole-fiche", nom="Pôle")
    direction = EntiteTutelle.objects.create(code="dir-fiche", nom="Direction de la fiche", pole=pole, niveau="direction-centrale")
    sous_direction = EntiteTutelle.objects.create(code="sd-fiche", nom="Sous-direction du bordereau", pole=pole, niveau="sous-direction", parent=direction)
    chef = _compte("CHEF-F", "Chef de service")
    _rattacher(monde["directeur"], structure=direction)
    _rattacher(chef, structure=sous_direction)

    secretaire = _client(monde["secretaire"])
    dossier = secretaire.post(
        RACINE,
        {
            "objet": "Demande de communiqué", "provenance": "Direction générale partenaire", "reference_courrier": "N° 2026/0456", "date_courrier": "2026-11-25",
            "impute_par": "DIR-D", "impute_a": ["AGA-D"], "impute_services": [sous_direction.id], "instructions_cochees": ["etude", "reponse"], "instruction": "À traiter avant jeudi.",
            "fichier": SimpleUploadedFile("courrier.pdf", b"%PDF-1.4 x", content_type="application/pdf"),
        },
        format="multipart",
    ).json()
    _client(monde["agent_a"]).post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["AGB-D"], "instruction": "Rassemble les pièces."}, format="json")

    reponse = secretaire.get(f"{RACINE}{dossier['id']}/fiche/")
    assert reponse.status_code == 200 and reponse["Content-Type"] == "application/pdf"
    assert f"bordereau-{dossier['reference']}.pdf" in reponse["Content-Disposition"] and reponse.content.startswith(b"%PDF") and len(reponse.content) > 4000
    # Les libellés d'imprimerie sont dans le PDF (le stylo bleu, lui, est une police manuscrite incorporée).
    assert b"BORDEREAU D" in reponse.content and b"INSTRUCTIONS" in reponse.content and b"Observations" in reponse.content
    # Visible de ceux qui participent seulement, comme le dossier.
    assert _client(monde["agent_b"]).get(f"{RACINE}{dossier['id']}/fiche/").status_code == 200
    assert _client(monde["etranger"]).get(f"{RACINE}{dossier['id']}/fiche/").status_code == 404

    # Un dossier sans imputation ni courrier joint se met en page aussi.
    vide = secretaire.post(RACINE, {"objet": "Courrier non imputé"}, format="multipart").json()
    assert secretaire.get(f"{RACINE}{vide['id']}/fiche/").content.startswith(b"%PDF")
    assert construire(DossierEnCours.objects.get(pk=dossier["id"]), _Fiches()).startswith(b"%PDF")


def test_un_courrier_est_un_courrier_par_defaut(monde):
    dossier = _enregistrer(monde)
    assert dossier["nature"] == "courrier" and dossier["nature_libelle"] == "Courrier"
    assert _client(monde["secretaire"]).post(RACINE, {"objet": "X", "nature": "autre"}, format="json").status_code == 400


def test_qui_encadre_quelqu_un_confie_une_tache_sans_courrier(monde):
    # L'agent A encadre l'agent B : il ne peut pas enregistrer de courrier, mais il peut confier une tâche.
    chef = _client(monde["agent_a"])
    liste = chef.get(RACINE).json()
    assert liste["peut_enregistrer"] is False and liste["peut_confier_tache"] is True
    assert chef.post(RACINE, {"objet": "Courrier", "nature": "courrier"}, format="json").status_code == 403

    reponse = chef.post(
        RACINE,
        {
            "nature": "tache", "objet": "Mettre à jour le tableau des congés", "traitement": "Reprendre les congés de novembre", "delai": (timezone.localdate() + timedelta(days=3)).isoformat(),
            "impute_a": ["AGB-D"], "instructions_cochees": ["necessaire"], "instruction": "Pour jeudi.",
            # Sans objet pour une tâche : ces champs de courrier sont ignorés.
            "provenance": "Quelqu'un", "reference_courrier": "N° 1", "date_courrier": "2026-11-25", "recu_le": "2026-01-02",
        },
        format="json",
    )
    assert reponse.status_code == 201, reponse.content
    tache = reponse.json()
    assert tache["nature"] == "tache" and tache["nature_libelle"] == "Tâche"
    assert tache["provenance"] == "" and tache["reference_courrier"] == "" and tache["date_courrier"] is None
    assert tache["recu_le"] == timezone.localdate().isoformat() and tache["enregistre_par"]["matricule"] == "AGA-D"
    imputation = tache["imputations"][0]
    assert imputation["de"]["matricule"] == "AGA-D" and imputation["a"]["matricule"] == "AGB-D" and imputation["instructions_cochees"] == ["necessaire"]
    assert tache["journal"][0]["texte"] == "Tâche confiée." and tache["journal"][-1]["texte"].startswith("Confié à ")
    assert Notification.objects.filter(destinataire=monde["agent_b"], titre="Une tâche vous est confiée").exists()
    # Le collaborateur la voit, la traite et la rend comme n'importe quel dossier ; la clôture automatique joue aussi.
    collaborateur = _client(monde["agent_b"])
    assert collaborateur.get(RACINE).json()["dossiers"][0]["nature"] == "tache"
    clos = collaborateur.post(f"{RACINE}imputations/{imputation['id']}/terminer/", {"texte": "Fait."}, format="json").json()
    assert clos["statut"] == "traite"


def test_on_ne_confie_une_tache_qu_a_son_perimetre(monde):
    # Un agent sans équipe ne confie rien ; qui encadre ne confie qu'à ses collaborateurs.
    seul = _client(monde["agent_b"])
    assert seul.get(RACINE).json()["peut_confier_tache"] is False
    assert seul.post(RACINE, {"nature": "tache", "objet": "Tâche", "impute_a": ["AGA-D"]}, format="json").status_code == 403
    chef = _client(monde["agent_a"])
    assert chef.post(RACINE, {"nature": "tache", "objet": "Tâche", "impute_a": ["ET-D"]}, format="json").status_code == 400
    # Une tâche sans personne à qui la confier n'a pas de sens.
    sans = chef.post(RACINE, {"nature": "tache", "objet": "Tâche"}, format="json")
    assert sans.status_code == 400 and "à qui confier" in sans.json()["detail"]
    assert chef.post(RACINE, {"nature": "tache", "objet": ""}, format="json").status_code == 400


def test_la_modification_d_une_tache_laisse_de_cote_les_champs_du_courrier(monde):
    tache = _client(monde["agent_a"]).post(RACINE, {"nature": "tache", "objet": "Tâche", "impute_a": ["AGB-D"]}, format="json").json()
    corrige = _client(monde["agent_a"]).patch(f"{RACINE}{tache['id']}/", {"objet": "Tâche corrigée", "provenance": "X", "reference_courrier": "N° 9", "recu_le": "2026-01-02"}, format="json").json()
    assert corrige["objet"] == "Tâche corrigée" and corrige["provenance"] == "" and corrige["reference_courrier"] == ""
    assert corrige["recu_le"] == timezone.localdate().isoformat()


def test_le_bordereau_d_une_tache(monde):
    from personnel.dossiers_en_cours import _Fiches
    from personnel.dossiers_fiche import construire

    tache = _client(monde["agent_a"]).post(
        RACINE, {"nature": "tache", "objet": "Mettre à jour le tableau des congés", "traitement": "Reprendre les congés de novembre", "impute_a": ["AGB-D"], "instruction": "Pour jeudi."}, format="json",
    ).json()
    # Pour une tâche, « ce qu'il y a à faire » a sa ligne et les observations sont celles de celui qui confie.
    assert tache["fiche"]["nature"] == "tache" and tache["fiche"]["a_faire"] == "Reprendre les congés de novembre" and tache["fiche"]["observations"] == "Pour jeudi."
    courrier = _enregistrer(monde)
    assert courrier["fiche"]["nature"] == "courrier" and courrier["fiche"]["a_faire"] == "" and courrier["fiche"]["observations"] == "À traiter en priorité."

    reponse = _client(monde["agent_b"]).get(f"{RACINE}{tache['id']}/fiche/")
    assert reponse.status_code == 200 and reponse.content.startswith(b"%PDF") and len(reponse.content) > 4000
    # Le document n'est pas celui d'un courrier : pas d'expéditeur sur la feuille d'une tâche.
    assert b"IMPUTATION D" in reponse.content
    pdf = construire(DossierEnCours.objects.get(pk=tache["id"]), _Fiches())
    assert pdf.startswith(b"%PDF") and pdf != construire(DossierEnCours.objects.get(pk=courrier["id"]), _Fiches())


def _parts(detail: dict) -> dict:
    return {item["a"]["matricule"]: item["id"] for item in detail["imputations"]}


def test_cloture_automatique_quand_chacun_a_rendu_sa_part(monde):
    dossier = _enregistrer(monde)
    assert dossier["cloture_auto"] is True
    agent_a, agent_b = _client(monde["agent_a"]), _client(monde["agent_b"])
    agent_a.post(f"{RACINE}{dossier['id']}/imputer/", {"a": ["AGB-D"], "instruction": "Rassemble les pièces."}, format="json")
    parts = _parts(agent_a.get(f"{RACINE}{dossier['id']}/").json())

    # Une part rendue sur deux : le dossier reste ouvert.
    premiere = agent_a.post(f"{RACINE}imputations/{parts['AGA-D']}/terminer/", {"texte": "Ma part est faite."}, format="json")
    assert premiere.status_code == 200 and premiere.json()["statut"] != "traite"

    Notification.objects.all().delete()
    derniere = agent_b.post(f"{RACINE}imputations/{parts['AGB-D']}/terminer/", {"texte": "Pièces réunies."}, format="json")
    assert derniere.status_code == 200 and derniere.json()["statut"] == "traite"
    assert DossierEnCours.objects.get(pk=dossier["id"]).traite_le is not None
    assert "clôture automatique" in derniere.json()["journal"][-1]["texte"] and derniere.json()["journal"][-1]["nature"] == "statut"
    # Celui qui enregistre, celui qui suit et celui qui a imputé sont prévenus ; pas celui qui vient de rendre sa part.
    prevenus = set(Notification.objects.filter(titre="Dossier : traité, clôture automatique").values_list("destinataire__username", flat=True))
    assert prevenus == {"SEC-D", "DIR-D", "AGA-D"}
    assert agent_b.post(f"{RACINE}{dossier['id']}/avancement/", {"texte": "Encore"}, format="json").status_code == 409

    # Un dossier clos par erreur se rouvre : nouveau départ.
    rouvert = _client(monde["directeur"]).post(f"{RACINE}{dossier['id']}/statut/", {"statut": "en_cours"}, format="json")
    assert rouvert.status_code == 200 and rouvert.json()["cycle"] == 2


def test_la_cloture_automatique_ne_joue_pas_si_desactivee_ou_si_une_suite_est_attendue(monde):
    desactivee = _enregistrer(monde, cloture_auto=False)
    assert desactivee["cloture_auto"] is False
    fini = _client(monde["agent_a"]).post(f"{RACINE}imputations/{desactivee['imputations'][0]['id']}/terminer/", {}, format="json")
    assert fini.status_code == 200 and fini.json()["statut"] != "traite"

    attend = _enregistrer(monde, objet="Dossier qui attend une suite")
    agent = _client(monde["agent_a"])
    agent.post(f"{RACINE}{attend['id']}/statut/", {"statut": "traite_provisoire", "texte": "Attente de l'avis de la DGP."}, format="json")
    fini = agent.post(f"{RACINE}imputations/{attend['imputations'][0]['id']}/terminer/", {}, format="json")
    assert fini.status_code == 200 and fini.json()["statut"] == "traite_provisoire"

    # Sans aucune imputation, il n'y a pas de part à rendre : rien ne se clôt.
    assert _enregistrer(monde, objet="Non imputé", impute_a=[], responsable_suivi="")["statut"] == "en_attente"


def test_rappel_automatique_a_la_date_de_relance(monde):
    from personnel.dossiers_en_cours import rappeler

    aujourdhui = timezone.localdate()
    dossier = _enregistrer(monde, prochaine_relance=(aujourdhui + timedelta(days=2)).isoformat())
    assert rappeler() == 0  # la date n'est pas atteinte

    DossierEnCours.objects.filter(pk=dossier["id"]).update(prochaine_relance=aujourdhui)
    Notification.objects.all().delete()
    assert rappeler() == 3
    assert Notification.objects.filter(destinataire=monde["agent_a"], titre="Rappel : dossier à traiter", urgente=True).exists()
    for informe in ("directeur", "secretaire"):  # le responsable du suivi et celui qui a enregistré le dossier
        assert Notification.objects.filter(destinataire=monde[informe], titre="Rappel automatique : dossier à relancer").exists()
    ligne = _client(monde["directeur"]).get(f"{RACINE}{dossier['id']}/").json()["journal"][-1]
    assert ligne["nature"] == "rappel" and ligne["auteur"] == "" and "relance" in ligne["texte"]

    # Un seul rappel par date de relance ; une nouvelle date en prépare un autre.
    assert rappeler() == 0
    DossierEnCours.objects.filter(pk=dossier["id"]).update(prochaine_relance=aujourdhui - timedelta(days=1))
    assert rappeler() == 3

    # Un dossier traité définitivement n'est plus rappelé.
    DossierEnCours.objects.filter(pk=dossier["id"]).update(prochaine_relance=aujourdhui, statut="traite")
    assert rappeler() == 0


def test_rappel_automatique_sans_imputation_et_apres_une_relance_manuelle(monde):
    from personnel.dossiers_en_cours import rappeler
    from personnel.echeances import surveiller

    aujourdhui = timezone.localdate()
    seul = _enregistrer(monde, objet="Non imputé", impute_a=[], prochaine_relance=(aujourdhui + timedelta(days=1)).isoformat())
    DossierEnCours.objects.filter(pk=seul["id"]).update(prochaine_relance=aujourdhui)
    Notification.objects.all().delete()
    assert surveiller() >= 2  # la surveillance des échéances lance aussi les rappels de dossiers
    alerte = Notification.objects.get(destinataire=monde["directeur"], titre="Rappel automatique : dossier à relancer")
    assert alerte.urgente is True and "n'est imputé à personne" in alerte.message

    # Une relance manuelle à une date déjà échue ne déclenche pas, en plus, un rappel automatique.
    suivi = _enregistrer(monde, objet="Relancé à la main")
    _client(monde["directeur"]).post(f"{RACINE}{suivi['id']}/relancer/", {"prochaine_relance": (aujourdhui - timedelta(days=1)).isoformat()}, format="json")
    assert rappeler() == 0


def test_modifier_un_dossier_apres_sa_creation(monde):
    dossier = _enregistrer(monde, fichier=SimpleUploadedFile("courrier.pdf", b"%PDF-1.4 x", content_type="application/pdf"))
    url = f"{RACINE}{dossier['id']}/"
    secretaire, directeur, agent = _client(monde["secretaire"]), _client(monde["directeur"]), _client(monde["agent_a"])
    assert dossier["droits"]["modifier"] is True
    # Celui qui exécute ne modifie pas le dossier, un tiers ne le voit même pas.
    assert agent.get(url).json()["droits"]["modifier"] is False
    assert agent.patch(url, {"objet": "X"}, format="json").status_code == 403
    assert _client(monde["etranger"]).patch(url, {"objet": "X"}, format="json").status_code == 404

    Notification.objects.all().delete()
    nouveau_delai = (timezone.localdate() + timedelta(days=10)).isoformat()
    modifie = secretaire.patch(
        url,
        {"objet": "Demande de communiqué (corrigée)", "provenance": "Direction générale", "delai": nouveau_delai, "responsable_execution": "AGB-D", "cloture_auto": False},
        format="json",
    )
    assert modifie.status_code == 200, modifie.content
    corps = modifie.json()
    assert corps["objet"] == "Demande de communiqué (corrigée)" and corps["provenance"] == "Direction générale" and corps["delai"] == nouveau_delai
    assert corps["responsable_execution"]["matricule"] == "AGB-D" and corps["cloture_auto"] is False
    ligne = corps["journal"][-1]
    assert ligne["nature"] == "modification" and "Délai" in ligne["texte"] and "Clôture automatique : désactivée" in ligne["texte"] and "Responsable de l'exécution" in ligne["texte"]
    # Le nouveau responsable est prévenu ; ceux qui ont le dossier savent que le délai a bougé.
    assert Notification.objects.filter(destinataire=monde["agent_b"], titre="Dossier : vous êtes désigné").exists()
    assert Notification.objects.filter(destinataire=monde["agent_a"], titre="Dossier : délai modifié").exists()

    # Sans changement, rien n'est consigné.
    assert len(secretaire.patch(url, {"objet": corps["objet"], "delai": nouveau_delai}, format="json").json()["journal"]) == len(corps["journal"])
    # Une clé vide efface ce qui peut l'être.
    efface = secretaire.patch(url, {"responsable_execution": "", "delai": "", "prochaine_relance": ""}, format="json").json()
    assert efface["responsable_execution"] is None and efface["delai"] is None and efface["prochaine_relance"] is None

    # Ce qui ne peut pas être vide, une date invalide ou un compte inconnu sont refusés.
    assert secretaire.patch(url, {"objet": "  "}, format="json").status_code == 400
    assert secretaire.patch(url, {"recu_le": ""}, format="json").status_code == 400
    assert secretaire.patch(url, {"delai": "10/12/2026"}, format="json").status_code == 400
    assert secretaire.patch(url, {"responsable_suivi": "INCONNU"}, format="json").status_code == 400

    # La pièce jointe se remplace, se contrôle et se retire.
    remplace = secretaire.patch(url, {"fichier": SimpleUploadedFile("nouveau.pdf", b"%PDF-1.4 y", content_type="application/pdf")}, format="multipart")
    assert remplace.status_code == 200 and remplace.json()["piece_nom"] == "nouveau.pdf"
    assert secretaire.patch(url, {"fichier": SimpleUploadedFile("virus.exe", b"MZ")}, format="multipart").status_code == 400
    assert secretaire.patch(url, {"retirer_piece": True}, format="multipart").json()["piece_nom"] == ""

    # Même traité définitivement, un dossier se corrige ; les modifications restent tracées.
    directeur.post(f"{url}statut/", {"statut": "traite", "texte": "Réponse envoyée."}, format="json")
    corrige = secretaire.patch(url, {"provenance": "Direction générale du Budget"}, format="json")
    assert corrige.status_code == 200 and corrige.json()["statut"] == "traite" and corrige.json()["journal"][-1]["nature"] == "modification"


def test_suivi_general_drh_et_confidentialite(monde):
    """Un agent de la DRH voit tous les dossiers non confidentiels ; un dossier confidentiel ne se voit que par les concernés."""
    pole = PoleMinisteriel.objects.create(code="pole-suivi", nom="Pôle")
    drh = EntiteTutelle.objects.create(code="drh", nom="Direction des Ressources Humaines", pole=pole, niveau="direction-centrale")
    _rattacher(monde["etranger"], structure=drh)
    ouvert = DossierEnCours.objects.create(reference="DOS-T-1", objet="Ouvert", enregistre_par=monde["directeur"])
    secret = DossierEnCours.objects.create(reference="DOS-T-2", objet="Secret", enregistre_par=monde["directeur"], confidentiel=True)
    from personnel.dossiers_en_cours import _visibles

    ids = set(_visibles(monde["etranger"]).values_list("pk", flat=True))
    assert ouvert.pk in ids and secret.pk not in ids
    # Hors DRH et non concerné : rien.
    assert not _visibles(monde["agent_b"]).exists()
    # Le concerné voit son dossier confidentiel.
    assert secret.pk in set(_visibles(monde["directeur"]).values_list("pk", flat=True))
