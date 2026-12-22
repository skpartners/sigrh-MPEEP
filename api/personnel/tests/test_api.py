import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    call_command("seed_demo")
    return APIClient()


def test_accueil_est_public_et_autorise_le_front(api):
    from personnel.models import Acte, Agent, EntiteTutelle

    response = api.get("/api/v1/public/accueil/", HTTP_ORIGIN="http://127.0.0.1:9100")
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == "http://127.0.0.1:9100"
    body = response.json()
    assert body["marque"]["sigle"] == "SIGRH-PORTEFEUILLE"
    assert [item["valeur"] for item in body["chiffres"]] == [
        f"{Agent.objects.count():_}".replace("_", " "),
        f"{EntiteTutelle.objects.count():_}".replace("_", " "),
        f"{Acte.objects.filter(publie=True).count():_}".replace("_", " "),
    ]
    assert "4 826" not in [item["valeur"] for item in body["chiffres"]]
    assert body["actes_recents"]


def test_registre_des_publications(api, settings, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Publication

    settings.MEDIA_ROOT = tmp_path
    anonyme = api.get("/api/v1/communication/")
    assert anonyme.status_code in (401, 403)
    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    auth = {"HTTP_AUTHORIZATION": f"Token {login.json()['token']}"}
    page = api.get("/api/v1/communication/", **auth)
    assert page.status_code == 200
    corps = page.json()
    assert corps["peut_viser"] is True
    assert corps["indicateurs"]["actives"] >= 3
    assert any(item["reference"] == "014/MPEEP/DRH" for item in corps["publications"])
    assert corps["visas"]
    compteur = api.get("/api/v1/communication/compteur/", **auth)
    assert compteur.status_code == 200
    assert compteur.json()["decompte"] >= len(corps["visas"])
    fichier = SimpleUploadedFile("note.pdf", b"%PDF-1.4 note de service", content_type="application/pdf")
    cree = api.post(
        "/api/v1/communication/",
        {
            "nature": "flash",
            "urgence": "urgent",
            "perimetre": "tous",
            "intitule": "Alerte de test",
            "corps": "Message de vérification du registre.",
            "diffuser": "true",
            "fichier": fichier,
        },
        format="multipart",
        **auth,
    )
    assert cree.status_code == 201
    assert cree.json()["statut"] == "visa"
    assert cree.json()["piece_nom"] == "note.pdf"
    piece = api.get(f"/api/v1/communication/{cree.json()['id']}/piece/", **auth)
    assert piece.status_code == 200
    assert b"".join(piece.streaming_content).startswith(b"%PDF")
    # Un sous-directeur n'est pas le DRH : il lit les communications (droit « Communication ») sans pouvoir viser ni rendre public.
    # Un chef de service n'a pas ce droit : l'icône n'est même pas affichée, et l'API le lui refuse.
    agent = api.post("/api/v1/auth/login/", {"matricule": "476112P", "password": "Sigrh-Dev-2026"}, format="json")
    refus = api.post(f"/api/v1/communication/{cree.json()['id']}/viser/", HTTP_AUTHORIZATION=f"Token {agent.json()['token']}")
    assert refus.status_code == 403
    assert Publication.objects.get(pk=cree.json()["id"]).statut == Publication.Statut.VISA
    vise = api.post(f"/api/v1/communication/{cree.json()['id']}/viser/", **auth)
    assert vise.status_code == 200
    assert Publication.objects.get(pk=cree.json()["id"]).statut == Publication.Statut.DIFFUSE
    titres = {item["titre"] for item in api.get("/api/v1/public/communications/").json()}
    assert "Alerte de test" not in titres
    agent_public = api.post(f"/api/v1/communication/{cree.json()['id']}/public/", HTTP_AUTHORIZATION=f"Token {agent.json()['token']}")
    assert agent_public.status_code == 403
    rendu = api.post(f"/api/v1/communication/{cree.json()['id']}/public/", **auth)
    assert rendu.status_code == 200 and rendu.json()["publique"] is True
    assert "Alerte de test" in {item["titre"] for item in api.get("/api/v1/public/communications/").json()}
    avant = next(item["emargements"] for item in api.get("/api/v1/communication/", **auth).json()["publications"] if item["id"] == cree.json()["id"])
    agent_auth = {"HTTP_AUTHORIZATION": f"Token {agent.json()['token']}"}
    lu = api.post("/api/v1/communication/lues/", {"ids": [cree.json()["id"]]}, format="json", **agent_auth)
    assert lu.status_code == 200
    apres = next(item["emargements"] for item in api.get("/api/v1/communication/", **auth).json()["publications"] if item["id"] == cree.json()["id"])
    assert apres == avant + 1


def test_communications_de_la_drh(api):
    public = api.get("/api/v1/public/communications/")
    assert public.status_code == 200
    titres = {item["titre"] for item in public.json()}
    assert "Vérification des coordonnées personnelles" in titres
    assert all(item["publie"] for item in public.json())

    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    jeton = login.json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {jeton}"}
    cree = api.post(
        "/api/v1/communications/",
        {"titre": "Fermeture du guichet", "texte": "Le secrétariat est fermé le vendredi 10 octobre.", "rubrique": "avis", "publie": False},
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    identifiant = cree.json()["id"]
    assert cree.json()["publie"] is False
    assert "Fermeture du guichet" not in {item["titre"] for item in api.get("/api/v1/public/communications/").json()}

    modifie = api.patch(
        f"/api/v1/communications/{identifiant}/",
        {"titre": "Fermeture du guichet", "texte": "Le secrétariat est fermé le vendredi 10 octobre.", "rubrique": "avis", "publie": True},
        format="json",
        **auth,
    )
    assert modifie.status_code == 200
    assert "Fermeture du guichet" in {item["titre"] for item in api.get("/api/v1/public/communications/").json()}

    agent = api.post(
        "/api/v1/auth/login/",
        {"matricule": "318490K", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    refuse = api.post(
        "/api/v1/communications/",
        {"titre": "Hors habilitation", "texte": "Ne doit pas passer.", "rubrique": "information", "publie": True},
        format="json",
        HTTP_AUTHORIZATION=f"Token {agent.json()['token']}",
    )
    assert refuse.status_code == 403

    assert api.delete(f"/api/v1/communications/{identifiant}/", **auth).status_code == 204


def test_sondage_aupres_de_tous_les_agents(api):
    drh = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    auth = {"HTTP_AUTHORIZATION": f"Token {drh.json()['token']}"}
    ouvert = api.post(
        "/api/v1/communication/consultation/",
        {"question": "Le guichet du jeudi vous convient-il ?", "cloture": "2026-12-31", "options": ["Oui", "Non"]},
        format="json",
        **auth,
    )
    assert ouvert.status_code == 201
    assert ouvert.json()["consultation"]["perimetre"] == "Ensemble des agents"
    assert ouvert.json()["consultation"]["participants"] == 0

    agent = api.post("/api/v1/auth/login/", {"matricule": "318490K", "password": "Sigrh-Dev-2026"}, format="json")
    jeton = {"HTTP_AUTHORIZATION": f"Token {agent.json()['token']}"}
    courant = api.get("/api/v1/sondage/", **jeton)
    assert courant.status_code == 200
    assert courant.json()["ouverte"] is True
    assert courant.json()["ma_reponse"] == ""
    voix = api.post("/api/v1/sondage/reponse/", {"choix": "Oui"}, format="json", **jeton)
    assert voix.status_code == 201
    assert voix.json()["participants"] == 1
    assert voix.json()["options"][0]["voix"] == 1
    assert api.post("/api/v1/sondage/reponse/", {"choix": "Non"}, format="json", **jeton).status_code == 400


def test_login_puis_tableau_de_bord(api):
    denied = api.get("/api/v1/dashboard/")
    assert denied.status_code == 401

    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    assert login.status_code == 200
    token = login.json()["token"]
    assert login.json()["user"]["fonction"].startswith("Directeur")

    dashboard = api.get("/api/v1/dashboard/", HTTP_AUTHORIZATION=f"Token {token}")
    assert dashboard.status_code == 200
    payload = dashboard.json()
    from django.contrib.auth.models import User

    from personnel.models import Absence, Agent, VisaEnAttente
    from personnel.utilisateurs import perimetre_tableau_de_bord

    # Le DRH lui-même ne voit que son périmètre : seul l'administrateur voit tout le ministère.
    perimetre = perimetre_tableau_de_bord(User.objects.get(username="DRH-2018-044"))
    assert perimetre is not None and 0 < len(perimetre) < Agent.objects.count()
    effectif = Agent.objects.filter(matricule__in=perimetre).count()
    assert payload["kpis"][0]["valeur"] == f"{effectif:_}".replace("_", " ")
    assert payload["etats"]["perimetre"] is True
    assert payload["etats"]["effectifs"]["total"] == effectif
    assert payload["etats"]["effectifs"]["femmes"] + payload["etats"]["effectifs"]["hommes"] == effectif
    axes = {axe["code"]: axe for axe in payload["etats"]["effectifs"]["axes"]}
    assert {"categorie", "grade", "emploi", "structure"} <= set(axes)
    assert sum(ligne["total"] for ligne in axes["structure"]["lignes"]) == effectif
    en_attente = Absence.objects.filter(decision=Absence.Decision.EN_ATTENTE)
    assert payload["etats"]["absences"]["a_decider"] == en_attente.filter(agent__matricule__in=perimetre).count()
    assert {"dotations", "formation"} <= set(payload["etats"])
    assert payload["etats"]["dotations"]["branches"] == []  # les plafonds d'emplois du ministère restent à l'administrateur
    assert "charges" not in payload
    libelles = " ".join(kpi["libelle"].lower() for kpi in payload["kpis"])
    assert "sociale" not in libelles and "évaluation" not in libelles
    assert payload["visas"] and all(visa["agent"]["matricule"] in perimetre for visa in payload["visas"])
    file_drh = len(payload["visas"])
    # La file des visas a sa section : plus de carte « Visas en attente ».
    assert "visas en attente" not in libelles
    # La carte Effectif donne la part des femmes et des hommes, et la déclinaison fonctionnaires / contractuels.
    carte = payload["kpis"][0]
    assert carte["detail"] == "" and "femmes ·" in carte["jauge"]["gauche"] and "hommes ·" in carte["jauge"]["droite"]
    ventilation = {ligne["libelle"]: int(ligne["valeur"].replace(" ", "").replace(" ", "")) for ligne in carte["ventilation"]}
    dans_perimetre = Agent.objects.filter(matricule__in=perimetre)
    assert ventilation["Fonctionnaires"] == dans_perimetre.filter(type_agent__iexact="Fonctionnaire").count()
    assert ventilation["Contractuels"] == dans_perimetre.filter(type_agent__iexact="Contractuel").count()
    assert sum(ventilation.values()) == effectif
    assert payload["modules"] == []
    assert "mouvements" not in payload

    # L'administrateur voit le ministère entier, visas et compteurs des registres compris.
    complet = api.get("/api/v1/dashboard/", **_administrateur(api)).json()
    assert complet["etats"]["perimetre"] is False
    assert complet["etats"]["effectifs"]["total"] == Agent.objects.count()
    assert complet["etats"]["absences"]["a_decider"] == en_attente.count()
    assert len(complet["visas"]) == VisaEnAttente.objects.filter(statut=VisaEnAttente.Statut.EN_ATTENTE).count() >= file_drh
    dossiers = next(item for item in complet["modules"] if item["cle"] == "dossiers")
    assert dossiers["lien"] == "/app/dossiers"
    assert dossiers["valeur"] == f"{Agent.objects.count():_}".replace("_", " ")
    assert {item["cle"] for item in complet["modules"]} >= {
        "absences", "conges", "discipline", "fin", "social", "formation", "besoins", "recrutement", "communication",
    }


def test_viser_seulement_dans_son_perimetre(api):
    """La décision sur un visa suit la file du tableau de bord : hors périmètre ou sur soi-même, elle est refusée.

    Le gestionnaire du personnel (habilitation GRH) voit tout le personnel au tableau de bord de la GRH : il vise partout.
    """
    from django.contrib.auth.models import User

    from personnel.models import Agent, VisaEnAttente
    from personnel.utilisateurs import perimetre_tableau_de_bord

    drh = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    perimetre = perimetre_tableau_de_bord(User.objects.get(username="DRH-2018-044"))
    en_attente = VisaEnAttente.objects.filter(statut=VisaEnAttente.Statut.EN_ATTENTE)
    visa, autre = en_attente[0], en_attente[1]
    dehors = Agent.objects.exclude(matricule__in=perimetre).first()
    VisaEnAttente.objects.filter(pk__in=[visa.pk, autre.pk]).update(agent=dehors)

    # Avec l'habilitation GRH, le DRH décide aussi hors de son périmètre de responsable.
    assert api.post(f"/api/v1/visas/{autre.pk}/decision/", {"decision": "complement"}, format="json", **drh).status_code == 200

    soi = Agent.objects.filter(matricule="DRH-2018-044").first()
    if soi is not None:
        VisaEnAttente.objects.filter(pk=visa.pk).update(agent=soi)
        assert api.post(f"/api/v1/visas/{visa.pk}/decision/", {"decision": "complement"}, format="json", **drh).status_code == 403
        VisaEnAttente.objects.filter(pk=visa.pk).update(agent=dehors)

    # Sans l'habilitation GRH, un responsable s'en tient à son périmètre.
    _fermer_grh("DRH-2018-044")
    refus = api.post(f"/api/v1/visas/{visa.pk}/decision/", {"decision": "complement"}, format="json", **drh)
    assert refus.status_code == 403 and "périmètre" in refus.json()["detail"]

    # L'administrateur couvre tout le ministère.
    accepte = api.post(f"/api/v1/visas/{visa.pk}/decision/", {"decision": "complement"}, format="json", **_administrateur(api))
    assert accepte.status_code == 200
    visa.refresh_from_db()
    assert visa.statut == VisaEnAttente.Statut.COMPLEMENT


def _fermer_grh(matricule: str) -> None:
    """Retire au compte le menu GRH (rubrique « Accueil » de Carrières & Actes), sans toucher au reste."""
    from personnel.models import FonctionHabilitation, Profil
    from personnel.utilisateurs import _effectives, _precisions_resolues

    profil = Profil.objects.get(user__username=matricule)
    accueil = FonctionHabilitation.objects.get(module__libelle="Carrières & Actes", libelle="Accueil")
    precisions = {**_precisions_resolues(profil), str(accueil.pk): "refus"}
    profil.habilitations = _effectives(profil)
    profil.precisions = precisions
    profil.save()


def test_tableau_de_bord_grh_sur_tout_le_personnel(api):
    """Dans le menu GRH, le tableau de bord porte sur tout le personnel ; seule l'habilitation GRH l'ouvre."""
    from personnel.models import Agent, VisaEnAttente

    drh = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    tableau = api.get("/api/v1/grh/tableau-de-bord/", **drh)
    assert tableau.status_code == 200
    payload = tableau.json()
    assert payload["etats"]["perimetre"] is False
    assert payload["etats"]["effectifs"]["total"] == Agent.objects.count()
    # L'effectif et ses répartitions sont des statistiques : pas de carte « Effectif » au tableau de bord de la GRH, ni « Absents aujourd'hui ».
    libelles = [kpi["libelle"] for kpi in payload["kpis"]]
    assert "Effectif" not in libelles and "Absents aujourd'hui" not in libelles
    assert libelles[0] == "Demandes à traiter"
    assert len(payload["visas"]) == VisaEnAttente.objects.filter(statut=VisaEnAttente.Statut.EN_ATTENTE).count()
    # Celui de Mon équipe reste limité au périmètre du responsable, et garde la taille de l'équipe.
    equipe = api.get("/api/v1/dashboard/", **drh).json()
    assert equipe["etats"]["perimetre"] is True
    assert equipe["kpis"][0]["libelle"] == "Effectif"
    assert "Absents aujourd'hui" not in [kpi["libelle"] for kpi in equipe["kpis"]]


    etats = api.get("/api/v1/grh/tableau-de-bord/etats/", **drh)
    assert etats.status_code == 200
    assert etats.json()["perimetre"] is False
    assert etats.json()["socio_demographie"]["total"] == Agent.objects.count()

    rapport = api.get("/api/v1/grh/tableau-de-bord/rapport/", **drh)
    assert rapport.status_code == 200 and rapport.content.startswith(b"%PDF")
    assert b"Ensemble des agents" in rapport.content

    # Un agent, même avec le tableau de bord de son équipe, n'ouvre pas celui de la GRH ; ni un responsable sans le menu GRH.
    _ouvrir_tableau_de_bord("318490K")
    agent = _connexion(api, "318490K")
    assert api.get("/api/v1/dashboard/", **agent).status_code == 200
    for route in ("", "etats/", "rapport/"):
        assert api.get(f"/api/v1/grh/tableau-de-bord/{route}", **agent).status_code == 403
    _fermer_grh("DRH-2018-044")
    assert api.get("/api/v1/grh/tableau-de-bord/", **drh).status_code == 403


def test_tableau_de_bord_grh_selon_le_rang_du_gestionnaire(api):
    """Le gestionnaire principal voit tout le ministère ; un responsable de structure, les agents de sa branche."""
    from django.contrib.auth.models import User

    from personnel.models import Agent, Profil
    from personnel.utilisateurs import perimetre_tableau_de_bord

    assert perimetre_tableau_de_bord(User.objects.get(username="DRH-2018-044"), complet=True) is None
    chef = Profil.objects.filter(role="Chef de service").select_related("user").first()
    assert chef is not None
    perimetre = perimetre_tableau_de_bord(chef.user, complet=True)
    assert perimetre is not None and 0 < len(perimetre) < Agent.objects.count()


def test_tableau_de_bord_mon_equipe(api):
    """Mon équipe : présence du jour, départs à venir, soldes, échéances, retraites et formation des seuls agents encadrés."""
    from datetime import datetime, timedelta

    from django.contrib.auth.models import User
    from django.utils import timezone

    from personnel.etats_rh import _date_limite
    from personnel.fin_carriere import _anniversaire
    from personnel.models import Agent, CollecteBesoinFormation, CollecteReponseFormation, Demande, DossierRetraite, DroitConge, PositionAdministrative
    from personnel.utilisateurs import perimetre_tableau_de_bord

    jour = timezone.localdate()
    perimetre = perimetre_tableau_de_bord(User.objects.get(username="DRH-2018-044"))
    equipe = list(Agent.objects.filter(matricule__in=perimetre).exclude(matricule="DRH-2018-044").order_by("matricule"))
    assert len(equipe) >= 3
    en_conge, en_partance, detache = equipe[:3]
    dehors = Agent.objects.exclude(matricule__in=perimetre).first()

    def demande(agent, categorie, nature, etape, debut, fin):
        return Demande.objects.create(
            reference=f"TEST-EQUIPE-{Demande.objects.count()}", agent=agent, nature=nature, etape=etape, responsable="", echeance="",
            depose_le=jour, categorie=categorie, debut=debut, fin=fin,
        )

    demande(en_conge, "conge", "Congé annuel (10 j)", "Clôturée : congé accordé", jour - timedelta(days=2), jour + timedelta(days=8))
    demande(en_partance, "acte", "Permission (2 j)", "Étape 2 : Supérieur hiérarchique", jour + timedelta(days=5), jour + timedelta(days=6))
    demande(en_partance, "conge", "Congé annuel (20 j)", "Clôturée : demande refusée", jour + timedelta(days=3), jour + timedelta(days=23))
    demande(dehors, "acte", "Permission (1 j)", "Clôturée : acte délivré", jour + timedelta(days=4), jour + timedelta(days=4))
    DroitConge.objects.update_or_create(agent=en_partance, annee=jour.year - 3, defaults={"jours_dus": 30, "jours_pris": 10})
    PositionAdministrative.objects.create(agent=detache, type="detachement", date_debut=jour - timedelta(days=300), date_fin=jour + timedelta(days=20))
    collecte = CollecteBesoinFormation.objects.create(annee=jour.year + 1, date_limite=jour + timedelta(days=10), lancee_le=timezone.make_aware(datetime.now() + timedelta(days=365)))
    CollecteReponseFormation.objects.create(collecte=collecte, agent=en_conge, ras=True, repondu_le=timezone.now())

    drh = _connexion(api, "DRH-2018-044")
    reponse = api.get("/api/v1/dashboard/equipe/", **drh)
    assert reponse.status_code == 200
    d = reponse.json()
    noms = {agent["matricule"] for agent in d["presence"]["agents"]}
    # Le responsable ne figure pas dans son équipe ; un agent hors de son périmètre non plus.
    assert noms == {agent.matricule for agent in equipe}
    assert d["effectif"] == len(equipe)

    presence = {agent["matricule"]: agent for agent in d["presence"]["agents"]}
    assert presence[en_conge.matricule]["present"] is False
    assert presence[en_conge.matricule]["situation"] == "Congé annuel"
    assert presence[en_conge.matricule]["reprise"] is True and presence[en_conge.matricule]["jusqu_au"] == (jour + timedelta(days=8)).isoformat()
    assert d["presence"]["absents"] == sum(1 for agent in d["presence"]["agents"] if not agent["present"]) >= 1
    assert d["presence"]["agents"][0]["present"] is False  # les absents d'abord

    # À venir : la permission en circuit, pas le congé refusé ni la permission d'un agent hors de l'équipe.
    a_venir = [(ligne["matricule"], ligne["type"], ligne["statut"]) for ligne in d["a_venir"]]
    assert (en_partance.matricule, "permission", "En cours de validation") in a_venir
    assert all(matricule != dehors.matricule for matricule, *_ in a_venir)
    assert not any(ligne["matricule"] == en_partance.matricule and ligne["type"] == "conge" for ligne in d["a_venir"])

    solde = next(ligne for ligne in d["soldes"] if ligne["matricule"] == en_partance.matricule)
    assert solde["reliquat"] >= 20 and {"annee": jour.year - 3, "restant": 20, "reliquat": True} in solde["exercices"]

    echeance = next(ligne for ligne in d["echeances"] if ligne["matricule"] == detache.matricule)
    assert echeance["position"] == "Détachement" and echeance["jours"] == 20

    # Les départs à la retraite : ceux de l'équipe dont la limite d'âge tombe dans les trois ans.
    dossiers = {dossier.agent_id: dossier for dossier in DossierRetraite.objects.filter(agent__in=equipe)}
    attendus = {
        agent.matricule for agent in equipe
        if (limite := _date_limite(agent, dossiers.get(agent.id))) is not None and limite[0] < _anniversaire(jour, 3)
    }
    assert {ligne["matricule"] for ligne in d["departs"]} == attendus

    formation = d["formation"]["collecte"]
    assert formation["annee"] == jour.year + 1 and formation["ouverte"] is True and formation["ras"] == 1
    assert {agent["matricule"] for agent in formation["sans_reponse"]} == {agent.matricule for agent in equipe} - {en_conge.matricule}
    assert "inscriptions" in d["formation"]
    if d["plan_conges"] is not None:
        assert len(d["plan_conges"]["agents"]) == len(equipe)

    # Un agent simple n'a pas le tableau de bord : le serveur refuse la route comme le menu.
    assert api.get("/api/v1/dashboard/equipe/", **_connexion(api, "318490K")).status_code == 403


def _administrateur(api, matricule: str = "ADMIN-tdb") -> dict:
    """Un compte administrateur, le seul qui voit tout le ministère au tableau de bord."""
    from django.contrib.auth.models import User

    from personnel.models import Profil

    if not User.objects.filter(username=matricule).exists():
        compte = User.objects.create_user(username=matricule, password="Sigrh-Dev-2026")
        Profil.objects.create(user=compte, fonction="Administrateur", role="Administrateur", administrateur=True)
    return _connexion(api, matricule)


def _ouvrir_tableau_de_bord(matricule: str) -> None:
    from personnel.models import ModuleHabilitation, Profil
    from personnel.utilisateurs import _defaut_role

    profil = Profil.objects.get(user__username=matricule)
    modules = ModuleHabilitation.objects.all()
    fonction = modules.get(libelle="Statistiques & RBAC").fonctions.get(libelle="Tableau de bord")
    profil.habilitations = _defaut_role(profil.role, len(modules))
    profil.precisions = {str(fonction.pk): "lecture"}
    profil.save()


def test_rapport_pilotage_selon_le_perimetre(api):
    from personnel.models import Agent

    anonyme = api.get("/api/v1/dashboard/rapport/")
    assert anonyme.status_code == 401

    # Seul l'administrateur couvre l'ensemble des agents.
    ministere = api.get("/api/v1/dashboard/rapport/", **_administrateur(api))
    assert ministere.status_code == 200
    assert ministere["Content-Type"] == "application/pdf"
    assert "rapport-pilotage-" in ministere["Content-Disposition"]
    assert ministere.content.startswith(b"%PDF")
    assert b"PILOTAGE" in ministere.content
    assert b"Ensemble des agents" in ministere.content
    assert f"retient {Agent.objects.count()} agents".encode() in ministere.content

    # Le DRH, comme tout autre compte, s'en tient à son périmètre.
    from django.contrib.auth.models import User

    from personnel.utilisateurs import perimetre_tableau_de_bord

    drh = api.get("/api/v1/dashboard/rapport/", HTTP_AUTHORIZATION=f"Token {_token(api)}")
    assert drh.status_code == 200
    assert b"Ensemble des agents" not in drh.content
    perimetre = perimetre_tableau_de_bord(User.objects.get(username="DRH-2018-044"))
    assert f"retient {Agent.objects.filter(matricule__in=perimetre).count()} agents".encode() in drh.content

    # Un agent simple n'a pas le tableau de bord : le serveur le refuse comme le menu. Une habilitation particulière l'ouvre sur son seul périmètre.
    assert api.get("/api/v1/dashboard/rapport/", **_connexion(api, "318490K")).status_code == 403
    _ouvrir_tableau_de_bord("318490K")
    restreint = api.get("/api/v1/dashboard/rapport/", **_connexion(api, "318490K"))
    assert restreint.status_code == 200
    assert restreint.content.startswith(b"%PDF")
    assert b"318490K" in restreint.content
    assert b"retient 1 agent" in restreint.content
    assert b"KOFFI" not in restreint.content
    assert b"Ensemble des agents" not in restreint.content
    assert f"retient {Agent.objects.count()} agents".encode() not in restreint.content


def test_mauvais_mot_de_passe(api):
    response = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "incorrect"},
        format="json",
    )
    assert response.status_code == 401


def test_dossier_agent(api):
    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    token = login.json()["token"]
    dossier = api.get("/api/v1/agents/349812K/", HTTP_AUTHORIZATION=f"Token {token}")
    assert dossier.status_code == 200
    body = dossier.json()
    assert body["nom"] == "KOFFI"
    assert body["conges"]["reliquat"] == 18
    assert body["actes"]
    rubriques = [ligne["libelle"] for ligne in body["situation_administrative"]]
    assert rubriques == [
        "Matricule",
        "Structure",
        "Direction",
        "Sous-Direction",
        "Service",
        "Lieu de Travail",
        "Emploi",
        "Type d'agent",
        "Mode Recrutement",
        "Catégorie",
        "Grade",
        "Date de première prise de service (Fonction Publique)",
        "Date de prise de service dans le ministère",
        "Date de prise de service dans l'emploi",
        "Fonction",
        "Date de prise de service dans la fonction",
        "Positions",
    ]
    valeurs = {ligne["libelle"]: ligne["valeur"] for ligne in body["situation_administrative"]}
    assert valeurs["Matricule"] == "349812K"
    assert valeurs["Direction"] == "Direction des Affaires Financières"  # structure des Paramètres
    assert valeurs["Emploi"] == "Corps des Administrateurs Financiers"
    assert valeurs["Type d'agent"] == "Fonctionnaire"
    assert valeurs["Mode Recrutement"] == "Concours"
    assert valeurs["Catégorie"] == "Catégorie A"
    assert valeurs["Fonction"] == "Chef de cellule de contrôle financier"
    assert valeurs["Date de prise de service dans le ministère"] == "2018-10-01"
    assert valeurs["Date de prise de service dans l'emploi"] == "2015-01-12"
    assert valeurs["Date de prise de service dans la fonction"] == "2022-03-15"
    assert valeurs["Positions"] == "En activité · En formation"  # en activité, retenu pour un module de formation en cours (jeu de démonstration)
    assert valeurs["Lieu de Travail"].startswith("Immeuble SCIAM")

    anonyme = api.get("/api/v1/agents/349812K/dossier/")
    assert anonyme.status_code == 401
    pdf = api.get("/api/v1/agents/349812K/dossier/", HTTP_AUTHORIZATION=f"Token {token}")
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert "dossier-349812K.pdf" in pdf["Content-Disposition"]
    assert pdf.content.startswith(b"%PDF")
    assert b"349812K" in pdf.content
    assert b"KOFFI" in pdf.content
    assert b"Compte " in pdf.content
    assert b"DRH-2018-044" in pdf.content


def test_modifier_situation_administrative(api):
    from personnel.models import Agent

    token = _token(api)
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    saisie = {
        "direction": "Direction des Ressources Humaines",
        "sous_direction": "",
        "service": "Service de la Solde",
        "localisation": "Plateau, Abidjan",
        "emploi": "Administrateur",
        "type_agent": "Fonctionnaire",
        "mode_recrutement": "Concours",
        "categorie": "A",
        "grade": "A5",
        "echelon": "4",
        "prise_service": "2015-01-12",
        "prise_service_ministere": "2018-10-01",
        "prise_service_emploi": "",
        "fonction": "Chef de service",
        "prise_service_fonction": "2024-06-01",
        "situation": "Détachement",
    }
    anonyme = api.patch("/api/v1/agents/349812K/", saisie, format="json")
    assert anonyme.status_code == 401

    response = api.patch("/api/v1/agents/349812K/", saisie, format="json", **auth)
    assert response.status_code == 200
    valeurs = {ligne["libelle"]: ligne["valeur"] for ligne in response.json()["situation_administrative"]}
    assert valeurs["Direction"] == "Direction des Ressources Humaines"
    assert valeurs["Service"] == "Service de la Solde"
    assert valeurs["Sous-Direction"] == ""
    assert valeurs["Emploi"] == "Administrateur"
    assert valeurs["Grade"] == "A5"
    assert valeurs["Catégorie"] == "Catégorie A"
    assert valeurs["Fonction"] == "Chef de service"
    # La position est automatique : celle envoyée par le formulaire est ignorée, l'agent garde la position que ses dates lui donnent.
    assert "Détachement" not in valeurs["Positions"] and valeurs["Positions"].startswith("En activité")
    assert valeurs["Date de première prise de service (Fonction Publique)"] == "2015-01-12"
    assert valeurs["Date de prise de service dans l'emploi"] == ""
    assert valeurs["Date de prise de service dans la fonction"] == "2024-06-01"
    agent = Agent.objects.get(matricule="349812K")
    assert agent.structure == "Service de la Solde"
    assert agent.prise_service_emploi is None
    assert agent.localisation == "Plateau, Abidjan"

    invalide = {**saisie, "prise_service_ministere": "32/13/2020"}
    rejet = api.patch("/api/v1/agents/349812K/", invalide, format="json", **auth)
    assert rejet.status_code == 400
    assert Agent.objects.get(matricule="349812K").situation.startswith("En ")


def test_telecharger_acte_mis_a_disposition(api):
    from personnel.models import Acte

    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    valide = Acte.objects.get(reference="2015-0042/MFPMA")
    anonyme = api.get(f"/api/v1/agents/349812K/actes/{valide.id}/")
    assert anonyme.status_code == 401
    pdf = api.get(f"/api/v1/agents/349812K/actes/{valide.id}/", **auth)
    assert pdf.status_code == 200
    assert pdf["Content-Type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert b"2015-0042/MFPMA" in pdf.content

    en_instruction = Acte.objects.get(reference="2026-0231/MPEEP")
    refuse = api.get(f"/api/v1/agents/394812H/actes/{en_instruction.id}/", **auth)
    assert refuse.status_code == 403


def test_depot_et_archive_des_pieces(api, settings, tmp_path):
    import io
    import zipfile

    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import PieceJointe

    settings.MEDIA_ROOT = tmp_path
    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    avant = PieceJointe.objects.filter(agent__matricule="349812K").count()
    fichier = SimpleUploadedFile("cni.pdf", b"%PDF-1.4 piece de test", content_type="application/pdf")
    depot = api.post(
        "/api/v1/agents/349812K/pieces/",
        {"intitule": "CNI", "categorie": "CNI", "fichier": fichier},
        format="multipart",
        **auth,
    )
    assert depot.status_code == 201
    assert PieceJointe.objects.filter(agent__matricule="349812K", intitule="CNI").count() == 1
    assert any(piece["intitule"] == "CNI" for piece in depot.json()["pieces"])

    hors_liste = api.post(
        "/api/v1/agents/349812K/pieces/",
        {"intitule": "Arrêté d'avancement", "categorie": "Actes de carrière", "fichier": SimpleUploadedFile("acte.pdf", b"%PDF-1.4", content_type="application/pdf")},
        format="multipart",
        **auth,
    )
    assert hors_liste.status_code == 400

    refuse = api.post(
        "/api/v1/agents/349812K/pieces/",
        {"intitule": "Script", "categorie": "Autre", "fichier": SimpleUploadedFile("note.exe", b"MZ", content_type="application/octet-stream")},
        format="multipart",
        **auth,
    )
    assert refuse.status_code == 400
    assert PieceJointe.objects.filter(agent__matricule="349812K").count() == avant + 1

    anonyme = api.get("/api/v1/agents/349812K/pieces/archive/")
    assert anonyme.status_code == 401
    archive = api.get("/api/v1/agents/349812K/pieces/archive/", **auth)
    assert archive.status_code == 200
    assert archive["Content-Type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(archive.content)) as zipf:
        noms = zipf.namelist()
    assert "manifeste.xlsx" in noms
    assert any(nom.endswith(".pdf") for nom in noms)


def _token(api) -> str:
    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    return login.json()["token"]


def test_dossier_agent_expose_tous_les_onglets(api):
    body = api.get("/api/v1/agents/349812K/", HTTP_AUTHORIZATION=f"Token {_token(api)}").json()
    for onglet in ("evaluations", "absences", "prestations", "formations", "pieces", "visas"):
        assert onglet in body
    assert len(body["evaluations"]) == 3
    assert len(body["visas"]) == 3
    # Les congés annuels 2026 détaillés totalisent les jours consommés.
    pris_2026 = sum(a["jours"] for a in body["absences"] if a["nature"] == "Congé annuel")
    assert pris_2026 == body["conges"]["consommes"]
    assert body["coordonnees"]["courriel"].endswith(".ci")


def test_projection_de_carriere():
    from datetime import date

    from personnel.models import Agent
    from personnel.present import projection

    call_command("seed_demo")
    agent = Agent.objects.get(matricule="349812K")
    # Dernier avancement validé au 1er janvier 2024 : échelon 4 deux ans plus tard.
    resultat = projection(agent, aujourd_hui=date(2025, 6, 1))
    assert resultat["prochain_echelon"] == 4
    assert resultat["date_prochain_echelon"] == "2026-01-01"
    assert resultat["age_limite"] == 65  # grade A4
    # Né le 14/06/1978 : 65 ans en 2043, départ groupé au 31 décembre de cette année.
    assert resultat["date_radiation"] == "2043-12-31"


def test_carrieres_mouvements_et_alertes(api):
    body = api.get("/api/v1/carrieres/", HTTP_AUTHORIZATION=f"Token {_token(api)}").json()
    assert len(body["lignes"]) >= 5
    assert body["mouvements"]
    assert body["alertes"][0]["risque"] == "eleve"
    assert body["pyramide"]


def test_notifications_du_drh(api):
    from personnel.models import Notification

    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    body = api.get("/api/v1/notifications/", **auth).json()
    # Le jeu de démonstration fixe le nombre de non-lues : le test le relit plutôt que de le recopier.
    attendues = Notification.objects.filter(destinataire__username="DRH-2018-044", lue=False).count()
    assert attendues >= 2
    assert body["non_lues"] == attendues
    premiere = body["notifications"][0]
    assert premiere["lue"] is False  # les non-lues d'abord

    api.post(f"/api/v1/notifications/{premiere['id']}/lue/", **auth)
    assert api.get("/api/v1/notifications/", **auth).json()["non_lues"] == attendues - 1

    assert api.post("/api/v1/notifications/tout-lu/", **auth).json()["marquees"] == attendues - 1
    assert api.get("/api/v1/notifications/", **auth).json()["non_lues"] == 0


def test_notification_d_un_autre_utilisateur_introuvable(api):
    from django.contrib.auth.models import User

    from personnel.models import Notification

    autre = User.objects.create_user("autre", password="x")
    cible = Notification.objects.filter(destinataire__username="DRH-2018-044").first()
    api.force_authenticate(autre)
    assert api.post(f"/api/v1/notifications/{cible.id}/lue/").status_code == 404


# --- Actions du DRH -----------------------------------------------------------


def _auth(api) -> dict:
    return {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}


def _non_lues(api, auth) -> int:
    return api.get("/api/v1/notifications/", **auth).json()["non_lues"]


def test_apposer_un_visa_rend_l_acte_executoire(api, tmp_path, settings):
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Acte, VisaDossier, VisaEnAttente

    settings.MEDIA_ROOT = tmp_path
    auth = _auth(api)
    visa = VisaEnAttente.objects.get(agent__matricule="394812H")
    avant = _non_lues(api, auth)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )

    # Sans image de signature, le visa ne part pas : le document qui circule doit porter la signature.
    refus = api.post(f"/api/v1/visas/{visa.id}/decision/", {"decision": "visa"}, format="json", **auth)
    assert refus.status_code == 409

    signature = SimpleUploadedFile("signature.png", png, content_type="image/png")
    depot = api.post("/api/v1/me/signature/", {"fichier": signature}, format="multipart", **auth)
    assert depot.status_code == 200
    assert depot.json()["signature_url"].startswith("/sigrh/media/")

    reponse = api.post(f"/api/v1/visas/{visa.id}/decision/", {"decision": "visa"}, format="json", **auth)
    assert reponse.status_code == 200
    assert reponse.json()["reference"].startswith("MPEEP-")
    assert reponse.json()["signature"].startswith("/sigrh/media/")
    acte = Acte.objects.get(reference="2026-0231/MPEEP")
    # L'accord autorise le papier à en-tête ; le droit n'est pas encore ouvert.
    assert acte.statut == Acte.Statut.ACCORDE
    fiche = next(item for item in api.get(f"/api/v1/agents/{visa.agent.matricule}/", **auth).json()["actes"] if item["id"] == acte.id)
    assert fiche["signatures"] and fiche["signatures"][0]["signature_url"].startswith("/sigrh/media/")
    assert fiche["scan_url"] == ""
    assert VisaDossier.objects.get(agent=visa.agent, ordre=2).avis == "Visa apposé"
    assert _non_lues(api, auth) == avant + 1
    file = api.get("/api/v1/dashboard/", **auth).json()["visas"]
    assert visa.id not in [item["id"] for item in file]
    assert api.post(f"/api/v1/visas/{visa.id}/decision/", {"decision": "visa"}, format="json", **auth).status_code == 409

    scan = SimpleUploadedFile("entete.png", png, content_type="image/png")
    verse = api.post(f"/api/v1/actes/{acte.id}/scan/", {"fichier": scan}, format="multipart", **auth)
    assert verse.status_code == 200
    acte.refresh_from_db()
    assert acte.statut == Acte.Statut.VALIDE
    assert acte.scan
    fiche = next(item for item in verse.json()["actes"] if item["id"] == acte.id)
    assert fiche["scan_url"].startswith("/sigrh/media/")


def test_decision_de_visa_inconnue(api):
    from personnel.models import VisaEnAttente

    visa = VisaEnAttente.objects.first()
    reponse = api.post(f"/api/v1/visas/{visa.id}/decision/", {"decision": "peut-etre"}, format="json", **_auth(api))
    assert reponse.status_code == 400


def test_transmettre_un_avancement_le_place_dans_la_file_du_drh(api):
    from personnel.models import LigneAvancement

    auth = _auth(api)
    ligne = LigneAvancement.objects.get(agent__matricule="318490K")
    file_avant = len(api.get("/api/v1/dashboard/", **auth).json()["visas"])

    reponse = api.post(f"/api/v1/avancements/{ligne.id}/decision/", {"decision": "transmettre"}, format="json", **auth)
    assert reponse.json()["statut"] == "Transmis à la signature"
    file = api.get("/api/v1/dashboard/", **auth).json()["visas"]
    assert len(file) == file_avant + 1

    # Boucle complète : le visa créé se vise depuis la file, avec la signature déposée.
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    api.post(
        "/api/v1/me/signature/",
        {"fichier": SimpleUploadedFile("signature.png", png, content_type="image/png")},
        format="multipart",
        **auth,
    )
    nouveau = next(item for item in file if item["agent"]["matricule"] == "318490K")
    assert "J-2" in nouveau["echeance"]
    assert api.post(f"/api/v1/visas/{nouveau['id']}/decision/", {"decision": "visa"}, format="json", **auth).status_code == 200
    assert api.post(f"/api/v1/avancements/{ligne.id}/decision/", {"decision": "renvoyer"}, format="json", **auth).status_code == 409


def test_signer_le_lot_fait_avancer_les_demandes(api, tmp_path, settings):
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    auth = _auth(api)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    assert api.post("/api/v1/demandes/signer-lot/", **auth).status_code == 409
    api.post(
        "/api/v1/me/signature/",
        {"fichier": SimpleUploadedFile("signature.png", png, content_type="image/png")},
        format="multipart",
        **auth,
    )
    from personnel.models import Demande

    a_signer = Demande.objects.filter(etape__startswith="Étape 4").exclude(etape__icontains="papier").count()
    reponse = api.post("/api/v1/demandes/signer-lot/", **auth)
    assert a_signer >= 2 and reponse.json()["signees"] == a_signer
    circuits = api.get("/api/v1/circuits/", **auth).json()
    assert not [d for d in circuits["demandes"] if d["etape"].startswith("Étape 4") and "papier" not in d["etape"]]
    assert api.post("/api/v1/demandes/signer-lot/", **auth).status_code == 409
    dossier = api.get("/api/v1/agents/288103A/", **auth).json()
    demande = next(item for item in dossier["demandes"] if item["reference"] == "DM-2026-0847")
    visa = next(item for item in demande["visas"] if item["ordre"] == 4)
    assert visa["avis"] == "Accord acquis"
    assert visa["titulaire"] == "Kouamé N'Dri"
    assert visa["reference"].startswith("MPEEP-")
    assert "papier à en-tête" in visa["commentaire"]
    # Le visa garde sa propre copie de la signature : la remplacer ensuite ne l'efface pas.
    assert visa["signature_url"]
    api.post(
        "/api/v1/me/signature/",
        {"fichier": SimpleUploadedFile("nouvelle.png", png, content_type="image/png")},
        format="multipart",
        **auth,
    )
    from personnel.models import VisaDemande

    copie = VisaDemande.objects.get(demande__reference="DM-2026-0847", ordre=4).signature
    assert copie.storage.exists(copie.name)


def test_les_visas_de_la_demande_portent_le_commentaire(api):
    auth = _auth(api)
    dossier = api.get("/api/v1/agents/476112P/", **auth).json()
    demande = next(item for item in dossier["demandes"] if item["reference"] == "DM-2026-0852")
    assert [visa["avis"] for visa in demande["visas"]] == [
        "Déposée",
        "Favorable",
        "Complément requis",
        "En attente",
        "En attente",
    ]
    assert demande["visas"][2]["commentaire"] == "Facture normalisée manquante"
    assert demande["visas"][1]["titulaire"]
    assert demande["visas"][2]["date"] is None


def test_registres_de_carriere(api):
    anonyme = api.get("/api/v1/carrieres/registres/")
    assert anonyme.status_code == 401
    auth = _auth(api)
    body = api.get("/api/v1/carrieres/registres/", **auth).json()
    assert body["agents"]
    assert body["absences"]
    agent = next(item for item in body["agents"] if item["matricule"] == "349812K")
    assert agent["conges"]["reliquat"] == 18
    assert agent["radiation"]["date_radiation"]
    assert any(item["nature"] == "Congé annuel" for item in body["absences"])


def test_publier_mouvements_et_generer_tableau(api):
    auth = _auth(api)
    assert api.post("/api/v1/mouvements/publier/", **auth).json()["publies"] == 3
    assert api.post("/api/v1/mouvements/publier/", **auth).status_code == 409
    resultat = api.post("/api/v1/avancements/generer/", **auth).json()
    assert resultat["certifiees"] == 8 and resultat["reservees"] == 2
    tableau = api.get("/api/v1/avancements/export/", **auth)
    assert tableau.status_code == 200
    assert tableau["Content-Type"] == "application/pdf"
    assert tableau.content.startswith(b"%PDF")
    assert b"318490K" in tableau.content
    assert "tableau-avancement-" in tableau["Content-Disposition"]


# --- Messagerie interne -------------------------------------------------------


def _connexion(api, matricule: str) -> dict:
    token = api.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    return {"HTTP_AUTHORIZATION": f"Token {token}"}


def test_messagerie_non_lus_envoi_et_lecture(api):
    drh = _connexion(api, "DRH-2018-044")
    liste = api.get("/api/v1/messagerie/conversations/", **drh).json()
    assert liste["non_lus"] == 2
    fil = next(c for c in liste["conversations"] if c["interlocuteurs"][0]["matricule"] == "394812H")
    assert fil["non_lus"] == 1 and fil["groupe"] is False

    # Le DRH lit puis répond ; l'agent voit la réponse comme non lue.
    api.post(f"/api/v1/messagerie/conversations/{fil['id']}/lu/", **drh)
    assert api.get("/api/v1/messagerie/conversations/", **drh).json()["non_lus"] == 1
    envoye = api.post(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", {"texte": "Visa apposé ce matin."}, format="json", **drh)
    assert envoye.status_code == 201 and envoye.json()["de_moi"] is True

    agent = _connexion(api, "394812H")
    cote_agent = api.get("/api/v1/messagerie/conversations/", **agent).json()
    assert cote_agent["non_lus"] == 1
    messages = api.get(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", **agent).json()["messages"]
    assert messages[-1]["texte"] == "Visa apposé ce matin." and messages[-1]["de_moi"] is False


def test_messagerie_confidentialite_et_validations(api):
    drh = _connexion(api, "DRH-2018-044")
    fil = api.get("/api/v1/messagerie/conversations/", **drh).json()["conversations"][0]
    # Un agent extérieur à la conversation ne peut ni la lire ni y écrire.
    intrus = _connexion(api, "340188P")
    assert api.get(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", **intrus).status_code == 404
    assert api.post(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", {"texte": "x"}, format="json", **intrus).status_code == 404
    assert api.post(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", {"texte": "   "}, format="json", **drh).status_code == 400
    assert api.post(f"/api/v1/messagerie/conversations/{fil['id']}/messages/", {"texte": "a" * 2001}, format="json", **drh).status_code == 400


def test_bulletin_et_accuse_de_notation(api):
    auth = _auth(api)
    bulletin = api.get("/api/v1/agents/340188P/notations/bulletin/", **auth)
    assert bulletin.status_code == 200
    assert bulletin.content.startswith(b"%PDF")
    assert 'filename="notations-340188P.pdf"' in bulletin["Content-Disposition"]

    dossier = api.get("/api/v1/agents/340188P/", **auth).json()
    assert len(dossier["evaluations"]) == 3
    ouverte = next((item for item in dossier["evaluations"] if "sign" not in item["statut"].lower()), None)
    if ouverte is None:
        refus = api.post(f"/api/v1/agents/340188P/notations/{dossier['evaluations'][0]['id']}/accuser/", **auth)
        assert refus.status_code == 409
        return
    accuse = api.post(f"/api/v1/agents/340188P/notations/{ouverte['id']}/accuser/", **auth)
    assert accuse.status_code == 200
    signee = next(item for item in accuse.json()["evaluations"] if item["id"] == ouverte["id"])
    assert signee["statut"] == "Signée par l'agent"
    second = api.post(f"/api/v1/agents/340188P/notations/{ouverte['id']}/accuser/", **auth)
    assert second.status_code == 409


def test_types_actes_geres(api):
    auth = _auth(api)
    types = api.get("/api/v1/agents/340188P/", **auth).json()["types_actes"]
    assert [item["libelle"] for item in types] == [
        "Arrêté de nomination",
        "Certificate de première prise de service",
        "Cessation",
        "Certificat de prise de service",
        "Acte de nomination dans une fonction",
        "CV",
        "Extrait de naissance",
        "CNI",
    ]


def test_inscription_formation_ouverte_puis_notification(api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Notification, SessionFormation

    auth = _auth(api)
    dossier = api.get("/api/v1/agents/340188P/", **auth).json()
    assert [item["code"] for item in dossier["sessions_formations"] if item["type"] == "PREP"] == ["prep-admin", "prep-redacteur"]
    types = {item["code"]: item for item in dossier["types_formations"]}
    assert types["PREP"]["piece_requise"] is True
    assert types["PREP"]["piece_libelle"] == "Document d'inscription au concours"
    assert all(not item["piece_requise"] for code, item in types.items() if code != "PREP")

    SessionFormation.objects.filter(code="spec-controle").update(ouverte=False)
    fermee = api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "spec-controle"}, format="json", **auth)
    assert fermee.status_code == 400
    inconnue = api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "autre"}, format="json", **auth)
    assert inconnue.status_code == 400
    sans_piece = api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "prep-admin"}, format="json", **auth)
    assert sans_piece.status_code == 400

    fichier = SimpleUploadedFile("inscription.pdf", b"%PDF-1.4 inscription", content_type="application/pdf")
    depot = api.post(
        "/api/v1/agents/340188P/formations/inscription/",
        {"code": "prep-admin", "fichier": fichier},
        format="multipart",
        **auth,
    )
    assert depot.status_code == 201
    demande = next(item for item in depot.json()["demandes"] if "administrateur civil" in item["nature"])
    assert demande["categorie"] == "formation"
    assert demande["etape"].startswith("Étape 2")
    assert api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "prep-admin"}, format="json", **auth).status_code == 400
    # Un autre module ouvert (carr-fonction, en cours, est fermé aux inscriptions).
    assert api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "perf-pilotage"}, format="json", **auth).status_code == 201

    reference = demande["reference"]
    notifiee = False
    etape = ""
    for _ in range(4):
        visa = api.post(f"/api/v1/demandes/{reference}/valider/", format="json", **auth)
        assert visa.status_code == 200
        notifiee = visa.json()["notifiee"]
        etape = visa.json()["etape"]
        if notifiee:
            break
    assert notifiee
    assert etape.startswith("Étape 5")
    message = Notification.objects.filter(destinataire__username="340188P", titre="Prise en compte pour une formation").latest("id").message
    assert "en compte" in message
    assert "Préparation" in message


def test_types_de_formation(api):
    auth = _auth(api)
    types = api.get("/api/v1/agents/340188P/", **auth).json()["types_formations"]
    assert [item["libelle"] for item in types] == [
        "Cycles de Préparation aux concours professionnels",
        "Cycles et stage de formation d'accompagnement de carrière",
        "Cycles et stage de formation catégorielle",
        "Cycles, séminaire et stage de perfectionnement",
        "Cycles et stage de spécialisation",
    ]
    assert types[0]["publics"] == ["Fonctionnaires candidats"]
    assert types[1]["publics"] == [
        "Fonctionnaires admis aux concours professionnel bénéficiaires",
        "Fonctionnaires nommés à un poste de responsabilité",
    ]
    assert types[2]["publics"] == ["Fonctionnaires admis aux concours professionnel bénéficiaires"]
    assert types[3]["publics"] == ["Fonctionnaires bénéficiaires"]
    assert types[4]["publics"] == ["Fonctionnaires bénéficiaires"]


def test_types_de_fin_de_carriere(api):
    auth = _auth(api)
    types = api.get("/api/v1/carrieres/types-fin-carriere/", **auth).json()
    assert [item["libelle"] for item in types] == [
        "Démission",
        "Licenciement",
        "Révocation",
        "Admission à la retraite",
        "Décès",
    ]


def test_depot_de_conge_entre_dans_le_circuit(api):
    auth = _auth(api)
    incomplet = api.post("/api/v1/agents/340188P/conges/demande/", {}, format="json", **auth)
    assert incomplet.status_code == 400
    inverse = api.post(
        "/api/v1/agents/340188P/conges/demande/",
        {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-05-18", "fin": "2026-05-04", "interim": "KOFFI Yao Christian"},
        format="json",
        **auth,
    )
    assert inverse.status_code == 400
    depot = api.post(
        "/api/v1/agents/340188P/conges/demande/",
        {
            "type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)",
            "debut": "2026-05-04",
            "fin": "2026-05-18",
            "interim": "KOFFI Yao Christian",
            "observations": "Résidence à Bouaké",
        },
        format="json",
        **auth,
    )
    assert depot.status_code == 201
    demande = next(item for item in depot.json()["demandes"] if item["nature"].startswith("Congé annuel (14 j)"))  # week-ends compris
    assert demande["categorie"] == "conge"
    assert demande["etape"].startswith("Étape 2")
    assert demande["visas"][0]["avis"] == "Déposée"
    assert "KOFFI Yao Christian" in demande["visas"][0]["commentaire"]
    assert demande["visas"][1]["avis"] == "En attente"
    # Requête, deux visas en ligne (N+1, puis RH ou sous-direction du personnel) et les huit étapes de l'acte papier.
    assert len(demande["visas"]) == 11
    assert [v["instance"] for v in demande["visas"]][2] == "Visa RH ou sous-direction du personnel"


def test_types_de_conges(api):
    auth = _auth(api)
    types = api.get("/api/v1/agents/340188P/", **auth).json()["types_conges"]
    assert [item["libelle"] for item in types] == [
        "Congé annuel",
        "Congé de maternité",
        "Congé de paternité",
        "Congé parental",
        "Congé de maladie",
    ]
    assert [item["libelle"] for item in types[-1]["enfants"]] == [
        "Congé de maladie de courte durée",
        "Congé de maladie de longue durée",
    ]
    assert types[0]["enfants"] == []


def test_dossier_conges_vient_de_la_base(api):
    auth = _auth(api)
    dossier = api.get("/api/v1/agents/340188P/", **auth).json()
    assert dossier["conges"]["reliquat"] == dossier["conges"]["acquis"] - dossier["conges"]["consommes"]
    assert dossier["conges"]["report"] == 0
    assert dossier["conges"]["autorisations"] == 10
    assert dossier["presence"]["quorum"] == 65
    assert dossier["presence"]["membres"][0]["vous"] is True
    assert dossier["presence"]["membres"][0]["nom"].startswith("ADJOUMANI")
    assert all("notifi" in item["etape"].lower() or "étape 5" in item["etape"].lower() for item in dossier["demandes"] if item["categorie"] == "conge")
    ouverte = api.get("/api/v1/agents/288103A/", **auth).json()
    conge = next(item for item in ouverte["demandes"] if item["categorie"] == "conge")
    assert "Étape 4" in conge["etape"]
    assert len(conge["visas"]) == 5


def test_releve_de_conges(api):
    auth = _auth(api)
    releve = api.get("/api/v1/agents/340188P/conges/releve/", **auth)
    assert releve.status_code == 200
    assert releve.content.startswith(b"%PDF")
    assert 'filename="conges-340188P.pdf"' in releve["Content-Disposition"]


def test_dossier_social_vient_de_la_base(api):
    auth = _auth(api)
    dossier = api.get("/api/v1/agents/340188P/", **auth).json()
    social = dossier["social"]
    assert social["cmu"]
    assert not {"traitement_brut", "cotisations", "solde_nette", "quotite", "marge"} & set(social)
    assert social["enveloppe"]["allouee"] == 120_000_000
    assert social["enveloppe"]["engagee"] == 72_800_000
    assert social["enveloppe"]["ligne"] == "7412-Action-Soc"
    assert social["enveloppe"]["reliquat"] == 47_200_000
    assert isinstance(social["ayants_droit"], list)
    assert any(item["code"] == "secours-deces" for item in social["dispositifs"])


def test_rapport_social(api):
    auth = _auth(api)
    rapport = api.get("/api/v1/agents/340188P/social/rapport/", **auth)
    assert rapport.status_code == 200
    assert rapport.content.startswith(b"%PDF")
    assert 'filename="social-340188P.pdf"' in rapport["Content-Disposition"]


def test_photo_de_profil_de_l_agent(api, tmp_path, settings):
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    auth = _auth(api)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    vide = api.get("/api/v1/agents/340188P/", **auth)
    assert vide.status_code == 200
    assert vide.json()["photo_url"] == ""
    dossier_sans_photo = api.get("/api/v1/agents/340188P/dossier/", **auth)
    assert dossier_sans_photo.status_code == 200

    refuse = api.post("/api/v1/agents/340188P/photo/", {}, format="multipart", **auth)
    assert refuse.status_code == 400

    depot = api.post(
        "/api/v1/agents/340188P/photo/",
        {"fichier": SimpleUploadedFile("portrait.png", png, content_type="image/png")},
        format="multipart",
        **auth,
    )
    assert depot.status_code == 200
    assert depot.json()["photo_url"].startswith("/sigrh/media/")
    session = api.post("/api/v1/auth/login/", {"matricule": "340188P", "password": "Sigrh-Dev-2026"}, format="json")
    assert session.status_code == 200
    assert session.json()["user"]["photo_url"] == depot.json()["photo_url"]
    portrait = api.get(depot.json()["photo_url"])
    assert portrait.status_code == 200
    assert b"".join(portrait.streaming_content).startswith(b"\x89PNG")
    assert api.get("/api/v1/agents/", **auth).json()
    trouve = next(agent for agent in api.get("/api/v1/agents/", **auth).json() if agent["matricule"] == "340188P")
    assert trouve["photo_url"].split("?")[0].endswith(".png")
    dossier_avec_photo = api.get("/api/v1/agents/340188P/dossier/", **auth)
    assert dossier_avec_photo.status_code == 200
    assert dossier_avec_photo.content.count(b"/Subtype /Image") == dossier_sans_photo.content.count(b"/Subtype /Image") + 1


def test_photo_de_la_ministre_dans_les_parametres(api, tmp_path, settings):
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    auth = _auth(api)
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    assert api.get("/api/v1/public/accueil/").json()["photo_ministre_url"] == ""
    depart = api.get("/api/v1/parametres/", **auth).json()
    assert depart["photo_url"] == ""
    assert depart["peut_modifier"] is True
    assert depart["inactivite_minutes"] == 15
    assert depart["delais"] == {"visa_acte_jours": 2, "validation_hierarchie_jours": 3, "quorum_presence_pourcent": 65}
    assert depart["civilite"] == ""
    assert depart["nom"] == ""

    agent = api.post("/api/v1/auth/login/", {"matricule": "340188P", "password": "Sigrh-Dev-2026"}, format="json")
    assert agent.status_code == 200
    agent_auth = {"HTTP_AUTHORIZATION": f"Token {agent.json()['token']}"}
    refuse = api.post(
        "/api/v1/parametres/photo/",
        {"fichier": SimpleUploadedFile("portrait.png", png, content_type="image/png")},
        format="multipart",
        **agent_auth,
    )
    assert refuse.status_code == 403

    vide = api.post("/api/v1/parametres/photo/", {}, format="multipart", **auth)
    assert vide.status_code == 400
    texte = api.post(
        "/api/v1/parametres/photo/",
        {"fichier": SimpleUploadedFile("note.txt", b"pas une image", content_type="text/plain")},
        format="multipart",
        **auth,
    )
    assert texte.status_code == 400

    depot = api.post(
        "/api/v1/parametres/photo/",
        {"fichier": SimpleUploadedFile("portrait.png", png, content_type="image/png")},
        format="multipart",
        **auth,
    )
    assert depot.status_code == 200
    assert depot.json()["photo_url"].startswith("/sigrh/media/")
    assert api.get("/api/v1/public/accueil/").json()["photo_ministre_url"] == depot.json()["photo_url"]
    portrait = api.get(depot.json()["photo_url"])
    assert portrait.status_code == 200
    assert b"".join(portrait.streaming_content).startswith(b"\x89PNG")

    retire = api.delete("/api/v1/parametres/photo/retirer/", **auth)
    assert retire.status_code == 200
    assert retire.json()["photo_url"] == ""
    assert api.get("/api/v1/public/accueil/").json()["photo_ministre_url"] == ""

    refuse_nom = api.post(
        "/api/v1/parametres/identite/",
        {"civilite": "Madame", "nom": "Koné Mariétou"},
        format="json",
        **agent_auth,
    )
    assert refuse_nom.status_code == 403
    invalide = api.post("/api/v1/parametres/identite/", {"civilite": "Docteur", "nom": "Koné"}, format="json", **auth)
    assert invalide.status_code == 400
    identite = api.post(
        "/api/v1/parametres/identite/",
        {"civilite": "Madame", "nom": "  Koné Mariétou  "},
        format="json",
        **auth,
    )
    assert identite.status_code == 200
    assert identite.json()["civilite"] == "Madame"
    assert identite.json()["nom"] == "Koné Mariétou"
    assert identite.json()["matricule"] == "MINISTRE"
    from django.contrib.auth.models import User
    ministre = User.objects.get(username="MINISTRE")
    assert ministre.last_name == "Koné" and ministre.first_name == "Mariétou"
    assert ministre.profil.role == "Ministre" and ministre.profil.structure.niveau == "ministere" and ministre.profil.superieur_id is None
    refuse_delai = api.post("/api/v1/parametres/inactivite/", {"minutes": 30}, format="json", **agent_auth)
    assert refuse_delai.status_code == 403
    delai_invalide = api.post("/api/v1/parametres/inactivite/", {"minutes": 0}, format="json", **auth)
    assert delai_invalide.status_code == 400
    delai = api.post("/api/v1/parametres/inactivite/", {"minutes": 20}, format="json", **auth)
    assert delai.status_code == 200
    assert delai.json()["inactivite_minutes"] == 20
    refuse_delais = api.post(
        "/api/v1/parametres/delais/",
        {"visa_acte_jours": 5, "validation_hierarchie_jours": 7},
        format="json",
        **agent_auth,
    )
    assert refuse_delais.status_code == 403
    delais_invalides = api.post(
        "/api/v1/parametres/delais/",
        {"visa_acte_jours": 0, "validation_hierarchie_jours": 7},
        format="json",
        **auth,
    )
    assert delais_invalides.status_code == 400
    delais = api.post(
        "/api/v1/parametres/delais/",
        {"visa_acte_jours": 5, "validation_hierarchie_jours": 7},
        format="json",
        **auth,
    )
    assert delais.status_code == 200
    assert delais.json()["delais"] == {"visa_acte_jours": 5, "validation_hierarchie_jours": 7, "quorum_presence_pourcent": 65}
    assert api.get("/api/v1/public/couleurs/").json() == {"principale": "#FF8200", "accent": "#009A44"}
    refuse_couleurs = api.post("/api/v1/parametres/couleurs/", {"principale": "#112233", "accent": "#ddeeff"}, format="json", **agent_auth)
    assert refuse_couleurs.status_code == 403
    couleurs = api.post("/api/v1/parametres/couleurs/", {"principale": "#112233", "accent": "#ddeeff"}, format="json", **auth)
    assert couleurs.status_code == 403
    assert api.get("/api/v1/public/couleurs/").json() == {"principale": "#FF8200", "accent": "#009A44"}
    publique = api.get("/api/v1/public/accueil/").json()["ministre"]
    assert publique == {"civilite": "Madame", "nom": "Koné Mariétou"}
    efface = api.post("/api/v1/parametres/identite/", {"civilite": "", "nom": ""}, format="json", **auth)
    assert efface.status_code == 200
    assert efface.json()["civilite"] == ""
    assert efface.json()["nom"] == ""


def test_la_connexion_suit_les_parametres_admin(api, settings):
    from django.contrib.auth.models import User

    from personnel.connexion_admin import assurer_administrateur
    from personnel.models import ParametresMinistere

    settings.CONNEXION_OUVERTE = False
    settings.ADMIN_MATRICULE = ""
    settings.ADMIN_MOT_DE_PASSE = ""
    ParametresMinistere.objects.update_or_create(pk=1, defaults={"connexion_active": False, "admin_matricule": ""})
    ferme = api.get("/api/v1/public/connexion/")
    assert ferme.status_code == 200
    assert ferme.json()["active"] is False
    compte = api.post(
        "/api/v1/auth/login/",
        {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    assert compte.status_code == 200

    settings.ADMIN_MATRICULE = "ADM-2026-001"
    settings.ADMIN_MOT_DE_PASSE = "Cabinet-Admin-2026"
    settings.ADMIN_NOM = "Koné"
    settings.ADMIN_PRENOMS = "Awa"
    settings.ADMIN_FONCTION = "Administrateur"
    assurer_administrateur()
    ouverte = api.get("/api/v1/public/connexion/")
    assert ouverte.json()["active"] is True
    login = api.post(
        "/api/v1/auth/login/",
        {"matricule": "ADM-2026-001", "password": "Cabinet-Admin-2026"},
        format="json",
    )
    assert login.status_code == 200
    auth = {"HTTP_AUTHORIZATION": f"Token {login.json()['token']}"}
    session = api.get("/api/v1/me/", **auth).json()
    assert session["administrateur"] is True
    assert session["acces"]["fonctions"]["Statistiques & RBAC|Paramètres"] == "validation"
    assert session["acces"]["fonctions"]["Statistiques & RBAC|Habilitations"] == "validation"
    annuaire = api.get("/api/v1/utilisateurs/", **auth).json()
    assert annuaire["administrateur"] is True
    assert "ADM-2026-001" not in {item["matricule"] for item in annuaire["utilisateurs"]}
    admin = User.objects.select_related("profil").get(username="ADM-2026-001")
    assert admin.profil.role == "Administrateur"
    assert admin.profil.structure_id is None
    assert admin.profil.superieur_id is None
    assert api.patch("/api/v1/utilisateurs/ADM-2026-001/", {"nom": "Koné"}, format="json", **auth).status_code == 400
    agent = api.post("/api/v1/auth/login/", {"matricule": "340188P", "password": "Sigrh-Dev-2026"}, format="json")
    assert api.post(
        "/api/v1/parametres/connexion/",
        {"matricule": "ADM-2026-001", "nom": "Koné", "prenoms": "Awa", "fonction": "Administrateur", "mot_de_passe": "Autre-Passe-2026", "confirmation": "Autre-Passe-2026"},
        format="json",
        **{"HTTP_AUTHORIZATION": f"Token {agent.json()['token']}"},
    ).status_code == 403

    enregistre = api.post(
        "/api/v1/parametres/connexion/",
        {
            "matricule": "ADM-2026-002",
            "nom": "Koné",
            "prenoms": "Awa",
            "fonction": "Administrateur général",
            "mot_de_passe": "Autre-Passe-2026",
            "confirmation": "Autre-Passe-2026",
        },
        format="json",
        **auth,
    )
    assert enregistre.status_code == 200
    assert enregistre.json()["connexion"]["matricule"] == "ADM-2026-002"
    assert api.post(
        "/api/v1/auth/login/",
        {"matricule": "ADM-2026-001", "password": "Cabinet-Admin-2026"},
        format="json",
    ).status_code == 401
    suivant = api.post(
        "/api/v1/auth/login/",
        {"matricule": "ADM-2026-002", "password": "Autre-Passe-2026"},
        format="json",
    )
    assert suivant.status_code == 200
    assert User.objects.filter(username="ADM-2026-002", last_name="Koné").exists()

    settings.ADMIN_MATRICULE = "ADM-2026-001"
    settings.ADMIN_MOT_DE_PASSE = "Cabinet-Admin-2026"
    assurer_administrateur()
    assert User.objects.filter(username="ADM-2026-002").exists()
    assert not User.objects.filter(username="ADM-2026-001").exists()


def test_configurer_un_circuit_et_l_attribuer(api):
    auth = _auth(api)
    vide = api.get("/api/v1/circuits/configuration/", **auth).json()
    assert vide["circuits"] == []
    assert [item["role"] for item in vide["roles"]] == [
        "Chef de service",
        "Sous directeur",
        "Directeur",
        "Directeur général",
        "Ministre",
        "Courrier",
    ]
    assert "Congé annuel" in [item["libelle"] for item in vide["elements"]["conges"]]
    assert "Congé de maternité" in [item["libelle"] for item in vide["elements"]["conges"]]
    assert "Autorisation d'absence (événement familial)" in [item["libelle"] for item in vide["elements"]["absences"]]

    refuse = api.post("/api/v1/circuits/configuration/", {"nom": "Sans étape", "etapes": []}, format="json", **auth)
    assert refuse.status_code == 400

    cree = api.post(
        "/api/v1/circuits/configuration/",
        {
            "nom": "Circuit maternité",
            "etapes": [
                {"instance": "Chef de service", "fonction": "Avis hiérarchique"},
                {"instance": "Sous directeur", "fonction": "Contrôle de légalité"},
            ],
            "attributions": [
                {"famille": "conge", "code": "conge-maternite"},
                {"famille": "absence", "code": "evenement-familial"},
            ],
        },
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    corps = cree.json()
    assert [etape["instance"] for etape in corps["etapes"]] == ["Chef de service", "Sous directeur"]
    assert {item["libelle"] for item in corps["attributions"]} == {
        "Congé de maternité",
        "Autorisation d'absence (événement familial)",
    }

    deplace = api.post(
        "/api/v1/circuits/configuration/",
        {
            "nom": "Circuit parental",
            "etapes": [{"instance": "Directeur", "fonction": "Visa unique"}],
            "attributions": [{"famille": "conge", "code": "conge-maternite"}],
        },
        format="json",
        **auth,
    )
    assert deplace.status_code == 201
    config = api.get("/api/v1/circuits/configuration/", **auth).json()
    maternite = next(item for item in config["elements"]["conges"] if item["code"] == "conge-maternite")
    assert maternite["circuit_id"] == deplace.json()["id"]
    familial = next(item for item in config["elements"]["absences"] if item["code"] == "evenement-familial")
    assert familial["circuit_id"] == corps["id"]

    depot = api.post(
        "/api/v1/agents/340188P/conges/demande/",
        {
            "type": "conge-maternite",
            "debut": "2026-06-01",
            "fin": "2026-06-05",
            "interim": "KOFFI Yao Christian",
        },
        format="json",
        **auth,
    )
    assert depot.status_code == 201
    demande = next(item for item in depot.json()["demandes"] if item["nature"].startswith("Congé de maternité"))
    assert demande["etape"] == "Étape 2 : Supérieur hiérarchique"
    # Le circuit configuré donne le premier visa (le N+1) ; l'équipe RH vise ensuite, puis l'acte suit son parcours papier.
    assert [visa["instance"] for visa in demande["visas"]][:3] == ["Requête déposée", "Supérieur hiérarchique", "Visa RH ou sous-direction du personnel"]
    assert demande["visas"][1]["titulaire"] == "Kouamé N'Dri"

    annuel = api.post(
        "/api/v1/agents/340188P/conges/demande/",
        {
            "type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)",
            "debut": "2026-07-06",
            "fin": "2026-07-10",
            "interim": "KOFFI Yao Christian",
        },
        format="json",
        **auth,
    )
    assert annuel.status_code == 201
    sans_circuit = next(item for item in annuel.json()["demandes"] if item["nature"].startswith("Congé annuel"))
    assert len(sans_circuit["visas"]) == 11  # requête, N+1, RH et les huit étapes de l'acte

    assert api.delete(f"/api/v1/circuits/configuration/{deplace.json()['id']}/", **auth).status_code == 409  # un circuit actif ne se supprime pas : on le désactive d'abord
    retrait = api.patch(f"/api/v1/circuits/configuration/{deplace.json()['id']}/", {"actif": False}, format="json", **auth)
    assert retrait.status_code == 200 and retrait.json()["actif"] is False
    apres = api.get("/api/v1/circuits/configuration/", **auth).json()
    rendu = next(item for item in apres["elements"]["conges"] if item["code"] == "conge-maternite")
    assert rendu["circuit_id"] is None
    # Réactivé, le circuit reprend ses attributions.
    assert api.patch(f"/api/v1/circuits/configuration/{deplace.json()['id']}/", {"actif": True}, format="json", **auth).status_code == 200
    reactive = api.get("/api/v1/circuits/configuration/", **auth).json()
    assert next(item for item in reactive["elements"]["conges"] if item["code"] == "conge-maternite")["circuit_id"] == deplace.json()["id"]


def test_messagerie_nouvelle_conversation_et_annuaire(api):
    drh = _connexion(api, "DRH-2018-044")
    annuaire = api.get("/api/v1/messagerie/annuaire/?q=adjou", **drh).json()
    assert [p["matricule"] for p in annuaire] == ["340188P"]
    assert "DRH-2018-044" not in [p["matricule"] for p in api.get("/api/v1/messagerie/annuaire/", **drh).json()]

    premiere = api.post("/api/v1/messagerie/conversations/", {"destinataire": annuaire[0]["id"]}, format="json", **drh).json()
    seconde = api.post("/api/v1/messagerie/conversations/", {"destinataire": annuaire[0]["id"]}, format="json", **drh).json()
    assert premiere["id"] == seconde["id"]  # l'échange à deux est retrouvé, pas dupliqué
    # L'échange existant avec KOUASSI est réutilisé aussi.
    kouassi = api.get("/api/v1/messagerie/annuaire/?q=kouassi", **drh).json()[0]
    existante = api.post("/api/v1/messagerie/conversations/", {"destinataire": kouassi["id"]}, format="json", **drh).json()
    assert existante["dernier_message"] is not None


def test_dotation_et_expression_des_besoins(api):
    auth = _auth(api)
    page = api.get("/api/v1/dotation/", **auth)
    assert page.status_code == 200
    corps = page.json()
    # L'effectif se compte dans le registre des agents : aucun chiffre figé.
    assert corps["effectif"] == sum(branche["effectif"] for branche in corps["branches"])
    from personnel.models import Agent

    assert 0 < corps["effectif"] <= Agent.objects.count()
    assert corps["plafond"] == corps["effectif"] + sum(branche["besoins"] for branche in corps["branches"])
    assert all(branche["plafond"] == branche["effectif"] + branche["besoins"] for branche in corps["branches"])
    assert len(corps["demandes"]) == 4
    assert "masse_salariale" not in corps
    assert "economie" not in corps

    refuse = api.post("/api/v1/dotation/plans/", {"poste": ""}, format="json", **auth)
    assert refuse.status_code == 400
    assert any(item["libelle"] == "Agents administratifs" for item in corps["postes"])
    inconnu = api.post(
        "/api/v1/dotation/plans/",
        {
            "entite": "drh",
            "direction": "Direction des Ressources Humaines",
            "poste": "Géologue de réservoir",
            "nature": "affectation",
            "impact": 1,
        },
        format="json",
        **auth,
    )
    assert inconnu.status_code == 400

    cree = api.post(
        "/api/v1/dotation/plans/",
        {
            "entite": "drh",
            "direction": "Direction des Ressources Humaines",
            "poste": "Agents administratifs",
            "nature": "affectation",
            "impact": 1,
            "detail": "Renfort du plateau technique",
        },
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    reference = cree.json()["reference"]
    assert reference.startswith("REC-2026-")
    modifie = api.post(
        f"/api/v1/dotation/demandes/{reference}/modifier/",
        {
            "entite": "drh",
            "direction": "Direction des Ressources Humaines",
            "poste": "Corps des Administrateurs Civils",
            "nature": "affectation",
            "impact": 1,
            "detail": "Renfort du plateau technique",
        },
        format="json",
        **auth,
    )
    assert modifie.status_code == 200
    assert modifie.json()["poste"] == "Corps des Administrateurs Civils"

    sans_motif = api.post(
        f"/api/v1/dotation/demandes/{reference}/instruire/",
        {"statut": "acte", "motif": "  "},
        format="json",
        **auth,
    )
    assert sans_motif.status_code == 400

    instruit = api.post(
        f"/api/v1/dotation/demandes/{reference}/instruire/",
        {"statut": "acte", "motif": "Poste couvert par le plafond de la branche.", "visa": "Visa DRH"},
        format="json",
        **auth,
    )
    assert instruit.status_code == 200
    assert instruit.json()["statut"] == "acte"

    notifie = api.post(f"/api/v1/dotation/demandes/{reference}/notifier/", {}, format="json", **auth)
    assert notifie.status_code == 200
    assert notifie.json()["notifiee"] is True
    encore = api.post(f"/api/v1/dotation/demandes/{reference}/notifier/", {}, format="json", **auth)
    assert encore.status_code == 409
    retire = api.post(f"/api/v1/dotation/demandes/{reference}/supprimer/", {}, format="json", **auth)
    assert retire.status_code == 200
    assert all(item["reference"] != reference for item in api.get("/api/v1/dotation/", **auth).json()["demandes"])

    plafond = api.post(
        "/api/v1/dotation/branches/cabinet/plafond/",
        {"plafond": 950, "motif": "Marge pour les structures du cabinet"},
        format="json",
        **auth,
    )
    assert plafond.status_code == 400

    import io
    import zipfile

    export = api.get("/api/v1/dotation/export/", **auth)
    assert export.status_code == 200
    assert export.content[:2] == b"PK"
    assert "Référence" in zipfile.ZipFile(io.BytesIO(export.content)).read("xl/worksheets/sheet1.xml").decode("utf-8")

    gestion = api.get("/api/v1/dotation/export/pdf/", **auth)
    assert gestion.status_code == 200
    assert gestion.content.startswith(b"%PDF")
    assert "gestion-dotation-" in gestion.headers["Content-Disposition"]
    assert b"Plafond" in gestion.content

    inconnue = api.post(
        "/api/v1/dotation/alertes/",
        {"entite": "drh", "intitule": "Poste imaginaire", "detail": "Vacance.", "postes": 1, "jours": 1, "piste": "Recrutement"},
        format="json",
        **auth,
    )
    assert inconnue.status_code == 400
    creee = api.post(
        "/api/v1/dotation/alertes/",
        {
            "entite": "drh",
            "intitule": "Cadres des sociétés d'État",
            "detail": "Vacance signalée par la direction.",
            "postes": 2,
            "jours": 12,
            "piste": "Mobilité interne",
        },
        format="json",
        **auth,
    )
    assert creee.status_code == 201
    alerte = creee.json()
    assert alerte["traitee"] is False and alerte["entite_code"] == "drh"
    modifiee = api.post(
        f"/api/v1/dotation/alertes/{alerte['id']}/modifier/",
        {
            "entite": "drh",
            "intitule": "Cadres des sociétés d'État",
            "detail": "Vacance confirmée.",
            "postes": 3,
            "jours": 15,
            "piste": "Mobilité interne",
        },
        format="json",
        **auth,
    )
    assert modifiee.status_code == 200
    assert modifiee.json()["postes"] == 3
    assert any(item["id"] == alerte["id"] and item["postes"] == 3 for item in api.get("/api/v1/dotation/", **auth).json()["alertes"])
    retiree = api.post(f"/api/v1/dotation/alertes/{alerte['id']}/supprimer/", {}, format="json", **auth)
    assert retiree.status_code == 200
    assert all(item["id"] != alerte["id"] for item in api.get("/api/v1/dotation/", **auth).json()["alertes"])

    besoins = api.get("/api/v1/besoins/", **auth)
    assert besoins.status_code == 200
    assert besoins.json()["totaux"]["volume"] == 13
    assert len(besoins.json()["fiches"]) == 5

    plan = api.get("/api/v1/besoins/export/", **auth)
    assert plan.status_code == 200
    assert plan.content.startswith(b"%PDF")


def test_gestion_des_utilisateurs(api):
    auth = _auth(api)
    liste = api.get("/api/v1/utilisateurs/", **auth)
    assert liste.status_code == 200
    corps = liste.json()
    matricules = {item["matricule"] for item in corps["utilisateurs"]}
    assert "DRH-2018-044" in matricules
    drh = next(item for item in corps["utilisateurs"] if item["matricule"] == "DRH-2018-044")
    assert drh["role"] == "Directeur" and drh["moi"] is True and drh["alerte"] == ""
    koffi = next(item for item in corps["utilisateurs"] if item["matricule"] == "349812K")
    assert koffi["alerte"] == ""
    from personnel.models import Profil

    Profil.objects.filter(user__username="349812K").update(structure=None)
    koffi = next(item for item in api.get("/api/v1/utilisateurs/", **auth).json()["utilisateurs"] if item["matricule"] == "349812K")
    # Le dossier de l'agent porte déjà son rattachement : la liste ne déclare pas « sans structure » un agent rattaché.
    assert koffi["structure"] and koffi["structure_nom"]
    assert koffi["alerte"] != "Ce compte n'est rattaché à aucune structure."
    from personnel.models import Agent

    Agent.objects.filter(matricule="349812K").update(service="", sous_direction="", direction="", structure="Hors organigramme")
    koffi = next(item for item in api.get("/api/v1/utilisateurs/", **auth).json()["utilisateurs"] if item["matricule"] == "349812K")
    assert koffi["structure"] == ""
    assert koffi["alerte"] == "Ce compte n'est rattaché à aucune structure."

    hors_hierarchie = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-SG",
            "nom": "Bamba",
            "prenoms": "Awa",
            "fonction": "Cheffe de service",
            "role": "Chef de service",
            "structure": "sgpte",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert hors_hierarchie.status_code == 400

    couvert = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-N1",
            "nom": "Bamba",
            "prenoms": "Awa",
            "fonction": "Cheffe de service",
            "role": "Chef de service",
            "structure": "sgpte",
            "superieur": "",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert couvert.status_code == 201
    assert "compétences" in couvert.json()["interim"]
    from personnel.models import Publication
    note = Publication.objects.get(perimetre_detail="interim:dse:USR-2026-N1")
    assert note.nature == "note" and note.statut == "diffuse"
    assert "Direction de la Stratégie et de l'Expertise" in note.corps
    assert "dans la limite des compétences" in note.corps

    toujours = api.patch(
        "/api/v1/utilisateurs/USR-2026-N1/",
        {"fonction": "Cheffe de service par intérim"},
        format="json",
        **auth,
    )
    assert toujours.status_code == 200
    assert Publication.objects.filter(perimetre_detail="interim:dse:USR-2026-N1").count() == 1

    titulaire = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-DC",
            "nom": "Diallo",
            "prenoms": "Moussa",
            "fonction": "Directeur",
            "role": "Directeur",
            "structure": "dse",
            "superieur": "",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert titulaire.status_code == 201
    note.refresh_from_db()
    assert note.statut == "cloture"
    assert Publication.objects.filter(perimetre_detail="interim:dgpe:USR-2026-DC", statut="diffuse").exists()

    from personnel.models import Profil

    Profil.objects.filter(structure__code="svc-courrier").update(structure=None)
    nomme = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-INT",
            "nom": "Kone",
            "prenoms": "Awa",
            "fonction": "Cheffe de service",
            "role": "Chef de service",
            "structure": "svc-courrier",
            "superieur": "DRH-2018-044",
            "interimaire": "dgpe",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert nomme.status_code == 201
    assert "pleinement" in nomme.json()["interimaire_texte"]
    assert "non désigné" in nomme.json()["interimaire_texte"]
    assert Publication.objects.filter(perimetre_detail="pleinement:USR-2026-INT:dgpe", statut="diffuse").exists()

    doublon = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-INT2",
            "nom": "Traore",
            "prenoms": "Ali",
            "fonction": "Chargé d'études",
            "role": "Agent",
            "structure": "svc-courrier",
            "superieur": "USR-2026-INT",
            "interimaire": "dgpe",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert doublon.status_code == 400

    absence = api.patch(
        "/api/v1/utilisateurs/USR-2026-INT/",
        {"interimaire": "drh"},
        format="json",
        **auth,
    )
    assert absence.status_code == 200
    assert "en son absence" in absence.json()["interimaire_texte"]

    propre = api.patch(
        "/api/v1/utilisateurs/USR-2026-INT/",
        {"interimaire": "svc-courrier"},
        format="json",
        **auth,
    )
    assert propre.status_code == 400

    ecart = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-01",
            "nom": "Kouassi",
            "prenoms": "Aya",
            "fonction": "Cheffe de service",
            "role": "Chef de service",
            "structure": "svc-actes",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "autre-mot",
        },
        format="json",
        **auth,
    )
    assert ecart.status_code == 400

    cree = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-01",
            "nom": "Kouassi",
            "prenoms": "Aya",
            "fonction": "Cheffe de service",
            "role": "Chef de service",
            "structure": "svc-actes",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "courriel": "aya.kouassi@portefeuille.gouv.ci",
        },
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    assert cree.json()["actif"] is True
    assert cree.json()["structure"] == "svc-actes"
    assert cree.json()["structure_nom"] == "Service des Actes"
    assert cree.json()["pole"] == "administration-generale"
    assert cree.json()["superieur"] == "DRH-2018-044"

    sans_superieur = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-03",
            "nom": "Bamba",
            "prenoms": "Ali",
            "fonction": "Gestionnaire",
            "role": "Agent",
            "structure": "drh",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert sans_superieur.status_code == 400

    agent = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-03",
            "nom": "Bamba",
            "prenoms": "Ali",
            "fonction": "Gestionnaire",
            "role": "Agent",
            "structure": "daf",
            "superieur": "USR-2026-01",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert agent.status_code == 400

    agent = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-03",
            "nom": "Bamba",
            "prenoms": "Ali",
            "fonction": "Gestionnaire",
            "role": "Agent",
            "structure": "svc-actes",
            "superieur": "USR-2026-01",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert agent.status_code == 201
    assert agent.json()["superieur"] == "USR-2026-01"
    assert agent.json()["structure"] == "svc-actes"
    assert agent.json()["structure_nom"] == "Service des Actes"

    hors_ministere = api.post(
        "/api/v1/utilisateurs/",
        {"matricule": "USR-2026-02", "nom": "Bamba", "prenoms": "Ali", "fonction": "Gestionnaire", "role": "Agent", "structure": "ansut", "mot_de_passe": "Sigrh-Dev-2026", "confirmation": "Sigrh-Dev-2026"},
        format="json",
        **auth,
    )
    assert hors_ministere.status_code == 400

    doublon = api.post(
        "/api/v1/utilisateurs/",
        {"matricule": "USR-2026-01", "nom": "Kouassi", "prenoms": "Aya", "fonction": "Gestionnaire", "role": "Chef de service", "structure": "svc-actes", "superieur": "DRH-2018-044", "mot_de_passe": "Sigrh-Dev-2026", "confirmation": "Sigrh-Dev-2026"},
        format="json",
        **auth,
    )
    assert doublon.status_code == 400

    Profil.objects.filter(structure__code="sd-formation").exclude(user__username="USR-2026-01").update(structure=None)
    suspendu = api.patch(
        "/api/v1/utilisateurs/USR-2026-01/",
        {"actif": False, "role": "Sous directeur", "structure": "sd-formation"},
        format="json",
        **auth,
    )
    assert suspendu.status_code == 200
    assert suspendu.json()["actif"] is False
    assert suspendu.json()["role"] == "Sous directeur"
    assert suspendu.json()["superieur"] == "DRH-2018-044"

    soi = api.patch("/api/v1/utilisateurs/DRH-2018-044/", {"actif": False}, format="json", **auth)
    assert soi.status_code == 400

    bloque = api.delete("/api/v1/utilisateurs/USR-2026-01/", **auth)
    assert bloque.status_code == 400
    retire = api.delete("/api/v1/utilisateurs/USR-2026-03/", **auth)
    assert retire.status_code == 204
    parti = api.delete("/api/v1/utilisateurs/USR-2026-01/", **auth)
    assert parti.status_code == 204
    encore = api.get("/api/v1/utilisateurs/", **auth).json()
    assert "USR-2026-01" not in {item["matricule"] for item in encore["utilisateurs"]}
    soi_supprime = api.delete("/api/v1/utilisateurs/DRH-2018-044/", **auth)
    assert soi_supprime.status_code == 400


def test_habilitations_personnelles_d_un_compte(api):
    from personnel.models import Profil

    Profil.objects.filter(structure__code__in=["svc-actes", "svc-courrier"]).update(structure=None)
    from personnel.models import Profil

    auth = _auth(api)
    annuaire = api.get("/api/v1/utilisateurs/", **auth).json()
    assert annuaire["modules"][0]["libelle"] == "Dossier Agent"
    defaut_agent = next(item for item in annuaire["roles"] if item["role"] == "Agent")["droits"]
    defaut_chef = next(item for item in annuaire["roles"] if item["role"] == "Chef de service")["droits"]
    defaut_directeur = next(item for item in annuaire["roles"] if item["role"] == "Directeur")["droits"]
    defaut_social = next(item for item in annuaire["roles"] if item["role"] == "Sous directeur")["droits"]

    ordinaire = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-10",
            "nom": "Traoré",
            "prenoms": "Awa",
            "fonction": "Gestionnaire",
            "role": "Sous directeur",
            "structure": "sd-social",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert ordinaire.status_code == 201
    assert ordinaire.json()["personnalisees"] is False
    assert ordinaire.json()["habilitations"] == defaut_social

    particulieres = list(defaut_chef)
    particulieres[0] = "saisie"
    delegue = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-11",
            "nom": "Diomandé",
            "prenoms": "Serge",
            "fonction": "Adjoint",
            "role": "Chef de service",
            "structure": "svc-actes",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "personnaliser": True,
            "habilitations": particulieres,
        },
        format="json",
        **auth,
    )
    assert delegue.status_code == 201
    assert delegue.json()["personnalisees"] is True
    assert delegue.json()["habilitations"][0] == "saisie"

    agent = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-14",
            "nom": "Yao",
            "prenoms": "Ines",
            "fonction": "Agent de saisie",
            "role": "Agent",
            "structure": "svc-actes",
            "superieur": "USR-2026-11",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert agent.status_code == 201
    assert agent.json()["personnalisees"] is False
    assert agent.json()["habilitations"] == defaut_agent

    drh_reduit = list(defaut_directeur)
    drh_reduit[-1] = "lecture"
    central = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-12",
            "nom": "Bedi",
            "prenoms": "Paul",
            "fonction": "Adjoint au directeur",
            "role": "Directeur",
            "structure": "drh",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "personnaliser": True,
            "habilitations": drh_reduit,
        },
        format="json",
        **auth,
    )
    assert central.status_code == 400

    Profil.objects.filter(user__username="DRH-2018-044").update(habilitations=["lecture"] * len(annuaire["modules"]))
    trop = list(defaut_chef)
    trop[0] = "saisie"
    refuse = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-13",
            "nom": "Kone",
            "prenoms": "Mina",
            "fonction": "Adjointe",
            "role": "Chef de service",
            "structure": "svc-courrier",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "personnaliser": True,
            "habilitations": trop,
        },
        format="json",
        **auth,
    )
    assert refuse.status_code == 400

    conserve = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-13",
            "nom": "Kone",
            "prenoms": "Mina",
            "fonction": "Adjointe",
            "role": "Chef de service",
            "structure": "svc-courrier",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "personnaliser": True,
            "habilitations": defaut_chef,
        },
        format="json",
        **auth,
    )
    assert conserve.status_code == 201
    assert conserve.json()["habilitations"] == defaut_chef

    retire = api.patch("/api/v1/utilisateurs/USR-2026-11/", {"personnaliser": False}, format="json", **auth)
    assert retire.status_code == 200
    assert retire.json()["personnalisees"] is False
    assert retire.json()["habilitations"] == defaut_chef
    assert retire.json()["precisions"] == {}


def test_precisions_personnelles_d_un_compte(api):
    from personnel.models import Profil

    Profil.objects.filter(structure__code__in=["svc-actes", "svc-courrier"]).update(structure=None)
    from personnel.models import Profil

    auth = _auth(api)
    annuaire = api.get("/api/v1/utilisateurs/", **auth).json()
    formations = next(item for item in annuaire["modules"] if item["libelle"] == "Formations")
    inscriptions = next(item for item in formations["fonctions"] if item["libelle"] == "Inscriptions")
    comptes = next(item for module in annuaire["modules"] if module["libelle"] == "Statistiques & RBAC" for item in module["fonctions"] if item["libelle"] == "Comptes utilisateurs")
    defaut_agent = next(item for item in annuaire["roles"] if item["role"] == "Agent")["droits"]
    defaut_chef = next(item for item in annuaire["roles"] if item["role"] == "Chef de service")["droits"]
    # Un chef de service n'a pas, par défaut, la gestion des comptes ni les inscriptions : son supérieur les lui accorde ici,
    # pour qu'il puisse à son tour déléguer à son agent (sans pouvoir lui accorder plus que ce qu'il tient lui-même).
    chef = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-20",
            "nom": "Goue",
            "prenoms": "Luc",
            "fonction": "Chef de service",
            "role": "Chef de service",
            "structure": "svc-actes",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
            "personnaliser": True,
            "habilitations": defaut_chef,
            "precisions": {str(comptes["id"]): "validation", str(inscriptions["id"]): "saisie"},
        },
        format="json",
        **auth,
    )
    assert chef.status_code == 201
    brut = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-2026-21",
            "nom": "Adjoua",
            "prenoms": "Marie",
            "fonction": "Gestionnaire formation",
            "role": "Agent",
            "structure": "svc-actes",
            "superieur": "USR-2026-20",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert brut.status_code == 201
    hors_chef = api.patch(
        "/api/v1/utilisateurs/USR-2026-21/",
        {"personnaliser": True, "habilitations": defaut_agent, "precisions": {str(inscriptions["id"]): "lecture"}},
        format="json",
        **auth,
    )
    assert hors_chef.status_code == 400
    # Compte créé par un tiers : son titulaire aurait d'abord à changer le mot de passe.
    from personnel.models import Profil

    Profil.objects.filter(user__username="USR-2026-20").update(mot_de_passe_a_changer=False)
    jeton = api.post("/api/v1/auth/login/", {"matricule": "USR-2026-20", "password": "Sigrh-Dev-2026"}, format="json")
    chef_auth = {"HTTP_AUTHORIZATION": f"Token {jeton.json()['token']}"}
    cree = api.patch(
        "/api/v1/utilisateurs/USR-2026-21/",
        {"personnaliser": True, "habilitations": defaut_agent, "precisions": {str(inscriptions["id"]): "lecture"}},
        format="json",
        **chef_auth,
    )
    assert cree.status_code == 200
    assert cree.json()["precisions"][str(inscriptions["id"])] == "lecture"
    # La précision ne touche que la fonction : le droit du module Formations reste celui que le chef a transmis (le défaut de l'agent).
    position = [module["libelle"] for module in annuaire["modules"]].index("Formations")
    assert cree.json()["habilitations"][position] == defaut_agent[position]
    equipe = {item["matricule"] for item in api.get("/api/v1/utilisateurs/", **chef_auth).json()["utilisateurs"]}
    assert equipe == {"USR-2026-20", "USR-2026-21"}
    assert "349812K" not in {item["matricule"] for item in api.get("/api/v1/agents/?q=Koffi", **chef_auth).json()}
    assert api.get("/api/v1/agents/349812K/", **chef_auth).status_code == 404

    trop = api.patch(
        "/api/v1/utilisateurs/USR-2026-21/",
        {"personnaliser": True, "habilitations": defaut_agent, "precisions": {str(inscriptions["id"]): "validation"}},
        format="json",
        **chef_auth,
    )
    assert trop.status_code == 400


def test_nomenclature_grades_et_emplois(api):
    auth = _auth(api)
    page = api.get("/api/v1/nomenclature/", **auth)
    assert page.status_code == 200
    corps = page.json()
    grades = {item["code"]: item for item in corps["grades"]}
    assert grades["A7"]["en_vigueur"] is True
    assert grades["A3"]["categorie"] == "A"
    assert grades["B1"]["categorie"] == "B"
    assert grades["D1"]["categorie"] == "D"
    assert grades["A1"]["en_vigueur"] is False
    assert any(item["libelle"] == "Administrateur des ressources humaines" and item["grade"] == "A4" for item in corps["emplois"])
    assert any(item["libelle"] == "Huissier" and item["grade"] == "D1" for item in corps["emplois"])
    assert {item["code"] for item in corps["familles"]} == {
        "education", "scientifique", "administratif", "financier", "social", "culturel",
    }

    interdit = api.post("/api/v1/grades/", {"code": "E1", "categorie": "E", "libelle": "Hors statut"}, format="json", **auth)
    assert interdit.status_code == 400
    cree = api.post("/api/v1/grades/", {"code": "ct1", "categorie": "A", "libelle": "Grade contractuel de conception"}, format="json", **auth)
    assert cree.status_code == 201
    assert cree.json()["code"] == "CT1"
    occupe = api.delete("/api/v1/grades/A4/", **auth)
    assert occupe.status_code == 400
    emploi = api.post(
        "/api/v1/emplois/",
        {"libelle": "Chargé d'études du portefeuille", "famille": "financier", "grade": "A4"},
        format="json",
        **auth,
    )
    assert emploi.status_code == 201
    retire = api.delete(f"/api/v1/emplois/{emploi.json()['code']}/", **auth)
    assert retire.status_code == 204
    assert api.delete("/api/v1/grades/CT1/", **auth).status_code == 204


def test_matrice_habilitations_modifiable(api):
    auth = _auth(api)
    matrice = api.get("/api/v1/circuits/", **auth).json()["matrice"]
    assert matrice["colonnes"] == [
        "Dossier Agent",
        "Carrières & Actes",
        "Social & Santé",
        "Formations",
        "Statistiques & RBAC",
        "GPEC",
        "Projets et études RH",
    ]
    agent = next(item for item in matrice["roles"] if item["role"] == "Agent")
    assert agent["droits"][0] == "lecture"
    cellule = api.patch(
        "/api/v1/circuits/habilitations/cellule/",
        {"role": agent["id"], "colonne": 0, "droit": "saisie"},
        format="json",
        **auth,
    )
    assert cellule.status_code == 200
    mis = next(item for item in cellule.json()["roles"] if item["id"] == agent["id"])
    assert mis["droits"][0] == "saisie"

    cree = api.post(
        "/api/v1/circuits/habilitations/roles/",
        {"role": "Inspecteur", "description": "Contrôle interne"},
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    inspecteur = next(item for item in cree.json()["roles"] if item["role"] == "Inspecteur")
    assert inspecteur["droits"] == ["refus"] * len(cree.json()["colonnes"])
    assert api.post(
        "/api/v1/circuits/habilitations/roles/",
        {"role": "agent", "description": "Doublon"},
        format="json",
        **auth,
    ).status_code == 400

    module = api.post("/api/v1/circuits/habilitations/modules/", {"libelle": "Archives"}, format="json", **auth)
    assert module.status_code == 201
    corps = module.json()
    assert corps["colonnes"][-1] == "Archives"
    assert all(len(item["droits"]) == len(corps["colonnes"]) for item in corps["roles"])
    assert next(item for item in corps["roles"] if item["role"] == "Inspecteur")["droits"][-1] == "refus"

    renomme = api.patch(
        f"/api/v1/circuits/habilitations/roles/{inspecteur['id']}/",
        {"role": "Inspecteur général", "description": "Contrôle interne du ministère"},
        format="json",
        **auth,
    )
    assert renomme.status_code == 200
    assert any(item["role"] == "Inspecteur général" for item in renomme.json()["roles"])


def test_menu_suit_l_habilitation(api):
    from personnel.models import Profil

    Profil.objects.filter(structure__code__in=["svc-actes", "svc-courrier"]).update(structure=None)
    auth = _auth(api)
    moi = api.get("/api/v1/me/", **auth).json()
    assert moi["acces"]["modules"]["GPEC"] == "validation"
    assert moi["acces"]["modules"]["Statistiques & RBAC"] == "validation"
    assert moi["acces"]["fonctions"]["GPEC|Recrutement"] == "validation"
    assert moi["acces"]["fonctions"]["Dossier Agent|Consultation du dossier"] == "validation"
    assert moi["acces"]["fonctions"]["Statistiques & RBAC|Tableau de bord"] == "validation"
    assert moi["acces"]["fonctions"]["Statistiques & RBAC|Paramètres"] == "validation"
    assert moi["acces"]["fonctions"]["Statistiques & RBAC|Habilitations"] == "validation"
    assert moi["acces"]["fonctions"]["Statistiques & RBAC|Comptes utilisateurs"] == "validation"

    chef = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-MENU-01",
            "nom": "Dago",
            "prenoms": "Yves",
            "fonction": "Chef de service",
            "role": "Chef de service",
            "structure": "svc-actes",
            "superieur": "DRH-2018-044",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert chef.status_code == 201
    jeton_chef = api.post("/api/v1/auth/login/", {"matricule": "USR-MENU-01", "password": "Sigrh-Dev-2026"}, format="json")
    session_chef = api.get("/api/v1/me/", HTTP_AUTHORIZATION=f"Token {jeton_chef.json()['token']}").json()
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Paramètres"] == "refus"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Circuits et habilitations"] == "lecture"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Habilitations"] == "refus"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Comptes utilisateurs"] == "refus"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Structures du ministère"] == "lecture"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Tableau de bord"] == "lecture"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Statistiques"] == "refus"
    assert session_chef["acces"]["fonctions"]["Statistiques & RBAC|Communication"] == "refus"
    assert session_chef["acces"]["fonctions"]["Carrières & Actes|Congés"] == "validation"  # chef d'un service de la DRH : personnel RH
    assert session_chef["acces"]["fonctions"]["Projets et études RH|Projets et études"] == "refus"
    matrice = api.get("/api/v1/circuits/", **auth).json()["matrice"]
    fonctions = {item["libelle"]: item["id"] for colonne in matrice["fonctions"] for item in colonne}
    index = matrice["colonnes"].index("Statistiques & RBAC")

    def rubrique(role: str, libelle: str) -> str:
        ligne = next(item for item in matrice["roles"] if item["role"] == role)
        return ligne["precisions"].get(str(fonctions[libelle]), ligne["droits"][index])

    assert rubrique("Sous directeur", "Paramètres") == "refus"
    assert rubrique("Sous directeur", "Comptes utilisateurs") == "lecture"
    assert rubrique("Sous directeur", "Structures du ministère") == "saisie"
    assert rubrique("Directeur", "Paramètres") == "refus"
    assert rubrique("Directeur", "Habilitations") == "lecture"
    assert rubrique("Directeur", "Circuits et habilitations") == "validation"
    assert rubrique("Directeur général", "Paramètres") == "validation"
    assert rubrique("Ministre", "Paramètres") == "validation"
    assert rubrique("Agent", "Tableau de bord") == "refus"
    assert rubrique("Sous directeur", "Communication") == "saisie"
    assert rubrique("Directeur", "Statistiques") == "validation"
    agent = api.post(
        "/api/v1/utilisateurs/",
        {
            "matricule": "USR-MENU-02",
            "nom": "Brou",
            "prenoms": "Awa",
            "fonction": "Agent",
            "role": "Agent",
            "structure": "svc-actes",
            "superieur": "USR-MENU-01",
            "mot_de_passe": "Sigrh-Dev-2026",
            "confirmation": "Sigrh-Dev-2026",
        },
        format="json",
        **auth,
    )
    assert agent.status_code == 201
    jeton = api.post("/api/v1/auth/login/", {"matricule": "USR-MENU-02", "password": "Sigrh-Dev-2026"}, format="json")
    session = api.get("/api/v1/me/", HTTP_AUTHORIZATION=f"Token {jeton.json()['token']}").json()
    assert session["acces"]["modules"]["Dossier Agent"] == "lecture"
    assert session["acces"]["modules"]["Formations"] == "refus"
    assert session["acces"]["modules"]["Statistiques & RBAC"] == "refus"
    assert session["acces"]["modules"]["GPEC"] == "refus"
    assert session["acces"]["fonctions"]["Dossier Agent|Consultation du dossier"] == "lecture"
    assert session["acces"]["fonctions"]["Carrières & Actes|Congés"] == "refus"
    assert session["acces"]["fonctions"]["Statistiques & RBAC|Tableau de bord"] == "refus"
    assert session["acces"]["fonctions"]["Statistiques & RBAC|Comptes utilisateurs"] == "refus"
    assert session["acces"]["fonctions"]["Projets et études RH|Projets et études"] == "refus"


def test_precision_de_fonction(api):
    auth = _auth(api)
    matrice = api.get("/api/v1/circuits/", **auth).json()["matrice"]
    dossier = matrice["fonctions"][0]
    assert [item["libelle"] for item in dossier] == [
        "Consultation du dossier",
        "Identité et coordonnées",
        "Pièces et actes",
    ]
    assert any(item["libelle"] == "Congés" for item in matrice["fonctions"][1])
    agent = next(item for item in matrice["roles"] if item["role"] == "Agent")
    identite = next(item for item in dossier if item["libelle"] == "Identité et coordonnées")

    precise = api.patch(
        "/api/v1/circuits/habilitations/precision/",
        {"role": agent["id"], "fonction": identite["id"], "droit": "refus"},
        format="json",
        **auth,
    )
    assert precise.status_code == 200
    cible = next(item for item in precise.json()["roles"] if item["id"] == agent["id"])
    assert cible["precisions"][str(identite["id"])] == "refus"
    assert cible["droits"][0] == "lecture"

    herite = api.patch(
        "/api/v1/circuits/habilitations/precision/",
        {"role": agent["id"], "fonction": identite["id"], "droit": "herite"},
        format="json",
        **auth,
    )
    assert herite.status_code == 200
    assert str(identite["id"]) not in next(item for item in herite.json()["roles"] if item["id"] == agent["id"])["precisions"]

    assert "Notations et évaluations" in matrice["disponibles"][0]
    inconnue = api.post(
        "/api/v1/circuits/habilitations/fonctions/",
        {"module": "Dossier Agent", "libelle": "Rémunération"},
        format="json",
        **auth,
    )
    assert inconnue.status_code == 400
    ajoutee = api.post(
        "/api/v1/circuits/habilitations/fonctions/",
        {"module": "Dossier Agent", "libelle": "Notations et évaluations"},
        format="json",
        **auth,
    )
    assert ajoutee.status_code == 201
    fonctions = ajoutee.json()["fonctions"][0]
    assert fonctions[-1]["libelle"] == "Notations et évaluations"
    assert "Notations et évaluations" not in ajoutee.json()["disponibles"][0]
    retiree = api.delete(f"/api/v1/circuits/habilitations/fonctions/{fonctions[-1]['id']}/", **auth)
    assert retiree.status_code == 200
    assert "Notations et évaluations" in retiree.json()["disponibles"][0]


def test_ajout_de_structure(api):
    auth = _auth(api)
    page = api.get("/api/v1/structures/", **auth)
    assert page.status_code == 200
    corps = page.json()
    assert any(item["code"] == "drh" for item in corps["structures"])
    assert {item["code"] for item in corps["poles"]} == {"administration-generale", "dgpe", "dgpn"}
    # Le Cabinet fait partie du programme Administration générale, comme les directions qui en relèvent.
    assert next(item for item in corps["structures"] if item["code"] == "cabinet")["pole"] == "administration-generale"

    doublon = api.post(
        "/api/v1/structures/",
        {"nom": "Direction des Ressources Humaines", "pole": "administration-generale"},
        format="json",
        **auth,
    )
    assert doublon.status_code == 400

    cree = api.post(
        "/api/v1/structures/",
        {"nom": "Cellule de Prospective", "pole": "dgpe"},
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    assert cree.json()["code"] == "cellule-de-prospective"
    assert cree.json()["pole_libelle"] == "DGPE"
    assert cree.json()["niveau"] == "direction-centrale"
    cabinet = next(item for item in corps["structures"] if item["code"] == "cabinet")
    assert cabinet["niveau"] == "direction-generale" and cabinet["parent"] == "ministere"
    drh = next(item for item in corps["structures"] if item["code"] == "drh")
    assert drh["niveau"] == "direction-centrale" and drh["parent"] == "cabinet"
    marches = next(item for item in corps["structures"] if item["code"] == "cmp")
    assert marches["niveau"] == "direction-centrale" and marches["parent"] == "cabinet"
    assert any(item["code"] == "sd-formation" and item["parent"] == "drh" for item in corps["structures"])

    annuaire = api.get("/api/v1/utilisateurs/", **auth).json()
    assert any(item["code"] == "cellule-de-prospective" for item in annuaire["structures"])

    modifie = api.patch(
        "/api/v1/structures/cellule-de-prospective/",
        {"nom": "Cellule de Prospective et d'Études", "pole": "administration-generale"},
        format="json",
        **auth,
    )
    assert modifie.status_code == 200
    assert modifie.json()["code"] == "cellule-de-prospective"
    assert modifie.json()["pole"] == "administration-generale"

    occupee = api.delete("/api/v1/structures/drh/", **auth)
    assert occupee.status_code == 400

    retiree = api.delete("/api/v1/structures/cellule-de-prospective/", **auth)
    assert retiree.status_code == 200
    assert retiree.json() == {"comptes": 0, "vers": "", "interims": 0}
    apres = api.get("/api/v1/structures/", **auth).json()
    assert all(item["code"] != "cellule-de-prospective" for item in apres["structures"])

    pole = api.post("/api/v1/poles/", {"nom": "Secrétariat général"}, format="json", **auth)
    assert pole.status_code == 201
    assert pole.json()["code"] == "secretariat-general"
    renomme = api.patch("/api/v1/poles/secretariat-general/", {"nom": "Secrétariat général du ministère"}, format="json", **auth)
    assert renomme.status_code == 200
    assert renomme.json()["nom"] == "Secrétariat général du ministère"
    occupe = api.delete("/api/v1/poles/dgpe/", **auth)
    assert occupe.status_code == 400
    vide = api.delete("/api/v1/poles/secretariat-general/", **auth)
    assert vide.status_code == 204


def test_un_nom_corrige_a_l_enregistrement_ne_cree_pas_de_doublon(api):
    """`save()` corrige le nom (accents, casse, fautes) : le doublon se cherche sur le nom corrigé, pas sur la saisie brute."""
    from personnel.models import EntiteTutelle

    auth = _auth(api)
    existante = EntiteTutelle.objects.get(code="daf")
    assert existante.nom == "Direction des Affaires Financières"
    for saisie in ("Direction des Affaires Financieres", "DIRECTION DES AFFAIRES FINANCIÈRES", "  direction des affaires  financieres "):
        reponse = api.post("/api/v1/structures/", {"nom": saisie, "pole": existante.pole.code}, format="json", **auth)
        assert reponse.status_code == 400, saisie
        assert "existe déjà" in reponse.json()["detail"]

    # Rattachée au Cabinet, comme celle qui existe, la structure est refusée de même ; renommer une sœur sous cette graphie aussi.
    rattachee = api.post("/api/v1/structures/", {"nom": "Direction des Affaires Financieres", "pole": existante.pole.code, "parent": "cabinet"}, format="json", **auth)
    assert rattachee.status_code == 400
    assert "existe déjà sous « Cabinet »" in rattachee.json()["detail"]
    soeur = EntiteTutelle.objects.get(code="cmp")
    assert soeur.parent.code == "cabinet"
    corps = {"nom": "Direction des Affaires Financieres", "pole": soeur.pole.code, "niveau": soeur.niveau, "parent": "cabinet"}
    renommee = api.patch(f"/api/v1/structures/{soeur.code}/", corps, format="json", **auth)
    assert renommee.status_code == 400
    assert "existe déjà" in renommee.json()["detail"]
    assert EntiteTutelle.objects.filter(nom="Direction des Affaires Financières").count() == 1

    # Une structure se modifie sans changer de nom : elle ne se prend pas pour son propre doublon.
    inchangee = api.patch(
        f"/api/v1/structures/{existante.code}/",
        {"nom": existante.nom, "pole": existante.pole.code, "niveau": existante.niveau, "parent": existante.parent.code, "quorum_presence_pourcent": 60},
        format="json",
        **auth,
    )
    assert inchangee.status_code == 200
    assert EntiteTutelle.objects.filter(nom="Direction des Affaires Financières").count() == 1


def test_un_nom_se_repete_sous_des_rattachements_differents(api):
    """Chaque direction peut avoir sa « Sous-direction du Personnel » : un doublon se juge parmi les sœurs, pas dans toute la base."""
    from personnel.models import EntiteTutelle

    auth = _auth(api)
    drh = EntiteTutelle.objects.get(code="drh")
    daf = EntiteTutelle.objects.get(code="daf")
    assert drh.pole_id == daf.pole_id

    def corps(nom, parent):
        return {"nom": nom, "pole": drh.pole.code, "niveau": "sous-direction", "parent": parent}

    personnel_drh = api.post("/api/v1/structures/", corps("Sous-direction du Personnel", "drh"), format="json", **auth)
    assert personnel_drh.status_code == 201, personnel_drh.json()
    # Même nom sous une autre direction : une autre structure, pas un doublon.
    personnel_daf = api.post("/api/v1/structures/", corps("Sous-direction du Personnel", "daf"), format="json", **auth)
    assert personnel_daf.status_code == 201, personnel_daf.json()
    assert personnel_daf.json()["code"] != personnel_drh.json()["code"]
    # Sous la même direction, c'est bien un doublon.
    assert api.post("/api/v1/structures/", corps("Sous-direction du Personnel", "daf"), format="json", **auth).status_code == 400

    # Renommer une sous-direction sous un nom que porte déjà une sous-direction d'une autre direction : permis.
    ressources = api.post("/api/v1/structures/", corps("Sous-direction des Ressources Humaines", "daf"), format="json", **auth)
    assert ressources.status_code == 201
    renommee = api.patch(f"/api/v1/structures/{ressources.json()['code']}/", corps("Sous-direction Formation Continue", "daf"), format="json", **auth)
    assert renommee.status_code == 200, renommee.json()
    assert EntiteTutelle.objects.filter(nom="Sous-direction Formation Continue").count() == 2  # celle de la DRH et celle-ci

    # La renommer sous un nom que porte déjà une sœur : refusé.
    refusee = api.patch(f"/api/v1/structures/{ressources.json()['code']}/", corps("Sous-direction du Personnel", "daf"), format="json", **auth)
    assert refusee.status_code == 400
    assert "existe déjà sous « Direction des Affaires Financières »" in refusee.json()["detail"]
    # La déplacer sous une direction où ce nom est déjà pris : refusé aussi.
    deplacee = api.patch(f"/api/v1/structures/{ressources.json()['code']}/", corps("Sous-direction Formation Continue", "drh"), format="json", **auth)
    assert deplacee.status_code == 400
    assert "existe déjà sous « Direction des Ressources Humaines »" in deplacee.json()["detail"]
    # Se modifier sans changer de nom ne la confond pas avec elle-même.
    inchangee = api.patch(f"/api/v1/structures/{ressources.json()['code']}/", corps("Sous-direction Formation Continue", "daf"), format="json", **auth)
    assert inchangee.status_code == 200
    assert EntiteTutelle.objects.filter(nom="Sous-direction du Personnel").count() == 2


def _agent_rattache(matricule, **libelles):
    from personnel.models import Agent

    return Agent.objects.create(
        matricule=matricule, nom="TEST", prenoms="Test", initiales="TT", corps="—", grade="—", echelon="—",
        **libelles,
    )


def test_renommer_une_structure_reporte_le_nom_aux_agents_rattaches(api):
    """Un agent tient à sa structure par le nom : renommer la structure ne doit pas le détacher de l'organigramme."""
    from personnel.models import EntiteTutelle
    from personnel.rattachement import structure_de, structures_par_nom

    auth = _auth(api)
    formation = EntiteTutelle.objects.get(code="sd-formation")
    direction = formation.parent.nom
    agent = _agent_rattache("REN-1", direction=direction, sous_direction=formation.nom)
    voisin = _agent_rattache("REN-2", direction=direction, sous_direction="Sous-direction Action Sociale")
    corps = {"nom": "Sous-direction du Personnel", "pole": formation.pole.code, "niveau": formation.niveau, "parent": formation.parent.code}

    reponse = api.patch(f"/api/v1/structures/{formation.code}/", corps, format="json", **auth)
    assert reponse.status_code == 200, reponse.json()
    assert reponse.json()["renommage"] == {"agents": 1, "agents_laisses": 0, "agents_a_verifier": 0}
    agent.refresh_from_db()
    voisin.refresh_from_db()
    assert (agent.sous_direction, agent.direction) == ("Sous-direction du Personnel", direction)
    assert voisin.sous_direction == "Sous-direction Action Sociale"
    assert structure_de(agent, structures_par_nom()).code == "sd-formation"

    # Modifier autre chose que le nom ne touche pas aux agents.
    sans_changement = api.patch(f"/api/v1/structures/{formation.code}/", {**corps, "quorum_presence_pourcent": 70}, format="json", **auth)
    assert sans_changement.json()["renommage"] == {"agents": 0, "agents_laisses": 0, "agents_a_verifier": 0}


def test_renommer_une_structure_ne_touche_pas_aux_agents_d_une_homonyme(api):
    from personnel.models import EntiteTutelle

    auth = _auth(api)
    drh = EntiteTutelle.objects.get(code="drh")
    daf = EntiteTutelle.objects.get(code="daf")

    def corps(nom, parent):
        return {"nom": nom, "pole": drh.pole.code, "niveau": "sous-direction", "parent": parent}

    for parent in ("drh", "daf"):
        assert api.post("/api/v1/structures/", corps("Sous-direction du Personnel", parent), format="json", **auth).status_code == 201
    celle_de_la_daf = EntiteTutelle.objects.get(nom="Sous-direction du Personnel", parent=daf)
    de_la_drh = _agent_rattache("HOM-1", direction=drh.nom, sous_direction="Sous-direction du Personnel")
    de_la_daf = _agent_rattache("HOM-2", direction=daf.nom, sous_direction="Sous-direction du Personnel")
    sans_direction = _agent_rattache("HOM-3", sous_direction="Sous-direction du Personnel")

    reponse = api.patch(f"/api/v1/structures/{celle_de_la_daf.code}/", corps("Sous-direction de la Paie", "daf"), format="json", **auth)
    assert reponse.status_code == 200, reponse.json()
    # HOM-2 suit sa structure ; HOM-1 est à l'autre homonyme ; HOM-3 pourrait être de l'une ou de l'autre : il reste tel quel.
    assert reponse.json()["renommage"] == {"agents": 1, "agents_laisses": 1, "agents_a_verifier": 0}
    for agent, attendu in ((de_la_drh, "Sous-direction du Personnel"), (de_la_daf, "Sous-direction de la Paie"), (sans_direction, "Sous-direction du Personnel")):
        agent.refresh_from_db()
        assert agent.sous_direction == attendu, agent.matricule


def test_renommer_sous_un_nom_deja_porte_ailleurs_signale_les_agents_a_verifier(api):
    from personnel.models import EntiteTutelle

    auth = _auth(api)
    daf = EntiteTutelle.objects.get(code="daf")
    formation = EntiteTutelle.objects.get(code="sd-formation")  # sous la DRH
    creee = api.post(
        "/api/v1/structures/",
        {"nom": "Sous-direction des Ressources Humaines", "pole": daf.pole.code, "niveau": "sous-direction", "parent": "daf"},
        format="json",
        **auth,
    )
    assert creee.status_code == 201
    avec_direction = _agent_rattache("NOM-1", direction=daf.nom, sous_direction="Sous-direction des Ressources Humaines")
    sans_direction = _agent_rattache("NOM-2", sous_direction="Sous-direction des Ressources Humaines")

    reponse = api.patch(
        f"/api/v1/structures/{creee.json()['code']}/",
        {"nom": formation.nom, "pole": daf.pole.code, "niveau": "sous-direction", "parent": "daf"},
        format="json",
        **auth,
    )
    assert reponse.status_code == 200, reponse.json()
    # NOM-1 reste distinct de la sous-direction de la DRH grâce à sa direction ; NOM-2 ne l'est plus : à vérifier.
    assert reponse.json()["renommage"] == {"agents": 2, "agents_laisses": 0, "agents_a_verifier": 1}
    for agent in (avec_direction, sans_direction):
        agent.refresh_from_db()
        assert agent.sous_direction == formation.nom


def test_statistiques(api):
    auth = _auth(api)
    page = api.get("/api/v1/statistiques/", **auth)
    assert page.status_code == 200
    corps = page.json()
    from personnel.models import EntiteTutelle

    # Le registre des structures grandit avec l'organigramme : le compte se lit dans la base.
    structures = EntiteTutelle.objects.count()
    assert corps["poles"] == 3
    assert structures >= 24
    assert corps["structures"] == structures
    assert corps["agents"] > 0
    from personnel.models import Agent

    assert 0 < corps["effectif"] <= Agent.objects.count()
    assert sum(item["structures"] for item in corps["par_pole"]) == structures
    assert corps["kpi"]["dossiers"] == corps["agents"]
    assert len(corps["lignes"]) == corps["structures"]
    assert {ligne["code"] for ligne in corps["lignes"]} >= {"drh", "ig", "dsi"}
    assert "petroci" not in {ligne["code"] for ligne in corps["lignes"]}
    assert sum(item["total"] for item in corps["repartition"]) == corps["agents"]
    actes = next(serie for serie in corps["comparaison"] if serie["code"] == "actes")
    assert sum(point["total"] for point in actes["valeurs"]) > 0
    assert corps["exercice"] in corps["exercices"]
    precedent = api.get("/api/v1/statistiques/?exercice=2025", **auth)
    assert precedent.status_code == 200
    vue = precedent.json()
    assert vue["exercice"] == 2025
    serie = next(item for item in vue["comparaison"] if item["code"] == "actes")
    assert vue["flux"]["actes"]["total"] == next(point["total"] for point in serie["valeurs"] if point["annee"] == 2025)
    assert vue["flux"]["actes"]["precedent"] == next(point["total"] for point in serie["valeurs"] if point["annee"] == 2024)
    assert api.get("/api/v1/statistiques/?exercice=siecle", **auth).status_code == 400


def test_statistiques_filtre_exports_et_planification(api):
    import io
    import zipfile

    auth = _auth(api)
    inconnu = api.get("/api/v1/statistiques/?structure=introuvable", **auth)
    assert inconnu.status_code == 400

    filtre = api.get("/api/v1/statistiques/?structure=drh&segment=A", **auth)
    assert filtre.status_code == 200
    corps = filtre.json()
    assert [ligne["code"] for ligne in corps["lignes"]] == ["drh"]
    assert corps["kpi"]["effectif_officiel"] is None

    classeur = api.get("/api/v1/statistiques/export/xlsx/", **auth)
    assert classeur.status_code == 200
    assert classeur.content[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(classeur.content)) as archive:
        feuille = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
        styles = archive.read("xl/styles.xml").decode("utf-8")
        noms = archive.namelist()
    assert "Structure" in feuille
    assert "RÉPUBLIQUE DE CÔTE D'IVOIRE" in feuille
    assert "MINISTÈRE DU PORTEFEUILLE DE L'ÉTAT ET DES ENTREPRISES PUBLIQUES" in feuille
    assert "FFFF8200" in styles and "FF009A44" in styles
    assert "headerFooter" in feuille and "legacyDrawingHF" in feuille
    assert "&amp;L&amp;G</oddHeader>" in feuille and "&amp;R&amp;G" not in feuille
    assert "xl/media/entete.png" in noms
    with zipfile.ZipFile(io.BytesIO(classeur.content)) as archive:
        dessin = archive.read("xl/drawings/entete1.xml").decode("utf-8")
        entete = archive.read("xl/media/entete.png")
    assert '<xdr:col>0</xdr:col>' in dessin and "rIdArmes" not in dessin
    from PIL import Image

    sceau = Image.open(io.BytesIO(entete)).convert("RGBA")
    assert sceau.getpixel((0, 0))[3] == 0
    assert sceau.getpixel((120, sceau.height // 2))[3] == 255

    synthese = api.get("/api/v1/statistiques/export/pdf/", **auth)
    assert synthese.status_code == 200
    assert synthese.content.startswith(b"%PDF")
    assert b"reporter" in synthese.content
    assert b"(Report)" in synthese.content

    diaporama = api.get("/api/v1/statistiques/export/pptx/?structure=drh", **auth)
    assert diaporama.status_code == 200
    assert diaporama.content[:2] == b"PK"
    with zipfile.ZipFile(io.BytesIO(diaporama.content)) as archive:
        slide = archive.read("ppt/slides/slide1.xml").decode("utf-8")
    assert "Observatoire" in slide

    refus = api.post("/api/v1/statistiques/planifier/", {"echeance": "2000-01-01", "objet": "Point"}, format="json", **auth)
    assert refus.status_code == 400
    plan = api.post(
        "/api/v1/statistiques/planifier/",
        {"echeance": "2099-01-15", "objet": "Point sur les effectifs"},
        format="json",
        **auth,
    )
    assert plan.status_code == 201


def test_tableaux_croises_dynamiques(api):
    from personnel.models import Absence, Agent, CompositionStatistique

    auth = _auth(api)
    catalogue = api.get("/api/v1/statistiques/catalogue/", **auth)
    assert catalogue.status_code == 200
    sources = {item["code"]: item for item in catalogue.json()["sources"]}
    assert {"agents", "absences"} <= set(sources)
    assert "agent.corps" in [item["code"] for item in sources["absences"]["champs"]]
    assert "age" in [item["code"] for item in sources["agents"]["mesures"] if item["numerique"]]

    cube = api.get("/api/v1/statistiques/cube/?source=agents&champs=corps,sexe", **auth)
    assert cube.status_code == 200
    personnes = api.get("/api/v1/statistiques/agents/?source=agents&champs=sexe", **auth)
    assert personnes.status_code == 200, personnes.content
    liste = personnes.json()
    assert liste["champs"][0]["code"] == "sexe"
    assert {ligne["valeurs"][0] for ligne in liste["lignes"]} <= {"Homme", "Femme", "Non renseigné"}
    assert len(liste["lignes"]) == Agent.objects.count()
    assert all(ligne["matricule"] and ligne["nom"] for ligne in liste["lignes"])
    assert api.get("/api/v1/statistiques/agents/?source=enveloppes&champs=ligne", **auth).status_code == 400
    corps = cube.json()
    assert [item["code"] for item in corps["champs"]] == ["corps", "sexe"]
    assert corps["total"] == Agent.objects.count()
    assert sum(groupe["n"] for groupe in corps["groupes"]) == corps["total"]
    assert {"Homme", "Femme"} <= {groupe["v"][1] for groupe in corps["groupes"]}
    assert all(len(groupe["v"]) == 2 for groupe in corps["groupes"])

    jours = api.get("/api/v1/statistiques/cube/?source=absences&champs=agent.sexe", **auth).json()
    assert jours["total"] == Absence.objects.count()
    somme = sum(groupe["m"]["jours"][0] for groupe in jours["groupes"] if "jours" in groupe["m"])
    assert somme == sum(Absence.objects.values_list("jours", flat=True))

    croise = api.get(
        "/api/v1/statistiques/cube/?source=agents&champs=sexe,x.absences.presence&croisements=absences,notations",
        **auth,
    ).json()
    assert croise["total"] == Agent.objects.count()
    jours_croises = sum(groupe["m"]["x.absences.jours"][0] for groupe in croise["groupes"])
    assert jours_croises == sum(Absence.objects.values_list("jours", flat=True))
    avec = sum(groupe["n"] for groupe in croise["groupes"] if groupe["v"][1] == "Oui")
    assert avec == Agent.objects.filter(absences__isnull=False).distinct().count()
    sources_croisees = {item["code"]: item for item in sources["agents"]["croisements"]}
    assert sources_croisees["absences"]["possible"] is True
    assert sources_croisees["sessions"]["possible"] is False
    impossible = api.get("/api/v1/statistiques/cube/?source=absences&croisements=sanctions", **auth)
    assert impossible.status_code == 400
    assert "Dossiers agents" in impossible.json()["detail"]
    sans_croisement = api.get("/api/v1/statistiques/cube/?source=agents&champs=x.absences.presence", **auth)
    assert sans_croisement.status_code == 400

    detail = api.get(
        "/api/v1/statistiques/cube/?source=agents&champs=corps,x.absences.nature&croisements=absences",
        **auth,
    ).json()
    assert detail["detail"] == "absences"
    assert sum(groupe["n"] for groupe in detail["groupes"]) == Absence.objects.count()
    assert detail["total"] == Agent.objects.filter(absences__isnull=False).distinct().count()
    assert all(groupe["a"] for groupe in detail["groupes"])
    assert "age" not in detail["mesures"]
    deux_details = api.get(
        "/api/v1/statistiques/cube/?source=agents&champs=x.absences.nature,x.sanctions.nature&croisements=absences,sanctions",
        **auth,
    )
    assert deux_details.status_code == 400
    annee = Absence.objects.order_by("debut").first().debut.year
    periode = api.get(
        "/api/v1/statistiques/cube/?source=agents&champs=sexe&croisements=absences"
        f'&periodes={{"absences":{{"de":{annee},"a":{annee}}}}}',
        **auth,
    ).json()
    assert periode["periodes"] == {"absences": {"de": annee, "a": annee}}
    jours_annee = sum(groupe["m"]["x.absences.jours"][0] for groupe in periode["groupes"])
    assert jours_annee == sum(Absence.objects.filter(debut__year=annee).values_list("jours", flat=True))

    assert api.get("/api/v1/statistiques/cube/?source=agents&champs=matricule", **auth).status_code == 400
    assert api.get("/api/v1/statistiques/cube/?source=inconnue", **auth).status_code == 400

    configuration = {
        "source": "agents",
        "lignes": ["corps"],
        "colonnes": ["sexe"],
        "filtres": ["situation"],
        "valeurs": [{"mesure": "nombre"}, {"mesure": "age", "agregat": "moyenne"}],
        "selections": {"situation": {"exclus": ["Retraité"]}, "inconnu": {"exclus": ["x"]}},
        "graphique": {"forme": "anneau", "etiquettes": False},
        "croisements": ["absences"],
        "nom_auto": True,
    }
    cree = api.post(
        "/api/v1/statistiques/compositions/",
        {"nom": "Effectif par corps et par sexe", "configuration": configuration},
        format="json",
        **auth,
    )
    assert cree.status_code == 201
    identifiant = cree.json()["id"]
    assert cree.json()["mien"] is True
    enregistree = cree.json()["configuration"]
    assert enregistree["lignes"] == ["corps"]
    assert enregistree["valeurs"][0] == {"mesure": "nombre", "agregat": "nombre", "affichage": "valeur"}
    assert enregistree["valeurs"][1]["agregat"] == "moyenne"
    assert enregistree["selections"] == {"situation": {"exclus": ["Retraité"]}}
    assert enregistree["graphique"]["forme"] == "anneau"
    assert enregistree["graphique"]["etiquettes"] is False
    assert enregistree["croisements"] == ["absences"]
    assert enregistree["nom_auto"] is True

    doublon = api.post(
        "/api/v1/statistiques/compositions/",
        {"nom": "Doublon", "configuration": {**configuration, "colonnes": ["corps"]}},
        format="json",
        **auth,
    )
    assert doublon.status_code == 400
    somme_texte = api.post(
        "/api/v1/statistiques/compositions/",
        {"nom": "Somme impossible", "configuration": {**configuration, "valeurs": [{"mesure": "nombre", "agregat": "somme"}]}},
        format="json",
        **auth,
    )
    assert somme_texte.status_code == 400

    liste = api.get("/api/v1/statistiques/compositions/", **auth)
    assert liste.status_code == 200
    assert any(item["id"] == identifiant for item in liste.json())

    renomme = api.patch(
        f"/api/v1/statistiques/compositions/{identifiant}/",
        {"nom": "Parité par corps"},
        format="json",
        **auth,
    )
    assert renomme.status_code == 200
    assert renomme.json()["nom"] == "Parité par corps"
    assert renomme.json()["configuration"]["colonnes"] == ["sexe"]

    ancienne = CompositionStatistique.objects.create(
        auteur=CompositionStatistique.objects.get(pk=identifiant).auteur,
        nom="Ancienne composition",
        sujet="agents",
        mesure="nombre",
        axe_lignes="agents.corps",
        axe_colonnes="absences.nature",
        filtres=[{"dimension": "agents.sexe", "valeur": "F"}],
        volets=["agents", "absences"],
    )
    convertie = api.get(f"/api/v1/statistiques/compositions/{ancienne.pk}/", **auth).json()["configuration"]
    assert convertie["source"] == "absences"
    assert convertie["lignes"] == ["agent.corps"]
    assert convertie["colonnes"] == ["nature"]
    assert convertie["filtres"] == ["agent.sexe"]
    assert convertie["selections"] == {"agent.sexe": {"inclus": ["Femme"]}}

    autre = api.post(
        "/api/v1/auth/login/",
        {"matricule": "349812K", "password": "Sigrh-Dev-2026"},
        format="json",
    )
    assert autre.status_code == 200
    auth_autre = {"HTTP_AUTHORIZATION": f"Token {autre.json()['token']}"}
    refus = api.delete(f"/api/v1/statistiques/compositions/{identifiant}/", **auth_autre)
    assert refus.status_code == 403
    assert CompositionStatistique.objects.filter(pk=identifiant).exists()

    retire = api.delete(f"/api/v1/statistiques/compositions/{identifiant}/", **auth)
    assert retire.status_code == 204
    assert not CompositionStatistique.objects.filter(pk=identifiant).exists()


def test_cube_annee_de_depart_a_la_retraite_suit_la_regle_unique(api):
    from datetime import date

    from personnel.retraite import annee_depart

    auth = _connexion(api, "DRH-2018-044")
    cube = api.get("/api/v1/statistiques/cube/?source=agents&champs=annee_depart_retraite,annee_naissance,grade", **auth)
    assert cube.status_code == 200
    donnees = cube.json()
    position = {champ["code"]: rang for rang, champ in enumerate(donnees["champs"])}
    verifies = 0
    for groupe in donnees["groupes"]:
        depart, naissance, grade = (groupe["v"][position[code]] for code in ("annee_depart_retraite", "annee_naissance", "grade"))
        if not naissance.isdigit():
            assert depart == "Date de naissance non renseignée"
            continue
        assert depart == str(annee_depart(date(int(naissance), 1, 1), "" if grade == "Non renseigné" else grade))
        verifies += 1
    assert verifies


def test_etats_statistiques_composes_et_champs_de_structure(api):
    from personnel.models import EtatStatistique

    auth = _connexion(api, "DRH-2018-044")

    # Les champs ajoutés pour les états : programme, catégorie d'après le grade, famille d'emploi, tranches d'âge détaillées.
    cube = api.get(
        "/api/v1/statistiques/cube/?source=agents&champs=programme,categorie_statutaire,famille_emploi,tranche_age_detail,sexe",
        **auth,
    )
    assert cube.status_code == 200
    donnees = cube.json()
    assert {champ["code"] for champ in donnees["champs"]} == {"programme", "categorie_statutaire", "famille_emploi", "tranche_age_detail", "sexe"}
    assert sum(groupe["n"] for groupe in donnees["groupes"]) == donnees["total"]
    position = {champ["code"]: rang for rang, champ in enumerate(donnees["champs"])}
    tranches = {groupe["v"][position["tranche_age_detail"]] for groupe in donnees["groupes"]}
    assert tranches <= {"Moins de 25 ans", "25 à 34 ans", "35 à 44 ans", "45 à 54 ans", "55 à 59 ans", "60 ans et plus", "Non renseigné"}
    categories = {groupe["v"][position["categorie_statutaire"]] for groupe in donnees["groupes"]}
    assert categories <= {"Catégorie A", "Catégorie B", "Catégorie C", "Catégorie D", "Non renseigné", "Non classé"}

    corps = {
        "nom": "État du personnel",
        "modele": "etat-du-personnel",
        "configuration": {
            "titre": "État du personnel",
            "synthese": True,
            "blocs": [
                {
                    "id": "ages",
                    "redaction": "age",
                    "kicker": "GRAPHIQUE 3",
                    "titre_auto": True,
                    "commentaires": None,
                    "anneau": True,
                    "config": {
                        "source": "agents",
                        "lignes": ["tranche_age_detail"],
                        "colonnes": ["sexe"],
                        "graphique": {"forme": "pyramide", "couleurs": ["#14365d", "pas-une-couleur", "#2A9D8F"]},
                    },
                },
                {"id": "libre", "redaction": "inconnue", "commentaires": ["  Premier point  ", "", "Second point"], "config": {"source": "agents"}},
            ],
        },
    }
    cree = api.post("/api/v1/statistiques/etats/", corps, format="json", **auth)
    assert cree.status_code == 201
    identifiant = cree.json()["id"]
    assert cree.json()["mien"] is True
    blocs = cree.json()["configuration"]["blocs"]
    assert len(blocs) == 2
    assert blocs[0]["config"]["graphique"]["forme"] == "pyramide"
    assert blocs[0]["config"]["graphique"]["couleurs"] == ["#14365D", "#2A9D8F"]
    assert blocs[0]["anneau"] is True
    assert blocs[0]["commentaires"] is None
    assert blocs[1]["redaction"] == "libre"
    assert blocs[1]["commentaires"] == ["Premier point", "Second point"]
    assert blocs[1]["anneau"] is False

    assert api.post("/api/v1/statistiques/etats/", {**corps, "nom": " "}, format="json", **auth).status_code == 400
    sans_bloc = api.post("/api/v1/statistiques/etats/", {**corps, "configuration": {"blocs": []}}, format="json", **auth)
    assert sans_bloc.status_code == 400

    assert any(item["id"] == identifiant for item in api.get("/api/v1/statistiques/etats/", **auth).json())
    renomme = api.patch(f"/api/v1/statistiques/etats/{identifiant}/", {"nom": "Effectifs 2026"}, format="json", **auth)
    assert renomme.status_code == 200
    assert renomme.json()["nom"] == "Effectifs 2026"
    assert len(renomme.json()["configuration"]["blocs"]) == 2

    autre = api.post("/api/v1/auth/login/", {"matricule": "349812K", "password": "Sigrh-Dev-2026"}, format="json")
    auth_autre = {"HTTP_AUTHORIZATION": f"Token {autre.json()['token']}"}
    assert api.patch(f"/api/v1/statistiques/etats/{identifiant}/", {"nom": "Piraté"}, format="json", **auth_autre).status_code == 403
    assert api.delete(f"/api/v1/statistiques/etats/{identifiant}/", **auth_autre).status_code == 403
    assert EtatStatistique.objects.filter(pk=identifiant).exists()

    assert api.delete(f"/api/v1/statistiques/etats/{identifiant}/", **auth).status_code == 204
    assert not EtatStatistique.objects.filter(pk=identifiant).exists()


def test_le_type_d_agent_se_deduit_de_la_categorie_du_grade(api):
    from personnel.models import Agent

    auth = _connexion(api, "DRH-2018-044")
    for matricule, grade in [("TYPE-1", "A3"), ("TYPE-2", "B1"), ("TYPE-3", "C2"), ("TYPE-4", "D1"), ("TYPE-5", ""), ("TYPE-6", "Z9")]:
        Agent.objects.create(matricule=matricule, nom="TEST", prenoms="Test", initiales="TT", corps="—", grade=grade, echelon="—")

    cube = api.get("/api/v1/statistiques/cube/?source=agents&champs=categorie_fonction,grade", **auth).json()
    position = {champ["code"]: rang for rang, champ in enumerate(cube["champs"])}
    assert sum(groupe["n"] for groupe in cube["groupes"]) == cube["total"]

    # A conception, B application, C et D exécution ; un grade vide n'est pas renseigné, une autre lettre n'est pas classée.
    attendu = {"A": "Conception", "B": "Application", "C": "Exécution", "D": "Exécution"}
    paires = {}
    for groupe in cube["groupes"]:
        type_agent, grade = groupe["v"][position["categorie_fonction"]], groupe["v"][position["grade"]]
        grade = "" if grade == "Non renseigné" else grade  # le cube nomme ainsi un champ vide
        assert type_agent == attendu.get(grade[:1].upper(), "Non classé" if grade else "Non renseigné")
        paires[grade] = type_agent
    assert paires["A3"] == "Conception"
    assert paires["B1"] == "Application"
    assert paires["C2"] == paires["D1"] == "Exécution"
    assert paires[""] == "Non renseigné"
    assert paires["Z9"] == "Non classé"


def test_un_etat_garde_ses_blocs_par_programme_et_par_type_d_agent(api):
    auth = _connexion(api, "DRH-2018-044")
    blocs = [
        {"id": "programmes", "redaction": "programmes", "config": {"source": "agents", "lignes": ["programme"], "colonnes": ["sexe"]}},
        {"id": "types", "redaction": "types_agents", "anneau": True, "config": {"source": "agents", "lignes": ["categorie_fonction"], "colonnes": ["sexe"]}},
    ]
    cree = api.post("/api/v1/statistiques/etats/", {"nom": "Programmes et types", "configuration": {"blocs": blocs}}, format="json", **auth)
    assert cree.status_code == 201
    gardes = cree.json()["configuration"]["blocs"]
    assert [bloc["redaction"] for bloc in gardes] == ["programmes", "types_agents"]
    assert gardes[1]["anneau"] is True
    assert gardes[1]["config"]["lignes"] == ["categorie_fonction"]


def test_les_structures_d_un_etat_suivent_la_hierarchie_des_parametres(api):
    from personnel.models import Agent, EntiteTutelle

    auth = _connexion(api, "DRH-2018-044")
    cabinet = EntiteTutelle.objects.get(code="cabinet")
    orpheline = EntiteTutelle.objects.create(code="direction-test", nom="Direction Test", pole=cabinet.pole, niveau="direction-centrale")
    EntiteTutelle.objects.create(code="sd-test", nom="Sous-direction Test", pole=cabinet.pole, niveau="sous-direction", parent=orpheline)

    def agent(matricule, **structure):
        Agent.objects.create(matricule=matricule, nom="TEST", prenoms="Test", initiales="TT", corps="—", grade="—", echelon="—", **structure)

    # Un service profond remonte à sa direction centrale ; une direction centrale sans direction générale tient les deux rangs.
    agent("HIER-1", structure="Service des Actes", service="Service des Actes", sous_direction="Sous-direction Carrières et Actes", direction="Direction des Ressources Humaines")
    agent("HIER-2", structure="Cabinet", direction="Cabinet")
    agent("HIER-3", structure="Sous-direction Test", sous_direction="Sous-direction Test", direction="Direction Test")
    agent("HIER-4", structure="Direction Inconnue", direction="Direction Inconnue")

    cube = api.get("/api/v1/statistiques/cube/?source=agents&champs=direction_generale,direction_centrale", **auth).json()
    assert sum(groupe["n"] for groupe in cube["groupes"]) == cube["total"]
    paires = {tuple(groupe["v"]): groupe["n"] for groupe in cube["groupes"]}
    assert paires[("Cabinet", "Direction des Ressources Humaines")] >= 1
    assert paires[("Cabinet", "Cabinet")] >= 1
    assert paires[("Direction Test", "Direction Test")] == 1
    assert paires[("Hors organigramme", "Direction Inconnue")] == 1

    # Rien au-dessous de la direction centrale : aucune sous-direction ni aucun service ne devient une ligne.
    retenues = set(EntiteTutelle.objects.filter(niveau__in=("direction-generale", "direction-centrale")).values_list("nom", flat=True))
    plus_bas = set(EntiteTutelle.objects.filter(niveau__in=("sous-direction", "service")).values_list("nom", flat=True)) - retenues
    assert not {valeur for paire in paires for valeur in paire} & plus_bas

    # Le tableau n'a qu'un en-tête pour les deux niveaux : « Structure ».
    catalogue = api.get("/api/v1/statistiques/catalogue/", **auth).json()
    champs = {champ["code"]: champ for champ in next(source for source in catalogue["sources"] if source["code"] == "agents")["champs"]}
    assert champs["direction_generale"]["ensemble"] == champs["direction_centrale"]["ensemble"] == "Structure"
    assert champs["direction"]["ensemble"] == ""


def test_seul_le_cabinet_est_detaille_par_ses_directions(api):
    """L'état du personnel s'en tient aux directions générales ; le Cabinet seul se détaille par ses directions."""
    from personnel.models import Agent, EntiteTutelle

    auth = _connexion(api, "DRH-2018-044")
    dgpe = EntiteTutelle.objects.get(code="dgpe")
    EntiteTutelle.objects.create(code="dc-test-dgpe", nom="Direction Test DGPE", pole=dgpe.pole, niveau="direction-centrale", parent=dgpe)

    def agent(matricule, **structure):
        Agent.objects.create(matricule=matricule, nom="TEST", prenoms="Test", initiales="TT", corps="—", grade="—", echelon="—", **structure)

    agent("CAB-1", structure="Direction des Ressources Humaines", direction="Direction des Ressources Humaines")
    agent("CAB-2", structure="Cabinet", direction="Cabinet")
    agent("DGPE-1", structure="Direction Test DGPE", direction="Direction Test DGPE")
    agent("DGPE-2", structure=dgpe.nom, direction=dgpe.nom)
    agent("INC-1", structure="Direction Inconnue", direction="Direction Inconnue")

    cube = api.get("/api/v1/statistiques/cube/?source=agents&champs=direction_generale,direction_cabinet", **auth).json()
    assert sum(groupe["n"] for groupe in cube["groupes"]) == cube["total"]
    paires = {tuple(groupe["v"]): groupe["n"] for groupe in cube["groupes"]}
    assert paires[("Cabinet", "Direction des Ressources Humaines")] >= 1
    assert paires[("Cabinet", "Cabinet (hors directions)")] >= 1  # ceux du Cabinet qu'aucune de ses directions n'accueille
    # Une direction générale autre que le Cabinet tient une seule ligne : sa direction centrale remonte à elle.
    assert paires[(dgpe.nom, dgpe.nom)] >= 2
    assert not [paire for paire in paires if paire[0] == dgpe.nom and paire[1] != dgpe.nom]
    assert "Direction Test DGPE" not in {valeur for paire in paires for valeur in paire}
    # Un rattachement absent des paramètres n'apparaît pas sous son libellé brut : ce découpage ne montre que l'organigramme.
    assert paires[("Hors organigramme", "Hors organigramme")] >= 1
    assert "Direction Inconnue" not in {valeur for paire in paires for valeur in paire}

    # Le champ « Structure » du tableau croisé se présente de la même façon, sur une seule colonne : jamais le libellé brut saisi.
    seul = api.get("/api/v1/statistiques/cube/?source=agents&champs=structure", **auth).json()
    assert sum(groupe["n"] for groupe in seul["groupes"]) == seul["total"]
    lignes = {groupe["v"][0]: groupe["n"] for groupe in seul["groupes"]}
    assert lignes["Direction des Ressources Humaines"] >= 1
    assert lignes["Cabinet (hors directions)"] >= 1
    assert lignes[dgpe.nom] >= 2
    assert lignes["Hors organigramme"] >= 1
    assert not {"Direction Test DGPE", "Direction Inconnue", "Cabinet"} & set(lignes)
    sources = api.get("/api/v1/statistiques/catalogue/", **auth).json()["sources"]
    champs = {champ["code"]: champ for champ in next(source for source in sources if source["code"] == "agents")["champs"]}
    assert champs["structure"]["ensemble"] == "Structure"
    # « Structure » s'ouvre en hiérarchie : le Cabinet porte ses directions. Les autres sources y accèdent par les champs de l'agent.
    assert champs["structure"]["niveaux"] == ["direction_generale", "direction_cabinet"]
    assert champs["direction"]["niveaux"] == []
    absences = next(source for source in sources if source["code"] == "absences")
    assert {champ["code"]: champ for champ in absences["champs"]}["agent.structure"]["niveaux"] == ["agent.direction_generale", "agent.direction_cabinet"]

    # Ouverte en hiérarchie, la structure compte chaque agent une fois : le Cabinet et ses directions sur deux niveaux.
    hierarchie = api.get("/api/v1/statistiques/cube/?source=agents&champs=direction_generale,direction_cabinet", **auth).json()
    assert sum(groupe["n"] for groupe in hierarchie["groupes"]) == hierarchie["total"] == seul["total"]
    sous_le_cabinet = {groupe["v"][1] for groupe in hierarchie["groupes"] if groupe["v"][0] == "Cabinet"}
    assert {"Cabinet (hors directions)", "Direction des Ressources Humaines"} <= sous_le_cabinet

    catalogue = api.get("/api/v1/statistiques/catalogue/", **auth).json()
    champs = {champ["code"]: champ for champ in next(source for source in catalogue["sources"] if source["code"] == "agents")["champs"]}
    assert champs["direction_cabinet"]["ensemble"] == "Structure"


def test_calendrier_annuel_des_conges_reste_ouvert_chez_l_agent(api):
    from django.contrib.auth.models import User

    from personnel.models import Agent, Notification, PlanConge, Profil

    rh = _connexion(api, "411904C")
    agent_nom = "394812H"
    silencieux = "318490K"
    chef_nom = "349812K"
    chef_user = User.objects.get(username=chef_nom)
    Profil.objects.filter(user__username__in=[agent_nom, silencieux]).update(superieur=chef_user)
    Agent.objects.filter(matricule__in=[agent_nom, silencieux]).update(conges_acquis=30, conges_consommes=0)  # droit de référence : 30 jours
    url = "/api/v1/conges/planification/"

    # Aucune campagne à lancer : le calendrier est ouvert chez l'agent.
    agent = _connexion(api, agent_nom)
    vue = api.get(url, **agent).json()
    assert vue["formulaire"] is True and "campagne" not in vue
    depose = api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-08-04"}, format="json", **agent)
    assert depose.status_code == 200
    plan = PlanConge.objects.get(agent__username=agent_nom)
    assert plan.exercice == 2026 and plan.palier == "hierarchie" and plan.chez.username == chef_nom

    # Il peut changer d'avis tant que son N+1 n'a rien validé.
    assert api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-07-13", "fin": "2026-08-11"}, format="json", **agent).status_code == 200

    # Le N+1 modifie avec un motif, puis le plan quitte son niveau.
    chef = _connexion(api, chef_nom)
    sans_motif = api.post(f"{url}{plan.id}/transmettre/", {"debut": "2026-07-20", "fin": "2026-08-18"}, format="json", **chef)
    assert sans_motif.status_code == 400
    avec_motif = api.post(
        f"{url}{plan.id}/transmettre/",
        {"debut": "2026-07-20", "fin": "2026-08-18", "motif": "Présence requise les deux premières semaines de juillet."},
        format="json",
        **chef,
    )
    assert avec_motif.status_code == 200
    assert Notification.objects.filter(destinataire__username=agent_nom, titre="Vos congés ont été modifiés").exists()
    plan.refresh_from_db()
    assert plan.palier == "publie"  # le N+1 valide seul : le calendrier est validé
    # Validé par le N+1 : l'agent ne le modifie plus directement.
    assert api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-08-03", "fin": "2026-09-01"}, format="json", **agent).status_code == 409

    # Un agent qui n'a rien choisi : son responsable fixe ses dates à tout moment ; un autre agent n'y peut rien.
    assert api.post(f"{url}fixer/", {"exercice": 2026, "matricule": silencieux, "debut": "2026-08-03", "fin": "2026-09-01"}, format="json", **agent).status_code == 403
    fixe = api.post(f"{url}fixer/", {"exercice": 2026, "matricule": silencieux, "debut": "2026-08-03", "fin": "2026-09-01"}, format="json", **chef)
    assert fixe.status_code == 200
    assert any(item["matricule"] == silencieux for item in fixe.json()["plans"])
    assert Notification.objects.filter(destinataire__username=silencieux, titre="Vos congés ont été fixés").exists()
    impose = PlanConge.objects.get(agent__username=silencieux)
    assert impose.origine == "chef" and impose.chez.username == chef_nom

    etat = api.get(f"{url}export/", **rh)
    assert etat.status_code == 200
    assert etat["Content-Type"] == "application/pdf"
    assert etat.content.startswith(b"%PDF")


def test_le_n_plus_un_harmonise_et_valide_seul_l_equipe_les_conges_sont_arretes(api):
    from django.contrib.auth.models import User

    from personnel.models import Agent, Notification, PlanConge, Profil

    url = "/api/v1/conges/planification/"
    rh, drh = _connexion(api, "411904C"), _connexion(api, "DRH-2018-044")
    chef_nom = "349812K"
    equipe = ["394812H", "318490K"]
    Profil.objects.filter(user__username__in=equipe).update(superieur=User.objects.get(username=chef_nom))
    Agent.objects.filter(matricule__in=equipe).update(conges_acquis=30, conges_consommes=0)
    marie, paul, chef = _connexion(api, equipe[0]), _connexion(api, equipe[1]), _connexion(api, chef_nom)

    # Deux collaborateurs se placent en partie sur les mêmes jours.
    assert api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-08-04"}, format="json", **marie).status_code == 200
    assert api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-07-20", "fin": "2026-08-18"}, format="json", **paul).status_code == 200

    # Le N+1 voit les calendriers de toute son équipe et leur chevauchement.
    vue = api.get(f"{url}?exercice=2026", **chef).json()
    assert vue["role"] == "chef" and {p["matricule"] for p in vue["plans"]} >= set(equipe)
    assert len(vue["chevauchements"]) == 1
    recouvrement = vue["chevauchements"][0]
    assert (recouvrement["debut"], recouvrement["fin"], recouvrement["jours"]) == ("2026-07-20", "2026-08-04", 16)

    # Valider l'équipe sans avoir tranché le chevauchement demande une confirmation explicite.
    refus = api.post(f"{url}valider-equipe/", {"exercice": 2026}, format="json", **chef)
    assert refus.status_code == 409 and refus.json()["chevauchements"]
    # Les agents ne valident rien ; le N+1 valide pour toute l'équipe d'un coup.
    assert api.post(f"{url}valider-equipe/", {"exercice": 2026}, format="json", **marie).status_code == 409
    valide = api.post(f"{url}valider-equipe/", {"exercice": 2026, "chevauchements_acceptes": True}, format="json", **chef)
    assert valide.status_code == 200
    # Le N+1 valide seul : le calendrier est validé, sans visa de l'équipe RH ni du DRH.
    assert set(PlanConge.objects.filter(agent__username__in=equipe).values_list("palier", flat=True)) == {"publie"}
    assert Notification.objects.filter(destinataire__username=equipe[0], titre="Calendrier validé").exists()
    assert api.post(f"{url}soumettre/", {"exercice": 2026}, format="json", **chef).status_code == 403
    assert api.post(f"{url}soumettre/", {"exercice": 2026}, format="json", **rh).status_code == 409  # rien n'attend l'équipe RH
    assert api.post(f"{url}publier/", {"exercice": 2026}, format="json", **drh).status_code == 409  # rien n'attend le DRH

    # Le DRH ne donne aucun visa : il a la situation centralisée des congés.
    central = api.get(f"{url}?exercice=2026", **drh).json()
    assert central["role"] == "final" and central["valideur_final"] == "DRH"
    assert central["centralise"]["deposes"] >= 2 and central["centralise"]["structures"]

def test_sans_n_plus_un_l_equipe_rh_arrete_les_conges_sans_visa_du_drh(api):
    from django.contrib.auth.models import User

    from personnel.models import EntiteTutelle, Notification, PlanConge, PoleMinisteriel, Profil

    url = "/api/v1/conges/planification/"
    structure = EntiteTutelle.objects.filter(code="sous-direction-du-personnel").first() or EntiteTutelle.objects.create(
        code="sous-direction-du-personnel", nom="Sous-direction du Personnel", pole=PoleMinisteriel.objects.first(), niveau="sous-direction",
    )
    sd = User.objects.create_user(username="SD-PERSONNEL", password="Sigrh-Dev-2026")
    daaf = User.objects.create_user(username="DAAF-INTERIM", password="Sigrh-Dev-2026")
    Profil.objects.create(user=daaf, fonction="Directeur des Affaires Administratives et Financières", role="Directeur", interim_drh=True)
    Profil.objects.create(user=sd, fonction="Sous-directeur du personnel", role="Directeur", structure=structure, delegue_drh=True, superieur=daaf)
    marie, paul = User.objects.get(username="394812H"), User.objects.get(username="318490K")
    PlanConge.objects.create(exercice=2026, agent=marie, debut="2026-07-06", fin="2026-08-04", palier="rh")
    rh, drh = _connexion(api, "411904C"), _connexion(api, "DRH-2018-044")
    interimaire = _connexion(api, "DAAF-INTERIM")

    # Un agent sans N+1 : l'équipe RH valide à sa place, sans autre visa. Le DRH et le DAAF n'ont aucun visa à donner.
    vue = api.get(f"{url}?exercice=2026", **drh).json()
    assert vue["role"] == "final" and vue["valideur_final"] == "DRH"
    assert api.post(f"{url}publier/", {"exercice": 2026}, format="json", **interimaire).status_code == 403
    assert api.post(f"{url}soumettre/", {"exercice": 2026}, format="json", **rh).status_code == 200
    assert PlanConge.objects.get(agent=marie).palier == "publie"
    assert Notification.objects.filter(destinataire=marie, titre="Calendrier validé").exists()

    # Poste de DRH vacant : rien ne change, le sous-directeur et le DAAF intérimaire ne visent pas la planification.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Agent")
    PlanConge.objects.create(exercice=2026, agent=paul, debut="2026-08-03", fin="2026-09-01", palier="rh")
    assert api.post(f"{url}soumettre/", {"exercice": 2026}, format="json", **rh).status_code == 200
    assert PlanConge.objects.get(agent=paul).palier == "publie"

def test_veille_du_retour_previent_l_agent_et_son_superieur(api):
    from datetime import timedelta

    from django.contrib.auth.models import User

    from personnel.models import Absence, Agent, InscriptionFormation, Notification, Profil, SessionFormation
    from personnel.retours import surveiller_retours

    # Le jour de l'application (fuseau du projet), pas celui de la machine qui lance les tests.
    aujourd_hui = timezone.localdate()
    agent = Agent.objects.get(matricule="394812H")
    chef = User.objects.get(username="349812K")
    Profil.objects.filter(user__username="394812H").update(superieur=chef)
    Absence.objects.create(
        agent=agent, nature="Congé de test de reprise", debut=aujourd_hui - timedelta(days=4), fin=aujourd_hui,
        jours=4, statut="Arrêté signé", instruction=Absence.Instruction.SIGNE,
    )
    Absence.objects.create(
        agent=agent, nature="Absence refusée de test", debut=aujourd_hui, fin=aujourd_hui,
        jours=1, statut="Invalidée", type_autorisation=Absence.TypeAutorisation.AUTORISATION,
        decision=Absence.Decision.INVALIDEE,
    )
    session = SessionFormation.objects.get(code="perf-donnees")
    session.date_fin = aujourd_hui
    session.annulee = False
    session.save(update_fields=["date_fin", "annulee"])
    InscriptionFormation.objects.filter(demande__agent__matricule="367215R", session=session).update(present=False)

    assert surveiller_retours() > 0
    assert Notification.objects.filter(
        destinataire__username="394812H", titre="Reprise de congé", message__contains="Congé de test de reprise",
    ).exists()
    assert Notification.objects.filter(
        destinataire=chef, titre="Reprise de congé dans votre équipe", message__contains="Congé de test de reprise",
    ).exists()
    assert Notification.objects.filter(
        destinataire__username="394812H", titre="Retour de formation", message__contains=session.libelle,
    ).exists()
    assert Notification.objects.filter(
        destinataire=chef, titre="Retour de formation dans votre équipe", message__contains=session.libelle,
    ).exists()
    assert not Notification.objects.filter(message__contains="Absence refusée de test").exists()
    assert not Notification.objects.filter(
        destinataire__username="367215R", titre="Retour de formation",
    ).exists()
    deja = Notification.objects.count()
    assert surveiller_retours() == 0
    assert Notification.objects.count() == deja

    Absence.objects.create(
        agent=agent, nature="Autorisation de test", debut=aujourd_hui, fin=aujourd_hui,
        jours=1, statut="Validée", type_autorisation=Absence.TypeAutorisation.AUTORISATION,
        decision=Absence.Decision.VALIDEE,
    )
    assert surveiller_retours() == 2
    assert Notification.objects.filter(destinataire__username="394812H", titre="Retour d'absence", message__contains="Autorisation de test").exists()
    assert Notification.objects.filter(destinataire=chef, titre="Retour d'absence dans votre équipe", message__contains="Autorisation de test").exists()


def test_sous_directeur_ne_voit_pas_les_pairs(api):
    from django.contrib.auth.models import User

    from personnel.models import Profil

    directeur = User.objects.create_user("DIR-PAIR", password="Sigrh-Dev-2026")
    Profil.objects.create(user=directeur, role="Directeur", fonction="Directeur")
    gauche = User.objects.create_user("SD-PAIR-1", password="Sigrh-Dev-2026")
    Profil.objects.create(
        user=gauche, role="Sous directeur", fonction="Sous-directeur", superieur=directeur,
    )
    droite = User.objects.create_user("SD-PAIR-2", password="Sigrh-Dev-2026")
    Profil.objects.create(
        user=droite, role="Sous directeur", fonction="Sous-directeur", superieur=directeur,
    )
    agent = User.objects.create_user("AG-PAIR", password="Sigrh-Dev-2026")
    Profil.objects.create(user=agent, role="Agent", fonction="Agent", superieur=gauche)

    jeton = api.post("/api/v1/auth/login/", {"matricule": "SD-PAIR-1", "password": "Sigrh-Dev-2026"}, format="json")
    assert jeton.status_code == 200
    liste = api.get("/api/v1/utilisateurs/", HTTP_AUTHORIZATION=f"Token {jeton.json()['token']}")
    assert liste.status_code == 200
    assert {item["matricule"] for item in liste.json()["utilisateurs"]} == {"SD-PAIR-1", "AG-PAIR"}


def test_chaque_utilisateur_change_son_mot_de_passe(api):
    from personnel.models import Notification

    connexion = api.post("/api/v1/auth/login/", {"matricule": "349812K", "password": "Sigrh-Dev-2026"}, format="json")
    assert connexion.status_code == 200
    ancien_jeton = connexion.json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {ancien_jeton}"}
    route = "/api/v1/me/mot-de-passe/"

    faux = api.post(route, {"actuel": "mauvais", "nouveau": "Ministere-Portefeuille-27", "confirmation": "Ministere-Portefeuille-27"}, format="json", **auth)
    assert faux.status_code == 400
    assert "actuel" in faux.json()["detail"]
    differente = api.post(route, {"actuel": "Sigrh-Dev-2026", "nouveau": "Ministere-Portefeuille-27", "confirmation": "Autre-chose-27"}, format="json", **auth)
    assert differente.status_code == 400
    faible = api.post(route, {"actuel": "Sigrh-Dev-2026", "nouveau": "12345678", "confirmation": "12345678"}, format="json", **auth)
    assert faible.status_code == 400

    change = api.post(route, {"actuel": "Sigrh-Dev-2026", "nouveau": "Ministere-Portefeuille-27", "confirmation": "Ministere-Portefeuille-27"}, format="json", **auth)
    assert change.status_code == 200
    nouveau_jeton = change.json()["token"]
    assert nouveau_jeton != ancien_jeton
    assert api.get("/api/v1/me/", **auth).status_code == 401
    assert api.get("/api/v1/me/", HTTP_AUTHORIZATION=f"Token {nouveau_jeton}").status_code == 200
    assert Notification.objects.filter(destinataire__username="349812K", titre="Mot de passe modifié").exists()

    assert api.post("/api/v1/auth/login/", {"matricule": "349812K", "password": "Sigrh-Dev-2026"}, format="json").status_code == 401
    assert api.post("/api/v1/auth/login/", {"matricule": "349812K", "password": "Ministere-Portefeuille-27"}, format="json").status_code == 200


def _acte_pdf():
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile("acte.pdf", b"%PDF-1.4 test", content_type="application/pdf")


def test_enfants_a_charge_ajout_et_retrait(api, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    token = _token(api)
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    url = "/api/v1/agents/349812K/enfants/"
    incomplet = api.post(url, {"nom": "Koné", "prenoms": "Awa"}, format="json", **auth)
    assert incomplet.status_code == 400
    futur = api.post(url, {"nom": "Koné", "prenoms": "Awa", "sexe": "F", "date_naissance": "2999-01-01", "fichier": _acte_pdf()}, format="multipart", **auth)
    assert futur.status_code == 400
    complet = {"nom": "Koné", "prenoms": "Awa", "sexe": "F", "date_naissance": "2015-04-02", "lieu_naissance": "Bouaké"}
    sans_acte = api.post(url, complet, format="json", **auth)
    assert sans_acte.status_code == 400 and "acte de naissance" in sans_acte.json()["detail"]
    ajout = api.post(url, {**complet, "fichier": _acte_pdf()}, format="multipart", **auth)
    assert ajout.status_code == 201
    enfants = ajout.json()["famille"]["enfants"]
    assert enfants[0]["acte_naissance"]["intitule"].startswith("Acte de naissance d'un enfant")
    assert [(e["nom"], e["sexe"], e["date_naissance"], e["lieu_naissance"]) for e in enfants] == [("KONÉ", "Fille", "2015-04-02", "Bouaké")]
    retrait = api.delete(f"{url}{enfants[0]['id']}/", **auth)
    assert retrait.status_code == 200
    assert retrait.json()["famille"]["enfants"] == []


def test_deposer_document_du_dossier_numerique(api, tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    token = _token(api)
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    url = "/api/v1/agents/349812K/documents/"
    pdf = lambda: SimpleUploadedFile("acte.pdf", b"%PDF-1.4 test", content_type="application/pdf")  # noqa: E731

    assert api.post(url, {"rubrique": "inconnue", "type_document": "cv", "fichier": pdf()}, format="multipart", **auth).status_code == 400
    assert api.post(url, {"rubrique": "diplomes", "type_document": "acte_mariage", "fichier": pdf()}, format="multipart", **auth).status_code == 400
    assert api.post(url, {"rubrique": "diplomes", "type_document": "cv"}, format="multipart", **auth).status_code == 400
    mauvais = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
    assert api.post(url, {"rubrique": "diplomes", "type_document": "cv", "fichier": mauvais}, format="multipart", **auth).status_code == 400

    reponse = api.post(
        url,
        {"rubrique": "etat_civil", "type_document": "acte_naissance_enfant", "precision": "Awa", "date_expiration": "2030-01-31", "fichier": pdf()},
        format="multipart",
        **auth,
    )
    assert reponse.status_code == 201
    corps = reponse.json()
    piece = next(item for item in corps["pieces"] if item["intitule"] == "Acte de naissance d'un enfant — Awa")
    assert piece["categorie"] == "Actes d'état civil"
    assert piece["date_expiration"] == "2030-01-31"
    assert piece["fichier_url"]
    assert [rubrique["code"] for rubrique in corps["catalogue_documents"]] == ["etat_civil", "diplomes", "administratifs"]


def _jeton(api, matricule: str) -> dict:
    login = api.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json")
    assert login.status_code == 200, login.content
    return {"HTTP_AUTHORIZATION": f"Token {login.json()['token']}"}


def _secretaire(api) -> dict:
    """Compte au rôle « Secrétaire », rattaché à la structure du DRH."""
    from django.contrib.auth.models import User
    from personnel.models import Profil

    modele = User.objects.get(username="DRH-2018-044")
    compte = User.objects.create_user("SEC-TEST", password="Sigrh-Dev-2026", first_name="Awa", last_name="Kone")
    Profil.objects.create(user=compte, fonction="Secrétaire de direction", role="Secrétaire", structure=modele.profil.structure)
    # Le secrétariat suit les agents de sa structure : l'agent des tests y est rattaché.
    from personnel.models import Agent

    Agent.objects.filter(matricule="394812H").update(service="", sous_direction="", direction="", structure=modele.profil.structure.nom)
    return _jeton(api, "SEC-TEST")


def _verser_signe(api, secretaire: dict, reference: str):
    from django.core.files.uploadedfile import SimpleUploadedFile

    fichier = SimpleUploadedFile("signe.pdf", b"%PDF-1.4 signe", content_type="application/pdf")
    return api.post(f"/api/v1/secretariat/{reference}/signe/verser/", {"fichier": fichier}, format="multipart", **secretaire)


def test_demande_acte_parcours_complet(api):
    from datetime import timedelta

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/actes-demandes/"

    # Seul l'agent demande en son nom ; le formulaire est contrôlé.
    assert api.post("/api/v1/agents/349812K/actes-demandes/", {"type": "permission", "motif": "x"}, format="json", **agent).status_code == 403
    assert api.post(depot, {"type": "inconnu", "motif": "x"}, format="json", **agent).status_code == 400
    assert api.post(depot, {"type": "attestation-travail", "motif": ""}, format="json", **agent).status_code == 400
    demain = timezone.localdate() + timedelta(days=1)
    assert api.post(depot, {"type": "permission", "motif": "Décès", "debut": demain.isoformat()}, format="json", **agent).status_code == 400
    passe = (timezone.localdate() - timedelta(days=3)).isoformat()
    assert api.post(depot, {"type": "permission", "motif": "Décès", "debut": passe, "fin": demain.isoformat()}, format="json", **agent).status_code == 400

    reponse = api.post(depot, {"type": "attestation-travail", "motif": "Dossier de visa", "destinataire": "Ambassade"}, format="json", **agent)
    assert reponse.status_code == 201
    demande = next(item for item in reponse.json()["demandes"] if item["categorie"] == "acte")
    reference = demande["reference"]
    assert demande["etape"].startswith("Étape 2") and demande["destinataire"] == "Ambassade"
    # Acte RH sans période : pas de N+1, le visa RH, puis le même parcours papier que le congé.
    assert [visa["avis"] for visa in demande["visas"]] == ["Déposée"] + ["En attente"] * 9
    assert [visa["instance"] for visa in demande["visas"]][:3] == ["Requête déposée", "Visa RH ou sous-direction du personnel", "Acte rédigé et imprimé"]
    assert demande["visas"][-1]["instance"] == "Acte remis à l'agent"

    # L'agent ne vise pas sa propre demande ; l'acte n'est pas encore délivré.
    assert api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "valider"}, format="json", **agent).status_code == 403
    assert api.get(f"/api/v1/demandes-actes/{reference}/document/", **agent).status_code == 409
    assert reference in [item["reference"] for item in api.get("/api/v1/demandes-actes/", **drh).json()["a_traiter"]]

    assert api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "refuser"}, format="json", **drh).status_code == 400
    assert api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "valider"}, format="json", **drh).status_code == 200
    final = api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "valider"}, format="json", **drh)
    assert final.status_code == 403

    # Visa RH obtenu : l'acte suit le parcours papier, comme un congé. Rien à télécharger avant le scan du service courrier.
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Demande

    assert Demande.objects.get(reference=reference).etape == "Validée : acte à rédiger"
    assert api.get(f"/api/v1/demandes-actes/{reference}/document/", **agent).status_code == 409
    secretaire_rh = _compte_du_parcours(api, "SEC-RH", "Secrétaire", "sous-direction-du-personnel", "Secrétaire RH")
    secretaire_drh = _compte_du_parcours(api, "SEC-DRH", "Secrétaire", "drh", "Secrétaire du DRH")
    courrier = _compte_du_parcours(api, "COUR-1", "Courrier", "service-courrier", "Agent du service courrier")
    etape = f"/api/v1/conges/actes/{reference}/etape/"
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 403  # le courrier ne rédige pas
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé et imprimé
    assert api.post(etape, {"destinataire": "SEC-DRH"}, format="multipart", **secretaire_rh).status_code == 200  # déposé chez la secrétaire du signataire
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # reçu
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # signé
    assert Demande.objects.get(reference=reference).etape == "Clôturée : acte délivré"
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # remis au courrier
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 200  # reçu au courrier
    assert api.get(f"/api/v1/demandes-actes/{reference}/document/", **agent).status_code == 409
    scan = SimpleUploadedFile("acte.pdf", b"%PDF-1.4 acte", content_type="application/pdf")
    assert api.post(etape, {"fichier": scan}, format="multipart", **courrier).status_code == 200  # daté et scanné
    remis = api.post(etape, {}, format="multipart", **courrier)  # remis à l'agent
    assert remis.status_code == 200 and remis.json()["termine"] is True
    pdf = api.get(f"/api/v1/demandes-actes/{reference}/document/", **agent)
    assert pdf.status_code == 200 and b"".join(pdf.streaming_content).startswith(b"%PDF")

    # Refus motivé : la demande est close, sans acte.
    autre = api.post(depot, {"type": "permission", "motif": "Mariage", "debut": demain.isoformat(), "fin": demain.isoformat()}, format="json", **agent)
    ref2 = [item for item in autre.json()["demandes"] if item["categorie"] == "acte" and item["type_acte"] == "permission"][0]["reference"]
    refus = api.post(f"/api/v1/demandes-actes/{ref2}/decision/", {"sens": "refuser", "motif": "Période de clôture"}, format="json", **drh)
    assert refus.status_code == 200
    assert api.get(f"/api/v1/demandes-actes/{ref2}/document/", **agent).status_code == 409
    assert api.post(f"/api/v1/demandes-actes/{ref2}/decision/", {"sens": "valider"}, format="json", **drh).status_code == 403


def test_permission_et_acte_suivis_chacun_dans_son_onglet(api):
    """Une permission (acte demandé pour une période) se suit sous « Demande de permission » ; une attestation reste sous « Demande d'actes ».
    Celui qui vise les traite toutes dans Mon équipe."""
    from datetime import timedelta

    from personnel.models import Notification

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/actes-demandes/"
    demain = (timezone.localdate() + timedelta(days=1)).isoformat()
    depart = Notification.objects.order_by("-id").values_list("id", flat=True).first() or 0

    assert api.post(depot, {"type": "attestation-travail", "motif": "Dossier de visa"}, format="json", **agent).status_code == 201
    reponse = api.post(depot, {"type": "permission", "motif": "Mariage", "debut": demain, "fin": demain}, format="json", **agent)
    assert reponse.status_code == 201
    demandes = {item["type_acte"]: item for item in reponse.json()["demandes"] if item["categorie"] == "acte"}
    permission, attestation = demandes["permission"], demandes["attestation-travail"]

    # Le front range les demandes d'après leur période : la permission en a une, l'attestation non.
    assert permission["debut"] == demain and attestation["debut"] == ""
    a_traiter = {item["reference"]: item for item in api.get("/api/v1/demandes-actes/", **drh).json()["a_traiter"]}
    assert a_traiter[permission["reference"]]["debut"] == demain and a_traiter[attestation["reference"]]["debut"] == ""

    # Celui qui doit viser est envoyé vers Mon espace › Mon équipe › Demandes en attente de validation.
    nouvelles = Notification.objects.filter(id__gt=depart)
    assert {item.lien for item in nouvelles.filter(titre="Demande de permission à viser")} == {"/app/mon-equipe/validations"}
    assert {item.lien for item in nouvelles.filter(titre="Demande d'acte à viser")} == {"/app/mon-equipe/validations"}

    # Le refus d'une permission ramène l'agent à l'onglet des permissions.
    refus = api.post(f"/api/v1/demandes-actes/{permission['reference']}/decision/", {"sens": "refuser", "motif": "Période de clôture"}, format="json", **drh)
    assert refus.status_code == 200
    avis = Notification.objects.get(id__gt=depart, destinataire__username="394812H", titre="Demande de permission refusée")
    assert avis.lien == "/app/agents?onglet=permissions"


def test_communication_vers_une_structure_choisie_en_cascade(api):
    """Destinataires « une structure » : ses agents (et ceux des structures qu'elle contient), ou ses seuls responsables."""
    from django.contrib.auth.models import User

    from personnel.communication import destinataires_structure, structures_ciblees
    from personnel.models import EntiteTutelle, Publication
    from personnel.rattachement import matricules_des_structures

    auth = _auth(api)
    tableau = api.get("/api/v1/communication/", **auth).json()
    assert tableau["programmes"] and tableau["structures"]
    assert "structure" in {item["code"] for item in tableau["perimetres"]}

    # Une structure qui compte des agents.
    structure = next(
        item for item in EntiteTutelle.objects.exclude(niveau=EntiteTutelle.Niveau.MINISTERE)
        if matricules_des_structures(structures_ciblees(None, item.id))
    )
    agents = matricules_des_structures(structures_ciblees(None, structure.id))
    base = {"nature": "note", "urgence": "urgent", "intitule": "Réunion de service", "corps": "Ordre du jour joint.", "perimetre": "structure"}

    cree = api.post("/api/v1/communication/", {**base, "cible_structure": structure.id}, format="json", **auth)
    assert cree.status_code == 201, cree.content
    assert cree.json()["perimetre_libelle"] == structure.nom and cree.json()["cible"] == len(agents)
    publication = Publication.objects.get(pk=cree.json()["id"])
    assert publication.cible_pole_id == structure.pole_id  # le programme de la structure fait foi

    responsables = api.post("/api/v1/communication/", {**base, "cible_structure": structure.id, "responsables_seulement": "true"}, format="json", **auth)
    assert responsables.status_code == 201
    assert responsables.json()["perimetre_libelle"].endswith("responsables seulement")
    assert responsables.json()["cible"] == len(destinataires_structure(structure.pole_id, structure.id, True))

    # Tout un programme, sans structure plus précise.
    programme = api.post("/api/v1/communication/", {**base, "cible_pole": structure.pole_id}, format="json", **auth)
    assert programme.status_code == 201 and programme.json()["perimetre_libelle"] == f"Programme {structure.pole.nom}"
    assert programme.json()["cible"] >= len(agents)

    # Sans programme ni structure, la saisie est refusée.
    assert api.post("/api/v1/communication/", base, format="json", **auth).status_code == 400

    # Diffusée, elle n'apparaît dans les événements que des agents de la structure.
    Publication.objects.filter(pk=publication.pk).update(statut=Publication.Statut.DIFFUSE)
    dedans = User.objects.filter(username__in=agents, is_active=True).exclude(username="DRH-2018-044").first()
    dehors = User.objects.filter(is_active=True, profil__isnull=False).exclude(username__in=agents).exclude(profil__administrateur=True).first()
    if dedans is not None:
        vus = {item["id"] for item in api.get("/api/v1/evenements/", **_connexion(api, dedans.username)).json()["evenements"]}
        assert publication.pk in vus
    if dehors is not None:
        vus = {item["id"] for item in api.get("/api/v1/evenements/", **_connexion(api, dehors.username)).json()["evenements"]}
        assert publication.pk not in vus


def test_chaine_de_validation_ne_montre_que_les_personnes_concernees(api):
    """Chaque étape nomme qui vise ; une étape que personne ne peut viser est passée et disparaît, sauf la dernière."""
    from django.contrib.auth.models import User
    from django.utils import timezone

    from personnel.demande_acte import AUCUN_VALIDEUR, SANS_OBJET, chaine_affichee, passer_etapes_sans_valideur
    from personnel.models import Agent, Demande, VisaDemande

    drh = User.objects.get(username="DRH-2018-044")
    agent = Agent.objects.exclude(matricule="DRH-2018-044").first()
    aujourd_hui = timezone.localdate()

    def demande_avec(*instances: str) -> Demande:
        demande = Demande.objects.create(
            reference=f"TEST-CHAINE-{Demande.objects.count()}", agent=agent, nature="Attestation", etape=f"Étape 2 : {instances[0]}",
            responsable="Avis attendu", echeance="", depose_le=aujourd_hui, categorie="acte",
        )
        VisaDemande.objects.create(demande=demande, ordre=1, instance="Requête déposée", titulaire=agent.nom_complet, avis="Déposée", date=aujourd_hui)
        for ordre, instance in enumerate(instances, start=2):
            VisaDemande.objects.create(demande=demande, ordre=ordre, instance=instance, avis="En attente")
        return demande

    # Une étape à venir que personne ne peut viser n'est pas montrée ; le visa DRH porte le nom du DRH.
    demande = demande_avec("Visa DRH", "Rôle sans titulaire", "Visa DRH")
    chaine = [(visa.instance, titulaire) for visa, titulaire in chaine_affichee(demande)]
    nom_drh = drh.get_full_name() or drh.username
    assert chaine == [("Requête déposée", agent.nom_complet), ("Visa DRH", nom_drh), ("Visa DRH", nom_drh)]

    # Devenue l'étape en cours, elle est passée : la demande va droit à la suivante.
    VisaDemande.objects.filter(demande=demande, ordre=2).update(avis="Favorable", titulaire=nom_drh, date=aujourd_hui)
    passer_etapes_sans_valideur(demande)
    assert demande.visas.get(ordre=3).avis == SANS_OBJET
    demande.refresh_from_db()
    assert demande.etape == "Étape 4 : Visa DRH"
    assert [visa.ordre for visa, _titulaire in chaine_affichee(demande)] == [1, 2, 4]

    # La dernière étape n'est jamais passée : elle reste, signalée sans valideur.
    derniere = demande_avec("Visa DRH", "Rôle sans titulaire")
    VisaDemande.objects.filter(demande=derniere, ordre=2).update(avis="Favorable", date=aujourd_hui)
    passer_etapes_sans_valideur(derniere)
    assert derniere.visas.get(ordre=3).avis == "En attente"
    assert chaine_affichee(derniere)[-1][1] == AUCUN_VALIDEUR


def test_mon_equipe_ouverte_a_qui_encadre_ou_vise(api):
    """/me/ annonce « encadrant » : Mon espace n'ouvre « Mon équipe » qu'à qui encadre quelqu'un ou tient un rôle de visa."""
    from django.contrib.auth.models import User

    from personnel.models import Profil

    agent = _jeton(api, "394812H")
    profil = Profil.objects.get(user__username="394812H")
    Profil.objects.filter(superieur__username="394812H").update(superieur=None)
    Profil.objects.filter(pk=profil.pk).update(role="Agent")
    assert api.get("/api/v1/me/", **agent).json()["encadrant"] is False

    # Un collaborateur rattaché suffit.
    collaborateur = Profil.objects.exclude(user__username="394812H").first()
    collaborateur.superieur = User.objects.get(username="394812H")
    collaborateur.save(update_fields=["superieur"])
    assert api.get("/api/v1/me/", **agent).json()["encadrant"] is True

    # Un rôle de visa aussi, même sans collaborateur rattaché.
    Profil.objects.filter(superieur__username="394812H").update(superieur=None)
    Profil.objects.filter(pk=profil.pk).update(role="Chef de service")
    assert api.get("/api/v1/me/", **agent).json()["encadrant"] is True


def test_permission_delivree_inscrite_aux_absences_et_quota(api):
    from datetime import timedelta

    from personnel.models import Absence

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/actes-demandes/"
    lundi = timezone.localdate() + timedelta(days=(7 - timezone.localdate().weekday()) % 7 or 7)

    from django.core.files.uploadedfile import SimpleUploadedFile

    def justificatif():
        return SimpleUploadedFile("convocation.pdf", b"%PDF-1.4 test", content_type="application/pdf")

    # Sans justificatif, une autorisation spéciale n'est pas recevable.
    sans = api.post(depot, {"type": "autorisation-speciale", "motif": "x", "debut": lundi.isoformat(), "fin": (lundi + timedelta(days=1)).isoformat()}, format="multipart", **agent)
    assert sans.status_code == 400 and "justificatif" in sans.json()["detail"]

    # Le quota d'autorisations spéciales est contrôlé dès le dépôt.
    trop = api.post(depot, {"type": "autorisation-speciale", "motif": "x", "debut": lundi.isoformat(), "fin": (lundi + timedelta(days=27)).isoformat(), "justificatif": justificatif()}, format="multipart", **agent)
    assert trop.status_code == 400 and "dépasse" in trop.json()["detail"]

    lot = api.post(depot, {"type": "autorisation-speciale", "motif": "Mariage d'un frère", "debut": lundi.isoformat(), "fin": (lundi + timedelta(days=1)).isoformat(), "justificatif": justificatif()}, format="multipart", **agent)
    assert lot.status_code == 201
    reference = next(item for item in lot.json()["demandes"] if item["categorie"] == "acte")["reference"]
    assert not Absence.objects.filter(justificatif=f"Acte {reference}").exists()
    for _ in range(2):
        assert api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "valider"}, format="json", **drh).status_code == 200
    assert not Absence.objects.filter(justificatif=f"Acte {reference}").exists()  # inscrite à la signature de l'acte
    _jusqu_a_la_signature(api, reference)

    absence = Absence.objects.get(justificatif=f"Acte {reference}")
    assert absence.agent.matricule == "394812H"
    assert absence.type_autorisation == "autorisation-speciale" and absence.jours == 2
    assert absence.decision == "validee" and absence.debut == lundi
    dossier = api.get("/api/v1/agents/394812H/", **agent).json()
    assert dossier["conges"]["autorisations_restantes"] == dossier["conges"]["autorisations"] - sum(
        item["jours"] for item in dossier["absences"] if "autorisation" in item["nature"].lower() and item["debut"][:4] == str(timezone.localdate().year)
    )
    assert api.get(f"/api/v1/demandes-actes/{reference}/document/", **agent).status_code == 409


def test_modification_du_dossier_reservee_a_l_agent_et_aux_responsables(api, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    simple = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    enfant = {"nom": "Koné", "prenoms": "Awa", "sexe": "F"}

    # Un agent ne touche pas au dossier d'un autre.
    assert api.post("/api/v1/agents/349812K/enfants/", enfant, format="multipart", **simple).status_code == 403
    assert api.post("/api/v1/agents/349812K/photo/", {}, format="multipart", **simple).status_code == 403
    assert api.post("/api/v1/agents/349812K/piece-identite/", {"type_piece": "cni", "numero": "1"}, format="multipart", **simple).status_code == 403
    assert api.post("/api/v1/agents/349812K/documents/", {"rubrique": "diplomes", "type_document": "cv"}, format="multipart", **simple).status_code == 403
    assert api.delete("/api/v1/agents/349812K/enfants/1/", **simple).status_code == 403

    # Il gère le sien, et le droit est annoncé au front.
    propre = api.post("/api/v1/agents/394812H/enfants/", {**enfant, "fichier": _acte_pdf()}, format="multipart", **simple)
    assert propre.status_code == 201 and propre.json()["modifiable"] is True
    assert api.get("/api/v1/agents/394812H/", **simple).json()["modifiable"] is True

    # Le DRH gère le dossier d'un agent de son périmètre.
    assert api.post("/api/v1/agents/394812H/enfants/", {**enfant, "fichier": _acte_pdf()}, format="multipart", **drh).status_code == 201


def test_justificatif_de_demande_visible_et_fichiers_lisibles_depuis_le_front(api, tmp_path, settings):
    from datetime import timedelta

    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/actes-demandes/"
    jour = (timezone.localdate() + timedelta(days=3)).isoformat()
    base = {"type": "permission-speciale", "motif": "Décès", "debut": jour, "fin": jour}

    mauvais = SimpleUploadedFile("virus.exe", b"MZ")
    assert api.post(depot, {**base, "justificatif": mauvais}, format="multipart", **agent).status_code == 400

    pdf = SimpleUploadedFile("deces.pdf", b"%PDF-1.4 test", content_type="application/pdf")
    reponse = api.post(depot, {**base, "justificatif": pdf}, format="multipart", **agent)
    assert reponse.status_code == 201
    demande = next(item for item in reponse.json()["demandes"] if item["categorie"] == "acte")
    url = demande["justificatif_url"]
    assert url.startswith("/sigrh/media/justificatifs/")

    # Le responsable voit le justificatif dans sa file.
    file_drh = api.get("/api/v1/demandes-actes/", **drh).json()["a_traiter"]
    assert [item["justificatif_url"] for item in file_drh if item["reference"] == demande["reference"]] == [url]

    # Le fichier se lit depuis le front : accès croisé autorisé, et affichable dans la page de même origine.
    lecture = api.get(url, HTTP_ORIGIN="http://127.0.0.1:9100")
    assert lecture.status_code == 200
    assert lecture["Access-Control-Allow-Origin"] == "http://127.0.0.1:9100"
    assert lecture["X-Frame-Options"] == "SAMEORIGIN"


def test_actes_configurables_et_circuit_par_defaut_ou_attribue(api):
    from datetime import timedelta

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/actes-demandes/"

    # Les cinq actes d'origine alimentent la liste déroulante et se retrouvent dans la configuration.
    types = api.get("/api/v1/demandes-actes/", **agent).json()["types"]
    assert [item["libelle"] for item in types][:2] == ["Attestation de travail", "Attestation de présence au poste"]
    configuration = api.get("/api/v1/circuits/configuration/", **drh).json()
    assert len(configuration["elements"]["actes"]) == 7

    # Un nouvel acte se crée dans la configuration ; il apparaît aussitôt dans le choix de l'agent.
    cree = api.post("/api/v1/circuits/actes/", {"libelle": "Certificat de scolarité", "destinataire": True, "justificatif": "Joindre le livret"}, format="json", **drh)
    assert cree.status_code == 201
    acte = cree.json()
    assert acte["code"] == "certificat-de-scolarite" and acte["circuit_id"] is None
    assert api.post("/api/v1/circuits/actes/", {"libelle": "certificat de SCOLARITÉ"}, format="json", **drh).status_code == 400
    assert api.post("/api/v1/circuits/actes/", {"libelle": " "}, format="json", **drh).status_code == 400
    assert "Certificat de scolarité" in [item["libelle"] for item in api.get("/api/v1/demandes-actes/", **agent).json()["types"]]
    modifie = api.put(f"/api/v1/circuits/actes/{acte['id']}/", {"libelle": "Certificat de scolarité des enfants", "periode": False}, format="json", **drh)
    assert modifie.status_code == 200 and modifie.json()["code"] == "certificat-de-scolarite"

    # Sans circuit attribué : circuit par défaut des actes RH, sans N+1 (visa RH, puis le parcours papier du congé).
    defaut = api.post(depot, {"type": acte["code"], "motif": "Inscription"}, format="json", **agent).json()
    visas = next(item for item in defaut["demandes"] if item["type_acte"] == acte["code"])["visas"]
    instances = [visa["instance"] for visa in visas]
    assert instances[:3] == ["Requête déposée", "Visa RH ou sous-direction du personnel", "Acte rédigé et imprimé"] and len(instances) == 10
    assert instances[-1] == "Acte remis à l'agent"
    # Un acte pour une période (permission) demande, comme les congés, l'accord du N+1 : chef de service, DRH, délivrance.
    demain = (timezone.localdate() + timedelta(days=1)).isoformat()
    permission = api.post(depot, {"type": "permission", "motif": "Mariage", "debut": demain, "fin": demain}, format="json", **agent).json()
    visas = next(item for item in permission["demandes"] if item["type_acte"] == "permission")["visas"]
    assert [visa["instance"] for visa in visas][:4] == ["Requête déposée", "Supérieur hiérarchique", "Visa RH ou sous-direction du personnel", "Acte rédigé et imprimé"]

    # Attribué à un circuit configuré : une seule étape, tenue par le Directeur.
    circuit = api.post(
        "/api/v1/circuits/configuration/",
        {"nom": "Circuit court", "etapes": [{"instance": "Directeur", "fonction": "DRH"}], "attributions": [{"famille": "acte", "code": "attestation-travail"}]},
        format="json",
        **drh,
    )
    assert circuit.status_code == 201
    assert circuit.json()["attributions"] == [{"famille": "acte", "code": "attestation-travail", "libelle": "Attestation de travail"}]
    assert api.post("/api/v1/circuits/configuration/", {"nom": "X", "etapes": [{"instance": "Directeur"}], "attributions": [{"famille": "acte", "code": "inconnu"}]}, format="json", **drh).status_code == 400

    court = api.post(depot, {"type": "attestation-travail", "motif": "Visa"}, format="json", **agent).json()
    demande = next(item for item in court["demandes"] if item["type_acte"] == "attestation-travail")
    assert [visa["instance"] for visa in demande["visas"]] == ["Requête déposée", "Supérieur hiérarchique", "Acte délivré"]
    assert demande["etape"].startswith("Étape 2 : Supérieur hiérarchique")
    decision = api.post(f"/api/v1/demandes-actes/{demande['reference']}/decision/", {"sens": "valider"}, format="json", **drh)
    assert decision.status_code == 200
    assert api.get(f"/api/v1/demandes-actes/{demande['reference']}/document/", **agent).status_code == 409

    # Un acte aux demandes en cours ne se retire pas ; une fois traitées, si.
    assert api.delete(f"/api/v1/circuits/actes/{acte['id']}/", **drh).status_code == 409
    ref = next(item for item in defaut["demandes"] if item["type_acte"] == acte["code"])["reference"]
    api.post(f"/api/v1/demandes-actes/{ref}/decision/", {"sens": "valider"}, format="json", **drh)
    # Visa RH obtenu, la demande suit le parcours papier : elle reste en cours jusqu'à la signature de l'acte.
    assert api.delete(f"/api/v1/circuits/actes/{acte['id']}/", **drh).status_code == 409
    secretaire_rh = _compte_du_parcours(api, "SEC-RH", "Secrétaire", "sous-direction-du-personnel", "Secrétaire RH")
    secretaire_drh = _compte_du_parcours(api, "SEC-DRH", "Secrétaire", "drh", "Secrétaire du DRH")
    etape = f"/api/v1/conges/actes/{ref}/etape/"
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé et imprimé
    assert api.post(etape, {"destinataire": "SEC-DRH"}, format="multipart", **secretaire_rh).status_code == 200  # déposé
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # reçu
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # signé
    assert api.delete(f"/api/v1/circuits/actes/{acte['id']}/", **drh).status_code == 200
    assert acte["code"] not in [item["code"] for item in api.get("/api/v1/demandes-actes/", **agent).json()["types"]]


def test_sous_rubriques_d_actes_et_heritage_du_circuit(api):
    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")

    # « Permission spéciale d'absence » est rangée sous « Permission », qui garde son propre sens.
    types = api.get("/api/v1/demandes-actes/", **agent).json()["types"]
    par_code = {item["code"]: item for item in types}
    assert par_code["permission-speciale"]["parent"] == "permission" and par_code["permission"]["parent"] == ""
    codes = [item["code"] for item in types]
    assert codes.index("permission-speciale") == codes.index("permission") + 1

    elements = {item["code"]: item for item in api.get("/api/v1/circuits/configuration/", **drh).json()["elements"]["actes"]}
    assert elements["permission-speciale"]["parent"] == "permission"
    permission_id, speciale_id = elements["permission"]["id"], elements["permission-speciale"]["id"]

    # Un seul niveau ; pas de boucle ; une rubrique qui a des sous-rubriques ne se retire pas.
    assert api.put(f"/api/v1/circuits/actes/{permission_id}/", {"libelle": "Permission", "parent": "permission-speciale"}, format="json", **drh).status_code == 400
    assert api.put(f"/api/v1/circuits/actes/{speciale_id}/", {"libelle": "Permission spéciale d'absence", "parent": "permission-speciale"}, format="json", **drh).status_code == 400
    assert api.post("/api/v1/circuits/actes/", {"libelle": "Sous-sous", "parent": "permission-speciale"}, format="json", **drh).status_code == 400
    assert api.post("/api/v1/circuits/actes/", {"libelle": "Autre", "parent": "inconnue"}, format="json", **drh).status_code == 400
    assert api.delete(f"/api/v1/circuits/actes/{permission_id}/", **drh).status_code == 409

    # Une sous-rubrique se crée sous une rubrique.
    mariage = api.post("/api/v1/circuits/actes/", {"libelle": "Permission de mariage", "parent": "permission", "periode": True}, format="json", **drh)
    assert mariage.status_code == 201 and mariage.json()["parent"] == "permission"

    # Sans circuit propre, une sous-rubrique suit le circuit de sa rubrique.
    api.post(
        "/api/v1/circuits/configuration/",
        {"nom": "Circuit permissions", "etapes": [{"instance": "Directeur", "fonction": "DRH"}], "attributions": [{"famille": "acte", "code": "permission"}]},
        format="json",
        **drh,
    )
    types = {item["code"]: item for item in api.get("/api/v1/demandes-actes/", **agent).json()["types"]}
    assert types["permission"]["circuit"] == ["Directeur"]
    assert types["permission-speciale"]["circuit"] == ["Directeur"]
    assert types["permission-de-mariage"]["circuit"] == ["Directeur"]
    assert types["autorisation-speciale"]["circuit"] == ["Visa du chef de service", "Visa RH ou sous-direction du personnel"]


def test_conges_et_absences_configurables_et_demandables_par_l_agent(api):
    from datetime import timedelta

    agent = _jeton(api, "394812H")
    autre = _jeton(api, "349812K")
    drh = _jeton(api, "DRH-2018-044")
    depot = "/api/v1/agents/394812H/conges/demande/"
    lundi = timezone.localdate() + timedelta(days=(7 - timezone.localdate().weekday()) % 7 or 7)
    periode = {"debut": lundi.isoformat(), "fin": (lundi + timedelta(days=3)).isoformat(), "interim": "Collègue"}

    # Congés : sous-rubriques d'un seul niveau, noms uniques, congé annuel protégé.
    elements = api.get("/api/v1/circuits/configuration/", **drh).json()["elements"]
    annuel = next(item for item in elements["conges"] if item["code"] == "conge-annuel")
    assert all("id" in item for item in elements["conges"] + elements["absences"])
    cree = api.post("/api/v1/circuits/elements/conge/", {"libelle": "Congé d'étude", "parent": ""}, format="json", **drh)
    assert cree.status_code == 201 and cree.json()["code"] == "conge-detude"
    assert api.post("/api/v1/circuits/elements/conge/", {"libelle": "CONGÉ d'étude"}, format="json", **drh).status_code == 400
    sous = api.post("/api/v1/circuits/elements/conge/", {"libelle": "Congé d'étude à l'étranger", "parent": "conge-detude"}, format="json", **drh)
    assert sous.status_code == 201 and sous.json()["parent"] == "conge-detude"
    assert api.post("/api/v1/circuits/elements/conge/", {"libelle": "Trop profond", "parent": sous.json()["code"]}, format="json", **drh).status_code == 400
    assert api.delete(f"/api/v1/circuits/elements/conge/{cree.json()['id']}/", **drh).status_code == 409
    assert api.delete(f"/api/v1/circuits/elements/conge/{annuel['id']}/", **drh).status_code == 409
    assert api.post("/api/v1/circuits/elements/inconnu/", {"libelle": "x"}, format="json", **drh).status_code == 400

    # Absences : renommer sans changer le code, créer, attribuer un circuit.
    absence = api.post("/api/v1/circuits/elements/absence/", {"libelle": "Absence pour concours"}, format="json", **drh).json()
    renomme = api.put(f"/api/v1/circuits/elements/absence/{absence['id']}/", {"libelle": "Absence pour concours professionnel"}, format="json", **drh)
    assert renomme.status_code == 200 and renomme.json()["code"] == absence["code"]
    api.post(
        "/api/v1/circuits/configuration/",
        {"nom": "Circuit concours", "etapes": [{"instance": "Directeur", "fonction": "DRH"}], "attributions": [{"famille": "absence", "code": absence["code"]}]},
        format="json",
        **drh,
    )

    # Ce que l'agent voit dans son espace suit la configuration.
    dossier = api.get("/api/v1/agents/394812H/", **agent).json()
    assert absence["code"] in [item["code"] for item in dossier["types_absences"]]
    assert "conge-detude" in [item["code"] for item in dossier["types_conges"]]

    # Il dépose une absence configurée : elle suit le circuit attribué.
    assert api.post("/api/v1/agents/349812K/conges/demande/", {"type": absence["code"], **periode}, format="json", **agent).status_code == 403
    reponse = api.post(depot, {"type": absence["code"], **periode}, format="json", **agent)
    assert reponse.status_code == 201
    demande = next(item for item in reponse.json()["demandes"] if item["nature"].startswith("Absence pour concours professionnel"))
    assert demande["etape"].startswith("Étape 2 : Supérieur hiérarchique")
    assert [visa["instance"] for visa in demande["visas"]][:2] == ["Requête déposée", "Supérieur hiérarchique"]
    assert api.post(depot, {"type": "inconnu", **periode}, format="json", **agent).status_code == 400

    # Une absence en cours ne se retire pas à la légère : sans demande de congé liée, elle se retire.
    assert api.delete(f"/api/v1/circuits/elements/absence/{absence['id']}/", **drh).status_code == 200
    # Un congé a un modèle de certificat : il ne se retire pas, il se désactive (et disparaît du choix de l'agent).
    assert api.delete(f"/api/v1/circuits/elements/conge/{sous.json()['id']}/", **drh).status_code == 409
    assert api.patch(f"/api/v1/circuits/elements/conge/{annuel['id']}/", {"actif": False}, format="json", **drh).status_code == 409
    assert api.patch(f"/api/v1/circuits/elements/conge/{cree.json()['id']}/", {"actif": False}, format="json", **drh).status_code == 200
    dossier = api.get("/api/v1/agents/394812H/", **agent).json()
    assert "conge-detude" not in [item["code"] for item in dossier["types_conges"]]
    assert api.post(depot, {"type": "conge-detude", **periode}, format="json", **agent).status_code == 400
    assert api.patch(f"/api/v1/circuits/elements/conge/{cree.json()['id']}/", {"actif": True}, format="json", **drh).status_code == 200
    assert autre  # le jeton d'un autre agent n'a servi qu'à vérifier le refus ci-dessus


def test_sous_rubrique_de_conge_suit_le_circuit_de_sa_rubrique(api):
    from datetime import timedelta

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    lundi = timezone.localdate() + timedelta(days=(7 - timezone.localdate().weekday()) % 7 or 7)
    api.post(
        "/api/v1/circuits/configuration/",
        {"nom": "Circuit maladie", "etapes": [{"instance": "Directeur", "fonction": "DRH"}], "attributions": [{"famille": "conge", "code": "conge-maladie"}]},
        format="json",
        **drh,
    )
    reponse = api.post(
        "/api/v1/agents/394812H/conges/demande/",
        {"type": "maladie-courte", "debut": lundi.isoformat(), "fin": (lundi + timedelta(days=2)).isoformat(), "interim": "Collègue"},
        format="json",
        **agent,
    )
    assert reponse.status_code == 201
    demande = next(item for item in reponse.json()["demandes"] if item["nature"].startswith("Congé de maladie de courte durée"))
    assert [visa["instance"] for visa in demande["visas"]][:2] == ["Requête déposée", "Supérieur hiérarchique"]


def test_parcours_academique_plusieurs_diplomes(api, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    url = "/api/v1/agents/349812K/diplomes/"
    assert api.post(url, {"niveau_etude": "inconnu"}, format="json", **auth).status_code == 400
    avant = len(api.get("/api/v1/agents/349812K/", **auth).json()["parcours_academique"]["diplomes"])
    sans = api.post(url, {"niveau_etude": "licence", "libelle": "Licence de droit"}, format="json", **auth)
    assert sans.status_code == 400 and "Joignez le diplôme" in sans.json()["detail"]
    api.post(url, {"niveau_etude": "licence", "libelle": "Licence de droit", "domaine_formation": "Droit", "fichier": _acte_pdf()}, format="multipart", **auth)
    ajout = api.post(url, {"niveau_etude": "master", "libelle": "Master de gestion", "domaine_formation": "Gestion", "fichier": _acte_pdf()}, format="multipart", **auth)
    assert ajout.status_code == 201
    parcours = ajout.json()["parcours_academique"]
    assert len(parcours["diplomes"]) == avant + 2
    assert parcours["niveau_etude_code"] == "master"  # le diplôme le plus élevé alimente la fiche
    retrait = api.delete(f"{url}{parcours['diplomes'][-1]['id']}/", **auth)
    assert retrait.status_code == 200
    assert len(retrait.json()["parcours_academique"]["diplomes"]) == avant + 1


def test_profil_controle_telephone_et_noms(api):
    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    url = "/api/v1/agents/349812K/profil/"
    assert api.patch(url, {"telephone": "12345"}, format="json", **auth).status_code == 400
    assert api.patch(url, {"contact_urgence_telephone": "+33 6 12 34 56 78"}, format="json", **auth).status_code == 400
    assert api.patch(url, {"prenoms": "K0uassi"}, format="json", **auth).status_code == 400
    assert api.patch(url, {"courriel": "pas-un-courriel"}, format="json", **auth).status_code == 400
    ok = api.patch(url, {"telephone": "+225 07 08 09 10 11", "telephone_secondaire": "", "nom_jeune_fille": "N'Guessan"}, format="json", **auth)
    assert ok.status_code == 200
    assert ok.json()["etat_civil"]["telephone"] == "+225 07 08 09 10 11"


def test_profil_de_l_agent_attend_un_agent_rh(api):
    from personnel.models import Agent

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    url = "/api/v1/agents/394812H/profil/"
    avant = Agent.objects.get(matricule="394812H").telephone
    soumis = api.patch(url, {"telephone": "+225 01 02 03 04 05"}, format="json", **agent)
    assert soumis.status_code == 200, soumis.content
    assert soumis.json()["maj_profil"]["statut"] == "en_attente"
    assert Agent.objects.get(matricule="394812H").telephone == avant

    vu = api.get("/api/v1/agents/394812H/", **drh)
    assert vu.status_code == 200, vu.content
    assert vu.json()["maj_profil"]["peut_decider"] is True

    assert api.post(f"{url}decision/", {"sens": "refuser"}, format="json", **drh).status_code == 400
    refuse = api.post(f"{url}decision/", {"sens": "refuser", "motif": "Numéro illisible"}, format="json", **drh)
    assert refuse.status_code == 200, refuse.content
    assert refuse.json()["maj_profil"]["statut"] == "refusee"
    assert Agent.objects.get(matricule="394812H").telephone == avant

    encore = api.patch(url, {"telephone": "+225 01 02 03 04 05"}, format="json", **agent)
    assert encore.status_code == 200, encore.content
    valide = api.post(f"{url}decision/", {"sens": "valider"}, format="json", **drh)
    assert valide.status_code == 200, valide.content
    assert Agent.objects.get(matricule="394812H").telephone == "+225 01 02 03 04 05"
    assert valide.json()["maj_profil"] is None


def test_demande_acte_autre_precise_le_type_et_joint_des_pieces(api, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    from django.core.files.uploadedfile import SimpleUploadedFile

    agent = _jeton(api, "394812H")
    depot = "/api/v1/agents/394812H/actes-demandes/"
    assert api.post(depot, {"type": "autre", "motif": "Besoin particulier"}, format="json", **agent).status_code == 400
    un = SimpleUploadedFile("demande.pdf", b"%PDF-1.4 a", content_type="application/pdf")
    deux = SimpleUploadedFile("annexe.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
    reponse = api.post(
        depot,
        {"type": "autre", "precision": "Attestation de non-endettement", "motif": "Dossier de prêt", "pieces": [un, deux]},
        format="multipart",
        **agent,
    )
    assert reponse.status_code == 201, reponse.content
    demande = next(item for item in reponse.json()["demandes"] if item["type_acte"] == "autre")
    assert demande["nature"] == "Attestation de non-endettement"
    assert demande["justificatif_url"]
    assert len(demande["pieces"]) == 2


def test_position_en_formation_pendant_un_module(api):
    from datetime import timedelta

    from django.utils import timezone

    from personnel.models import Agent, InscriptionFormation
    from personnel.positions import synchroniser_situation

    agent = Agent.objects.get(matricule="349812K")
    inscription = InscriptionFormation.objects.filter(demande__agent=agent).first()
    assert inscription is not None
    jour = timezone.localdate()
    session = inscription.session
    session.date_debut, session.date_fin, session.cloturee_le, session.annulee = jour - timedelta(days=2), jour + timedelta(days=5), None, False
    session.save()
    agent.situation = "En activité"
    synchroniser_situation(agent)
    assert agent.situation == "En formation"
    # La session terminée, l'agent redevient en activité.
    session.date_fin = jour - timedelta(days=1)
    session.save()
    synchroniser_situation(agent)
    assert agent.situation == "En activité"


def test_diplome_relie_a_son_justificatif(api, tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    auth = {"HTTP_AUTHORIZATION": f"Token {_token(api)}"}
    url = "/api/v1/agents/349812K/diplomes/"
    pdf = lambda: SimpleUploadedFile("master.pdf", b"%PDF-1.4 test", content_type="application/pdf")  # noqa: E731

    # À l'ajout : le fichier est versé au coffre (rubrique Diplômes) et rattaché à la ligne.
    ajout = api.post(url, {"niveau_etude": "master", "libelle": "Master de gestion", "fichier": pdf()}, format="multipart", **auth)
    assert ajout.status_code == 201
    corps = ajout.json()
    ligne = next(d for d in corps["parcours_academique"]["diplomes"] if d["libelle"] == "Master de gestion")
    assert ligne["piece"]["intitule"].startswith("Diplôme")
    piece = next(p for p in corps["pieces"] if p["id"] == ligne["piece"]["id"])
    assert piece["categorie"] == "Diplômes & Certifications" and piece["diplome"] == "Master de gestion"

    # Un justificatif déjà versé, non rattaché, peut être choisi pour une autre ligne ; un fichier étranger est refusé.
    versee = api.post("/api/v1/agents/349812K/documents/", {"rubrique": "diplomes", "type_document": "diplome", "fichier": pdf()}, format="multipart", **auth)
    libre = versee.json()["parcours_academique"]["pieces_libres"][-1]
    assert api.post(url, {"niveau_etude": "licence", "libelle": "Licence de droit", "piece_id": "999999"}, format="json", **auth).status_code == 400
    lie = api.post(url, {"niveau_etude": "licence", "libelle": "Licence de droit", "piece_id": libre["id"]}, format="json", **auth)
    assert lie.status_code == 201
    cible = next(d for d in lie.json()["parcours_academique"]["diplomes"] if d["libelle"] == "Licence de droit")
    assert cible["piece"]["id"] == libre["id"]

    # Le diplôme est obligatoire : on ne détache pas le justificatif.
    detache = api.delete(f"{url}{cible['id']}/justificatif/", **auth)
    assert detache.status_code == 400


def test_conge_sans_remplacant_et_decompte_par_nature(api):
    auth = _auth(api)
    url = "/api/v1/agents/340188P/conges/demande/"
    autre = next(
        enfant["code"] for type_ in api.get("/api/v1/agents/340188P/", **auth).json()["types_conges"]
        for enfant in (type_["enfants"] or [{"code": type_["code"], "libelle": type_["libelle"]}])
        if "annuel" not in enfant["libelle"].lower()
    )
    # Du lundi 4 au lundi 18 mai 2026 : 14 jours calendaires, 10 jours ouvrables. Le remplaçant est facultatif.
    annuel = api.post(url, {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-05-04", "fin": "2026-05-18"}, format="json", **auth)
    assert annuel.status_code == 201
    assert any(d["nature"].startswith("Congé annuel (14 j)") for d in annuel.json()["demandes"])
    ouvrable = api.post(url, {"type": autre, "debut": "2026-05-04", "fin": "2026-05-18"}, format="json", **auth)
    assert ouvrable.status_code == 201
    assert any(d["nature"].endswith("(10 j)") for d in ouvrable.json()["demandes"])


def _jusqu_a_la_signature(api, reference: str) -> None:
    """Fait suivre à l'acte son parcours papier, de la rédaction à la signature (le service courrier remet ensuite)."""
    secretaire_rh = _compte_du_parcours(api, "SEC-RH", "Secrétaire", "sous-direction-du-personnel", "Secrétaire RH")
    secretaire_drh = _compte_du_parcours(api, "SEC-DRH", "Secrétaire", "drh", "Secrétaire du DRH")
    etape = f"/api/v1/conges/actes/{reference}/etape/"
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé et imprimé
    assert api.post(etape, {"destinataire": "SEC-DRH"}, format="multipart", **secretaire_rh).status_code == 200  # déposé
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # reçu
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # signé


def _compte_du_parcours(api, matricule: str, role: str, structure: str, fonction: str) -> dict:
    from django.contrib.auth.models import User

    from personnel.models import EntiteTutelle, Profil

    compte = User.objects.create_user(matricule, password="Sigrh-Dev-2026", first_name="Test", last_name=matricule)
    entite = EntiteTutelle.objects.filter(code=structure).first() or EntiteTutelle.objects.create(
        code=structure, nom=structure, pole=EntiteTutelle.objects.first().pole, niveau="service",
    )
    Profil.objects.create(user=compte, fonction=fonction, role=role, structure=entite)
    return _jeton(api, matricule)


def test_conge_suit_les_visas_puis_le_parcours_de_l_acte_jusqu_a_la_remise(api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Agent, Demande

    auth = _auth(api)  # le DRH est le N+1 de l'agent des tests
    rh = _jeton(api, "411904C")
    secretaire_rh = _compte_du_parcours(api, "SEC-RH", "Secrétaire", "sous-direction-du-personnel", "Secrétaire du sous-directeur du personnel")
    secretaire_drh = _compte_du_parcours(api, "SEC-DRH", "Secrétaire", "drh", "Secrétaire du DRH")
    courrier = _compte_du_parcours(api, "COUR-1", "Courrier", "service-courrier", "Agent du service courrier")
    avant = Agent.objects.get(matricule="340188P").conges_consommes
    depot = api.post("/api/v1/agents/340188P/conges/demande/", {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-05-04", "fin": "2026-05-12"}, format="json", **auth)
    assert depot.status_code == 201
    reference = next(d for d in depot.json()["demandes"] if d["nature"].startswith("Congé annuel (8 j)"))["reference"]
    decision = f"/api/v1/demandes-actes/{reference}/decision/"

    # Visa du N+1, puis du DRH nommé : l'équipe RH et les secrétaires ne visent pas, elles préparent l'acte.
    assert api.post(decision, {"sens": "valider"}, format="json", **auth).status_code == 200
    assert api.post(decision, {"sens": "valider"}, format="json", **secretaire_rh).status_code == 403
    assert api.post(decision, {"sens": "valider"}, format="json", **rh).status_code == 403
    assert api.post(decision, {"sens": "valider"}, format="json", **auth).status_code == 200
    demande = Demande.objects.get(reference=reference)
    assert demande.etape == "Validée : acte à rédiger"
    assert Agent.objects.get(matricule="340188P").conges_consommes == avant  # pas encore décompté

    etape = f"/api/v1/conges/actes/{reference}/etape/"
    # Chaque étape revient à son acteur, dans l'ordre : le courrier ne rédige pas l'acte. (Le DRH nommé tient le rôle de la DRH : ses secrétaires peuvent aussi le rédiger.)
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 403
    assert api.get("/api/v1/conges/actes/", **secretaire_rh).json()["actes"][0]["prochaine"]["code"] == "redige"
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé et imprimé
    reprise = f"/api/v1/conges/actes/{reference}/reprise/"
    assert api.post(reprise, {}, **courrier).status_code in (403, 409)
    rouverte = api.post(reprise, {}, **secretaire_rh)  # erreur de saisie : on reprend l'étape
    assert rouverte.status_code == 200 and rouverte.json()["prochaine"]["code"] == "redige"
    assert api.post(reprise, {}, **secretaire_rh).status_code == 409  # plus rien à reprendre
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé et imprimé
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 400  # le dépôt exige de choisir la secrétaire
    assert api.post(etape, {"destinataire": "SEC-DRH"}, format="multipart", **secretaire_rh).status_code == 200  # déposé chez elle
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 403
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 403  # la suite est chez la secrétaire du signataire
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # reçu
    assert Agent.objects.get(matricule="340188P").conges_consommes == avant
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # signé : le congé est décompté
    assert Agent.objects.get(matricule="340188P").conges_consommes == avant + 8
    assert Demande.objects.get(reference=reference).etape == "Clôturée : congé accordé"
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 200  # remis au courrier
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 200  # reçu au courrier
    # Daté et scanné : le scan est exigé, et de bon format.
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 400
    mauvais = SimpleUploadedFile("acte.exe", b"x", content_type="application/octet-stream")
    assert api.post(etape, {"fichier": mauvais}, format="multipart", **courrier).status_code == 400
    scan = SimpleUploadedFile("acte.pdf", b"%PDF-1.4 acte", content_type="application/pdf")
    assert api.post(etape, {"fichier": scan}, format="multipart", **courrier).status_code == 200
    final = api.post(etape, {}, format="multipart", **courrier)  # remis à l'agent
    assert final.status_code == 200 and final.json()["termine"] is True and final.json()["prochaine"] is None
    assert api.post(etape, {}, format="multipart", **courrier).status_code == 409
    assert Agent.objects.get(matricule="340188P").conges_consommes == avant + 8  # décompté une seule fois
    assert api.get(f"/api/v1/conges/actes/{reference}/fichier/", **courrier).status_code == 200
    assert [v["avis"] for v in Demande.objects.get(reference=reference).visas.order_by("ordre").values("avis")][-8:] == ["Fait"] * 8


def test_le_service_courrier_a_son_espace_et_lui_seul(api):
    courrier = _compte_du_parcours(api, "COUR-2", "Courrier", "service-courrier", "Agent du service courrier")
    secretaire = _compte_du_parcours(api, "SEC-RH2", "Secrétaire", "sous-direction-du-personnel", "Secrétaire RH")
    drh = _auth(api)
    agent = _jeton(api, "340188P")

    def acces(jeton):
        return api.get("/api/v1/me/", **jeton).json()["acces"]["fonctions"].get("Carrières & Actes|Courrier")

    assert acces(courrier) == "saisie"
    for autre in (secretaire, drh, agent):
        assert acces(autre) in {None, "refus"}
    # L'espace se lit par la liste des actes : le courrier et les secrétaires du parcours, jamais l'agent.
    assert api.get("/api/v1/conges/actes/", **courrier).status_code == 200
    assert api.get("/api/v1/conges/actes/", **secretaire).status_code == 200
    assert api.get("/api/v1/conges/actes/", **agent).status_code == 403
    # Le courrier ne voit pas l'espace du secrétariat, qui reste celui des secrétaires.
    assert api.get("/api/v1/secretariat/", **courrier).status_code == 403


def test_sans_drh_nomme_le_daaf_signe_et_le_sous_directeur_valide_le_conge(api):
    from personnel.models import Demande, EntiteTutelle, Profil

    # DRH sans titulaire : c'est la secrétaire du DAAF qui reçoit l'acte et confirme sa signature.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Agent")
    daaf = EntiteTutelle.objects.filter(code="cabinet-du-daaf").first()
    secretaire_daaf = _compte_du_parcours(api, "SEC-DAAF", "Secrétaire", "cabinet-du-daaf", "Secrétaire du DAAF")
    secretaire_drh = _compte_du_parcours(api, "SEC-DRH", "Secrétaire", "drh", "Secrétaire du DRH")
    secretaire_rh = _compte_du_parcours(api, "SEC-RH", "Secrétaire", "sous-direction-du-personnel", "Secrétaire RH")
    assert daaf is None or daaf.code == "cabinet-du-daaf"
    agent = _jeton(api, "340188P")
    depot = api.post("/api/v1/agents/340188P/conges/demande/", {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-05-04", "fin": "2026-05-12"}, format="json", **agent)
    assert depot.status_code == 201
    reference = next(d for d in depot.json()["demandes"] if d["nature"].startswith("Congé annuel (8 j)"))["reference"]
    demande = Demande.objects.get(reference=reference)
    etapes = [visa.instance for visa in demande.visas.order_by("ordre")]
    assert "Visa DRH" not in etapes and etapes[2] == "Visa RH ou sous-direction du personnel"
    etape = f"/api/v1/conges/actes/{reference}/etape/"
    # Avant les visas, aucune étape de l'acte ne peut être confirmée.
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 409
    from personnel.models import VisaDemande

    VisaDemande.objects.filter(demande=demande, ordre__in=[2, 3]).update(avis="Favorable")
    assert api.post(etape, {}, format="multipart", **secretaire_rh).status_code == 200  # rédigé
    assert api.post(etape, {"destinataire": "SEC-DAAF"}, format="multipart", **secretaire_rh).status_code == 200  # déposé
    assert api.post(etape, {}, format="multipart", **secretaire_drh).status_code == 403  # la secrétaire du DRH n'est pas celle du signataire
    assert api.post(etape, {}, format="multipart", **secretaire_daaf).status_code == 200  # reçu par la secrétaire du DAAF


def test_conge_refuse_clot_la_demande_sans_toucher_au_reliquat(api):
    from personnel.models import Agent

    auth = _auth(api)
    avant = Agent.objects.get(matricule="340188P").conges_consommes
    depot = api.post("/api/v1/agents/340188P/conges/demande/", {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-06-01", "fin": "2026-06-08"}, format="json", **auth)
    reference = next(d for d in depot.json()["demandes"] if d["nature"].startswith("Congé annuel (7 j)"))["reference"]
    decision = f"/api/v1/demandes-actes/{reference}/decision/"
    assert api.post(decision, {"sens": "refuser"}, format="json", **auth).status_code == 400  # motif exigé
    refus = api.post(decision, {"sens": "refuser", "motif": "Période de clôture des comptes"}, format="json", **auth)
    assert refus.status_code == 200
    assert next(d for d in refus.json()["demandes"] if d["reference"] == reference)["etape"] == "Clôturée : demande refusée"
    assert Agent.objects.get(matricule="340188P").conges_consommes == avant


def test_modules_ouverts_exposent_leurs_details_et_l_inscription_est_protegee(api):
    auth = _auth(api)
    module = next(m for m in api.get("/api/v1/agents/340188P/", **auth).json()["sessions_formations"] if m["code"] == "prep-redacteur")
    for champ in ("type_libelle", "lieu", "date_debut", "date_fin", "heures", "places", "places_restantes", "inscriptions_fin"):
        assert champ in module
    assert 0 <= module["places_restantes"] <= module["places"]
    # Un agent sans lien avec le dossier ne peut pas y déposer une candidature.
    autre = _jeton(api, "394812H")
    assert api.post("/api/v1/agents/340188P/formations/inscription/", {"code": "prep-redacteur"}, format="json", **autre).status_code == 403


def _autre_structure(matricule: str) -> int:
    from personnel.dotation_agents import structure_actuelle
    from personnel.models import Agent, EntiteTutelle

    actuelle = structure_actuelle(Agent.objects.get(matricule=matricule))
    return EntiteTutelle.objects.exclude(niveau="ministere").exclude(pk=actuelle.pk if actuelle else 0).order_by("id").first().pk


def test_mutation_demandee_par_l_agent_suit_le_circuit_puis_le_rattache(api):
    from personnel.models import Agent, EntiteTutelle, EtapeParcours, Mutation

    agent, drh = _jeton(api, "340188P"), _auth(api)
    cible = _autre_structure("340188P")
    url = "/api/v1/mobilite/mutations/"
    assert api.post(url, {"structure": cible}, format="json", **agent).status_code == 400  # motif exigé
    assert api.post(url, {"structure": 0, "motif": "Rapprochement"}, format="json", **agent).status_code == 400
    depot = api.post(url, {"structure": cible, "motif": "Rapprochement familial"}, format="json", **agent)
    assert depot.status_code == 201
    mutation = depot.json()
    assert mutation["pour_un_autre"] is False and mutation["statut"] == "en_cours"
    assert [v["avis"] for v in mutation["visas"]] == ["Déposée", "En attente", "En attente", "En attente"]
    assert api.post(url, {"structure": cible, "motif": "Encore"}, format="json", **agent).status_code == 400  # une seule demande en cours
    assert api.post(f"/api/v1/demandes-actes/{mutation['reference']}/decision/", {"sens": "valider"}, format="json", **agent).status_code == 403  # pas sa propre demande

    decision = f"/api/v1/demandes-actes/{mutation['reference']}/decision/"
    for _ in range(3):
        a_viser = api.get("/api/v1/demandes-actes/", **drh).json()["a_traiter"]
        assert any(d["reference"] == mutation["reference"] and d["categorie"] == "mutation" for d in a_viser)
        assert api.post(decision, {"sens": "valider"}, format="json", **drh).status_code == 200

    item = Mutation.objects.get(demande__reference=mutation["reference"])
    assert item.statut == "accordee"
    assert item.demande.etape == "Clôturée : mutation accordée"
    assert Agent.objects.get(matricule="340188P").structure == EntiteTutelle.objects.get(pk=cible).nom
    assert EtapeParcours.objects.filter(agent__matricule="340188P", type="mutation", reference_acte=mutation["reference"]).exists()


def test_mutation_demandee_par_la_hierarchie_notifie_l_agent(api):
    from personnel.models import Mutation, Notification

    drh = _auth(api)
    cible = _autre_structure("340188P")
    depot = api.post("/api/v1/mobilite/mutations/", {"matricule": "340188P", "structure": cible, "motif": "Besoin du service"}, format="json", **drh)
    assert depot.status_code == 201
    mutation = depot.json()
    assert mutation["pour_un_autre"] is True
    # La demande part au N+1 de l'agent ; l'agent est prévenu dès le dépôt.
    assert mutation["visas"][1]["avis"] == "En attente"
    assert mutation["visas"][1]["instance"] == "Supérieur hiérarchique"
    assert Notification.objects.filter(destinataire__username="340188P", titre="Demande de mutation vous concernant").exists()

    # Un refus clôt la demande, avec un motif, et prévient l'agent comme le demandeur.
    for cle in ("DRH-2018-044",):
        assert Mutation.objects.filter(demandeur__username=cle).exists()
    decision = f"/api/v1/demandes-actes/{mutation['reference']}/decision/"
    assert api.post(decision, {"sens": "refuser"}, format="json", **drh).status_code == 400
    assert api.post(decision, {"sens": "refuser", "motif": "Effectif insuffisant"}, format="json", **drh).status_code == 200
    assert Mutation.objects.get(demande__reference=mutation["reference"]).statut == "refusee"
    assert Notification.objects.filter(destinataire__username="340188P", titre="Mutation refusée").exists()


def test_mutation_d_un_autre_agent_reservee_a_sa_hierarchie(api):
    simple = _jeton(api, "394812H")
    cible = _autre_structure("340188P")
    refus = api.post("/api/v1/mobilite/mutations/", {"matricule": "340188P", "structure": cible, "motif": "Test"}, format="json", **simple)
    assert refus.status_code == 403


def test_mutation_avec_document_joint_facultatif(api, tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path
    agent, drh = _jeton(api, "340188P"), _auth(api)
    cible = _autre_structure("340188P")
    url = "/api/v1/mobilite/mutations/"
    mauvais = SimpleUploadedFile("lettre.exe", b"MZ", content_type="application/octet-stream")
    assert api.post(url, {"structure": cible, "motif": "Rapprochement", "justificatif": mauvais}, format="multipart", **agent).status_code == 400

    lettre = SimpleUploadedFile("lettre.pdf", b"%PDF-1.4 lettre", content_type="application/pdf")
    depot = api.post(url, {"structure": cible, "motif": "Rapprochement", "justificatif": lettre}, format="multipart", **agent)
    assert depot.status_code == 201
    mutation = depot.json()
    assert mutation["document_nom"].startswith("lettre") and mutation["document_url"]
    # L'approbateur retrouve le document dans sa liste « à viser ».
    ligne = next(d for d in api.get("/api/v1/demandes-actes/", **drh).json()["a_traiter"] if d["reference"] == mutation["reference"])
    assert ligne["justificatif_url"]


def test_etat_pdf_de_l_agent_reprend_toutes_les_informations_du_profil(api, monkeypatch, tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    from personnel.rapports import documents

    auth = _auth(api)
    api.patch("/api/v1/agents/349812K/profil/", {"nom_jeune_fille": "Traoré", "telephone": "07 08 09 10 11", "adresse_residence": "Cocody Angré", "ville": "Abidjan"}, format="json", **auth)
    api.post("/api/v1/agents/349812K/enfants/", {"nom": "Koné", "prenoms": "Awa", "sexe": "F", "date_naissance": "2015-04-02", "lieu_naissance": "Bouaké", "fichier": _acte_pdf()}, format="multipart", **auth)
    api.post("/api/v1/agents/349812K/diplomes/", {"niveau_etude": "master", "libelle": "Master de gestion", "domaine_formation": "Gestion", "fichier": _acte_pdf()}, format="multipart", **auth)

    saisis = []
    original = documents._sections_profil
    monkeypatch.setattr(documents, "_sections_profil", lambda feuille, agent: saisis.append(original(feuille, agent)) or saisis[-1])
    reponse = api.get("/api/v1/agents/349812K/dossier/", **auth)
    assert reponse.status_code == 200 and reponse.content.startswith(b"%PDF")

    def textes(element):
        if hasattr(element, "_cellvalues"):
            for ligne in element._cellvalues:
                for cellule in ligne:
                    yield from textes(cellule)
        elif hasattr(element, "text"):
            yield element.text
        elif isinstance(element, (list, tuple)):
            for sous in element:
                yield from textes(sous)

    contenu = " ".join(textes(saisis[0])).casefold()  # les titres de section sont imprimés en capitales
    for attendu in ("État civil", "Coordonnées", "Famille", "Parcours académique", "Traoré", "Cocody Angré", "Koné Awa", "Bouaké", "Master de gestion"):
        assert attendu.casefold() in contenu, attendu


def test_l_agent_est_prevenu_quand_son_dossier_est_modifie_par_un_autre(api, tmp_path, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Notification

    settings.MEDIA_ROOT = tmp_path

    drh = _auth(api)
    lui = _jeton(api, "349812K")
    mes = lambda: list(Notification.objects.filter(destinataire__username="349812K", categorie="dossier").values_list("titre", "message"))  # noqa: E731
    avant = len(mes())

    # Situation administrative : l'agent apprend quelles rubriques ont changé, avant → après.
    dossier = api.get("/api/v1/agents/349812K/", **drh).json()
    saisie = {**dossier["situation_saisie"], "grade": "A6", "fonction": "Sous-directeur"}
    assert api.patch("/api/v1/agents/349812K/", saisie, format="json", **drh).status_code == 200
    titre, message = mes()[-1] if len(mes()) > avant else ("", "")
    assert titre == "Votre situation administrative a été modifiée" and "Grade" in message and "A6" in message and "Fonction" in message

    # Une saisie sans changement ne prévient personne.
    nombre = len(mes())
    api.patch("/api/v1/agents/349812K/", {**dossier["situation_saisie"], "grade": "A6", "fonction": "Sous-directeur"}, format="json", **drh)
    assert len(mes()) == nombre

    # Positions administratives : ajout, modification, suppression.
    acte = SimpleUploadedFile("acte.pdf", b"%PDF-1.4 acte", content_type="application/pdf")
    ajout = api.post("/api/v1/agents/349812K/positions/", {"type": "disponibilite", "date_debut": "2030-01-01", "document": acte}, format="multipart", **drh)
    assert ajout.status_code == 201, ajout.content
    api.patch(f"/api/v1/agents/349812K/positions/{ajout.json()['id']}/", {"date_fin": "2030-12-31"}, format="json", **drh)
    api.delete(f"/api/v1/agents/349812K/positions/{ajout.json()['id']}/", **drh)
    titres = [t for t, _m in mes()]
    assert {"Position administrative ajoutée", "Position administrative modifiée", "Position administrative supprimée"} <= set(titres)

    # Parcours fonction Publique.
    etape = api.post("/api/v1/agents/349812K/parcours/", {"type": "promotion", "intitule": "Promotion au grade A6", "date_effet": "2026-01-01"}, format="json", **drh)
    assert etape.status_code == 201 and etape.json()["document_url"] == ""
    assert "Parcours fonction Publique : événement ajouté" in [t for t, _m in mes()]
    joint = api.post(
        "/api/v1/agents/349812K/parcours/",
        {"type": "nomination", "intitule": "Nommé chef de service", "date_effet": "2026-02-01", "document": SimpleUploadedFile("arrete-nomination.pdf", b"%PDF-1.4", content_type="application/pdf")},
        format="multipart", **drh,
    )
    assert joint.status_code == 201 and joint.json()["document_nom"].startswith("arrete-nomination") and joint.json()["document_url"]
    refuse = api.post(
        "/api/v1/agents/349812K/parcours/",
        {"type": "mutation", "intitule": "Mutation", "date_effet": "2026-03-01", "document": SimpleUploadedFile("note.exe", b"MZ", content_type="application/octet-stream")},
        format="multipart", **drh,
    )
    assert refuse.status_code == 400

    # Quand l'agent modifie lui-même son dossier, il n'est pas notifié de sa propre action.
    avant_soi = len(mes())
    api.patch("/api/v1/agents/349812K/profil/", {"ville": "Abidjan"}, format="json", **lui)
    assert len(mes()) == avant_soi


def test_le_compte_administrateur_indique_ses_conges_comme_un_agent_mais_pas_le_drh(api):
    from django.contrib.auth.models import User

    from personnel.models import PlanConge, Profil

    drh = _connexion(api, "DRH-2018-044")
    admin = User.objects.create_user(username="ADMIN-conges", password="Sigrh-Dev-2026")
    Profil.objects.create(user=admin, fonction="Administrateur", role="Administrateur", administrateur=True)
    url = "/api/v1/conges/planification/"
    corps = {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-08-04"}

    compte = _connexion(api, "ADMIN-conges")
    assert api.get(url, **compte).json()["formulaire"] is True
    assert api.get(url, **drh).json()["formulaire"] is False
    assert api.post(f"{url}deposer/", corps, format="json", **drh).status_code == 403
    assert api.post(f"{url}deposer/", corps, format="json", **compte).status_code == 200
    assert PlanConge.objects.filter(agent__username="ADMIN-conges").exists()


def test_conges_pris_en_deux_temps(api):


    from personnel.models import PlanConge

    from personnel.models import Agent

    Agent.objects.filter(matricule__in=["394812H", "318490K", "523406L"]).update(conges_acquis=30, conges_consommes=0)  # droit de référence : 30 jours
    agent = _connexion(api, "394812H")
    url = "/api/v1/conges/planification/deposer/"

    # Une seconde période incomplète, ou qui chevauche la première, est refusée.
    assert api.post(url, {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-07-17", "debut2": "2026-12-14"}, format="json", **agent).status_code == 400
    assert api.post(url, {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-07-17", "debut2": "2026-07-15", "fin2": "2026-07-24"}, format="json", **agent).status_code == 400
    assert api.post(url, {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-07-17", "debut2": "2026-12-28", "fin2": "2026-12-20"}, format="json", **agent).status_code == 400

    # Deux temps, donnés dans le désordre : la période la plus proche passe en premier.
    ok = api.post(url, {"exercice": 2026, "debut": "2026-12-14", "fin": "2026-12-28", "debut2": "2026-07-06", "fin2": "2026-07-20"}, format="json", **agent)
    assert ok.status_code == 200
    plan = PlanConge.objects.get(agent__username="394812H")
    assert (plan.debut.isoformat(), plan.fin.isoformat(), plan.debut2.isoformat(), plan.fin2.isoformat()) == ("2026-07-06", "2026-07-20", "2026-12-14", "2026-12-28")
    ligne = next(p for p in ok.json()["plans"] if p["moi"])
    assert ligne["debut2"] == "2026-12-14" and ligne["fin2"] == "2026-12-28"

    # Le droit (30 jours) est un plafond : l'agent peut planifier moins, jamais plus.
    trop_court = _connexion(api, "318490K")
    trop_long = api.post(url, {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-07-25", "debut2": "2026-12-14", "fin2": "2026-12-25"}, format="json", **trop_court)
    assert trop_long.status_code == 400 and "de trop" in trop_long.json()["detail"]
    # Une seule période de 12 jours, bien en deçà du droit, est acceptée : le reste se planifiera plus tard.
    moins = api.post(url, {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-07-17"}, format="json", **trop_court)
    assert moins.status_code == 200
    assert api.get("/api/v1/conges/planification/?exercice=2026", **trop_court).json()["droit_moi"] == 30
    assert PlanConge.objects.get(agent__username="318490K").debut2 is None


def test_conge_annuel_suit_les_dates_arretees_du_calendrier(api):
    from datetime import date

    from django.contrib.auth.models import User

    from personnel.models import PlanConge

    auth = _auth(api)
    url = "/api/v1/agents/340188P/conges/demande/"

    # Sans calendrier validé, pas de demande de congé annuel.
    bloque = api.post(url, {"type": "conge-annuel", "debut": "2026-05-04", "fin": "2026-05-09"}, format="json", **auth)
    assert bloque.status_code == 400 and "calendrier" in bloque.json()["detail"]
    # Force majeure : le motif est obligatoire, puis la demande part au N+1 avec la mention.
    assert api.post(url, {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "court", "debut": "2026-05-04", "fin": "2026-05-09"}, format="json", **auth).status_code == 400
    libre = api.post(url, {"type": "conge-annuel", "hors_planification": True, "motif_hors_planification": "Force majeure (jeu de test)", "debut": "2026-05-04", "fin": "2026-05-09"}, format="json", **auth)
    assert libre.status_code == 201
    assert any(d["nature"].endswith("hors planification") for d in libre.json()["demandes"])
    from personnel.models import Demande

    Demande.objects.filter(agent__matricule="340188P", categorie="conge").delete()

    PlanConge.objects.create(
        exercice=2026, agent=User.objects.get(username="340188P"), debut=date(2026, 7, 6), fin=date(2026, 7, 10),
        debut2=date(2026, 12, 14), fin2=date(2026, 12, 18), palier=PlanConge.Palier.PUBLIE,
    )
    # D'autres dates que celles du calendrier validé sont refusées.
    assert api.post(url, {"type": "conge-annuel", "debut": "2026-05-04", "fin": "2026-05-09"}, format="json", **auth).status_code == 400
    # Chaque période du calendrier s'active une fois : le jour de reprise est le lendemain du dernier jour.
    premiere = api.post(url, {"type": "conge-annuel", "debut": "2026-07-06", "fin": "2026-07-11"}, format="json", **auth)
    assert premiere.status_code == 201
    assert any(d["nature"].startswith("Congé annuel (5 j)") and d["debut"] == "2026-07-06" for d in premiere.json()["demandes"])
    deja = api.post(url, {"type": "conge-annuel", "debut": "2026-07-06", "fin": "2026-07-11"}, format="json", **auth)
    assert deja.status_code == 400
    seconde = api.post(url, {"type": "conge-annuel", "debut": "2026-12-14", "fin": "2026-12-19"}, format="json", **auth)
    assert seconde.status_code == 201


def test_l_agent_voit_les_conges_choisis_par_ses_collegues_de_structure(api):
    from personnel.models import Agent

    Agent.objects.filter(matricule__in=["394812H", "318490K", "340188P"]).update(conges_acquis=30, conges_consommes=0)
    Agent.objects.filter(matricule__in=["394812H", "318490K"]).update(structure="Service test")
    Agent.objects.filter(matricule="340188P").update(structure="Autre service")
    url = "/api/v1/conges/planification/?exercice=2026"

    marie, paul, autre = _connexion(api, "394812H"), _connexion(api, "318490K"), _connexion(api, "340188P")
    assert api.get(url, **paul).json()["collegues"] == []
    # Marie choisit ses dates : Paul, de la même structure, les voit tout de suite, avant toute validation.
    assert api.post("/api/v1/conges/planification/deposer/", {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-08-04"}, format="json", **marie).status_code == 200
    vus = api.get(url, **paul).json()["collegues"]
    assert [c["matricule"] for c in vus] == ["394812H"]
    assert vus[0]["debut"] == "2026-07-06" and vus[0]["fin"] == "2026-08-04" and vus[0]["palier"] in {"hierarchie", "rh"}
    # Un agent d'une autre structure ne les voit pas, et Marie ne se voit pas elle-même.
    assert api.get(url, **autre).json()["collegues"] == []
    assert api.get(url, **marie).json()["collegues"] == []


def test_la_communication_n_invente_aucune_donnee_en_production(api):
    from personnel.models import ConsultationFlash, Publication

    auth = _auth(api)
    Publication.objects.all().delete()
    ConsultationFlash.objects.all().delete()
    # Ouvrir l'écran, son compteur, ses exports ou la consultation ne recrée ni publications ni sondage d'exemple.
    for route in ("/api/v1/communication/", "/api/v1/communication/compteur/", "/api/v1/communication/consultation/", "/api/v1/communication/export/"):
        api.get(route, **auth)
    assert not Publication.objects.exists()
    assert not ConsultationFlash.objects.exists()


def test_secretariat_suit_imprime_et_verse_le_document_signe(api):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel.models import Notification

    agent = _jeton(api, "394812H")
    drh = _jeton(api, "DRH-2018-044")
    secretaire = _secretaire(api)
    depot = "/api/v1/agents/394812H/actes-demandes/"

    # Le secrétariat est fermé à l'agent, même pour sa propre demande.
    assert api.get("/api/v1/secretariat/", **agent).status_code == 403

    from datetime import timedelta

    demain = (timezone.localdate() + timedelta(days=1)).isoformat()
    # Un acte à circuit configuré (une étape) : le secrétariat imprime et verse le document signé.
    assert api.post(
        "/api/v1/circuits/configuration/",
        {"nom": "Circuit court", "etapes": [{"instance": "Directeur", "fonction": "DRH"}], "attributions": [{"famille": "acte", "code": "permission"}]},
        format="json", **drh,
    ).status_code == 201
    reponse = api.post(depot, {"type": "permission", "motif": "Dossier de visa", "debut": demain, "fin": demain}, format="json", **agent)
    reference = next(item for item in reponse.json()["demandes"] if item["categorie"] == "acte")["reference"]
    ligne = next(item for item in api.get("/api/v1/secretariat/", **secretaire).json()["demandes"] if item["reference"] == reference)
    assert ligne["statut"] == "circuit" and ligne["fait"] == 0 and ligne["total"] == 1 and ligne["imprimable"] is False

    # Rien à imprimer ni à verser tant que la chaîne n'est pas complète.
    assert _verser_signe(api, secretaire, reference).status_code == 409
    api.post(f"/api/v1/demandes-actes/{reference}/decision/", {"sens": "valider"}, format="json", **drh)
    ligne = next(item for item in api.get("/api/v1/secretariat/", **secretaire).json()["demandes"] if item["reference"] == reference)
    assert ligne["statut"] == "a_signer" and ligne["etape"].startswith("Validée")
    assert ligne["document"]["agent"]["matricule"] == "394812H" and ligne["document"]["conge"] is None
    assert Notification.objects.filter(destinataire__username="SEC-TEST", titre__startswith="Document à imprimer").exists()
    assert api.get(f"/api/v1/secretariat/{reference}/signe/", **secretaire).status_code == 409

    # Le document signé est contrôlé, puis l'intéressé est prévenu et peut le télécharger ; pas les autres.
    texte = SimpleUploadedFile("signe.exe", b"x", content_type="application/octet-stream")
    assert api.post(f"/api/v1/secretariat/{reference}/signe/verser/", {"fichier": texte}, format="multipart", **secretaire).status_code == 400
    assert api.post(f"/api/v1/secretariat/{reference}/signe/verser/", {}, format="multipart", **secretaire).status_code == 400
    assert api.post(f"/api/v1/secretariat/{reference}/signe/verser/", {"fichier": SimpleUploadedFile("signe.pdf", b"%PDF-1.4 signe")}, format="multipart", **agent).status_code == 403
    verse = _verser_signe(api, secretaire, reference)
    assert verse.status_code == 200 and verse.json()["statut"] == "signe" and verse.json()["signe_par"] == "Awa Kone"
    assert Notification.objects.filter(destinataire__username="394812H", titre="Votre document signé est disponible", message__contains="passez prendre").exists()

    dossier = api.get("/api/v1/agents/394812H/", **agent).json()
    demande = next(item for item in dossier["demandes"] if item["reference"] == reference)
    assert demande["document_signe"] is True and demande["etape"].startswith("Clôturée : acte délivré")
    telechargement = api.get(f"/api/v1/secretariat/{reference}/signe/", **agent)
    assert telechargement.status_code == 200 and b"".join(telechargement.streaming_content).startswith(b"%PDF")
    assert api.get(f"/api/v1/secretariat/{reference}/signe/", **_jeton(api, "349812K")).status_code == 403


def test_secretariat_reserve_a_l_administrateur_et_aux_secretaires_rattachees(api):
    from django.contrib.auth.models import User

    secretaire = _secretaire(api)
    assert api.get("/api/v1/secretariat/", **secretaire).status_code == 200
    assert api.get("/api/v1/me/", **secretaire).json()["secretariat"] is True
    assert api.get("/api/v1/me/", **_jeton(api, "394812H")).json()["secretariat"] is False

    # Sans structure de rattachement, une secrétaire n'entre pas dans l'espace.
    compte = User.objects.get(username="SEC-TEST")
    compte.profil.structure = None
    compte.profil.save(update_fields=["structure"])
    assert api.get("/api/v1/secretariat/", **secretaire).status_code == 403
    assert api.get("/api/v1/me/", **secretaire).json()["secretariat"] is False


def test_droits_de_conge_par_exercice_n_moins_un_d_abord_puis_le_plus_ancien(api):

    from personnel.droits_conges import consommer, detail, exercice_a_attribuer
    from personnel.import_droits_conges import _jours
    from personnel.models import Agent, DroitConge

    n = timezone.localdate().year
    assert [_jours("-"), _jours(None), _jours(30.0), _jours("15"), _jours("EPUISE")] == [0, 0, 30, 15, 0]
    agent = Agent.objects.get(matricule="394812H")
    DroitConge.objects.create(agent=agent, annee=n - 2, jours_dus=15)
    DroitConge.objects.create(agent=agent, annee=n - 1, jours_dus=30)
    # Le congé de la campagne relève de N-1 ; le reliquat plus ancien reste une exception choisie par l'agent.
    assert exercice_a_attribuer(agent) == n - 1
    # Sans exercice précisé, l'imputation reste du plus ancien au plus récent.
    consommer(agent, 20)
    assert [(item["annee"], item["restant"]) for item in detail(agent)] == [(n - 2, 0), (n - 1, 25)]
    assert exercice_a_attribuer(agent) == n - 1
    dossier = api.get("/api/v1/agents/394812H/", **_jeton(api, "394812H")).json()
    assert dossier["conges"]["exercice"] == n - 1 and [item["annee"] for item in dossier["conges"]["droits"]] == [n - 2, n - 1]
    assert [item["reliquat"] for item in dossier["conges"]["droits"]] == [True, False]


def test_secretariat_previsualisation_pour_la_secretaire_impression_libre_pour_l_admin(api):
    from django.contrib.auth.models import User
    from personnel.models import Profil

    agent = _jeton(api, "394812H")
    secretaire = _secretaire(api)
    admin = User.objects.create_user("ADMIN-TEST", password="Sigrh-Dev-2026", first_name="Admin", last_name="Test")
    Profil.objects.create(user=admin, fonction="Administrateur", role="Administrateur", administrateur=True)
    jeton_admin = _jeton(api, "ADMIN-TEST")

    reponse = api.post("/api/v1/agents/394812H/actes-demandes/", {"type": "attestation-travail", "motif": "Dossier de visa"}, format="json", **agent)
    reference = next(item for item in reponse.json()["demandes"] if item["categorie"] == "acte")["reference"]

    # Circuit en cours : la secrétaire prévisualise sans pouvoir imprimer, l'administrateur imprime.
    ligne = next(item for item in api.get("/api/v1/secretariat/", **secretaire).json()["demandes"] if item["reference"] == reference)
    assert ligne["statut"] == "circuit" and ligne["imprimable"] is False and ligne["document"]["agent"]["matricule"] == "394812H"
    ligne = next(item for item in api.get("/api/v1/secretariat/", **jeton_admin).json()["demandes"] if item["reference"] == reference)
    assert ligne["statut"] == "circuit" and ligne["imprimable"] is True and ligne["document"] is not None
    # Le document signé ne se verse, lui, qu'une fois la chaîne complète : pas de raccourci pour l'administrateur.
    assert _verser_signe(api, jeton_admin, reference).status_code == 409


def test_creation_d_une_secretaire_rattachee_a_une_structure(api):
    auth = _auth(api)
    sans_chef = {"matricule": "USR-2026-A0", "nom": "Yao", "prenoms": "Koffi", "fonction": "Agent", "role": "Agent", "structure": "sgpte", "superieur": "", "mot_de_passe": "Sigrh-Dev-2026", "confirmation": "Sigrh-Dev-2026"}
    cree_sans = api.post("/api/v1/utilisateurs/", sans_chef, format="json", **auth)
    assert cree_sans.status_code == 201 and cree_sans.json()["superieur"] == ""
    chef = {"matricule": "USR-2026-C1", "nom": "Bamba", "prenoms": "Awa", "fonction": "Cheffe de service", "role": "Chef de service", "structure": "sgpte", "superieur": "", "mot_de_passe": "Sigrh-Dev-2026", "confirmation": "Sigrh-Dev-2026"}
    assert api.post("/api/v1/utilisateurs/", chef, format="json", **auth).status_code == 201
    from django.contrib.auth.models import User
    assert User.objects.get(username="USR-2026-A0").profil.superieur.username == "USR-2026-C1"
    secretaire = {**chef, "matricule": "USR-2026-S1", "nom": "Kone", "fonction": "Secrétaire de service", "role": "Secrétaire", "superieur": "USR-2026-C1"}
    cree = api.post("/api/v1/utilisateurs/", secretaire, format="json", **auth)
    assert cree.status_code == 201 and cree.json()["role"] == "Secrétaire" and cree.json()["alerte"] == ""
    # Elle relève du premier responsable : son supérieur ne peut pas être un autre.
    autre = {**secretaire, "matricule": "USR-2026-S2", "superieur": "DRH-2018-044"}
    assert api.post("/api/v1/utilisateurs/", autre, format="json", **auth).status_code == 400
    # Elle n'est pas un second responsable : le service garde son chef, et une seconde secrétaire est possible.
    seconde = {**secretaire, "matricule": "USR-2026-S3", "nom": "Diallo"}
    assert api.post("/api/v1/utilisateurs/", seconde, format="json", **auth).status_code == 201


def test_tache_celery_des_echeances_et_planificateur(api):
    from config.celery import app
    from personnel.tasks import surveiller_echeances

    # La tâche exécute la même surveillance que la boucle interne, et beat la planifie toutes les six heures.
    assert isinstance(surveiller_echeances.run(), int)
    assert app.conf.beat_schedule["surveiller-echeances"]["task"] == "personnel.surveiller_echeances"
    assert "personnel.surveiller_echeances" in app.tasks


def test_traitements_longs_confies_a_celery_et_suivis_par_celui_qui_les_lance(api, settings, monkeypatch):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from personnel import taches

    drh = _jeton(api, "DRH-2018-044")
    agent = _jeton(api, "394812H")
    # Sans worker, la vue répond comme avant, dans la requête.
    direct = api.get("/api/v1/avancements/export/", **drh)
    assert direct.status_code == 200 and direct["Content-Type"] == "application/pdf"

    # Avec un worker (ici exécuté sur place), la requête devient une tâche de fond.
    settings.CELERY_BROKER_URL = "memory://"
    settings.CELERY_TASK_ALWAYS_EAGER = True
    monkeypatch.setattr(taches, "worker_disponible", lambda: True)
    lancee = api.get("/api/v1/avancements/export/", **drh)
    assert lancee.status_code == 202
    identifiant = lancee.json()["tache"]
    suivi = api.get(f"/api/v1/taches/{identifiant}/", **drh).json()
    assert suivi["statut"] == "terminee" and suivi["progression"] == 100 and suivi["fichier"] is True and suivi["code"] == 200
    fichier = api.get(f"/api/v1/taches/{identifiant}/fichier/", **drh)
    assert fichier.status_code == 200 and b"".join(fichier.streaming_content).startswith(b"%PDF")
    # Seul celui qui l'a lancée la voit.
    assert api.get(f"/api/v1/taches/{identifiant}/", **agent).status_code == 404
    assert api.get(f"/api/v1/taches/{identifiant}/fichier/", **agent).status_code == 404
    assert identifiant in [item["id"] for item in api.get("/api/v1/taches/", **drh).json()["taches"]]

    # Un import refusé par la vue devient une tâche en échec, avec le message de la vue et le code HTTP d'origine.
    invalide = SimpleUploadedFile("agents.xlsx", b"pas un classeur", content_type="application/octet-stream")
    import_lance = api.post("/api/v1/agents/import/", {"fichier": invalide}, format="multipart", **drh)
    assert import_lance.status_code == 202
    echec = api.get(f"/api/v1/taches/{import_lance.json()['tache']}/", **drh).json()
    assert echec["statut"] == "echec" and echec["code"] == 400 and echec["resultat"]["detail"]

    # Le suivi garde son résultat un jour, puis la purge retire la tâche et son fichier.
    from datetime import timedelta

    from django.utils import timezone

    from personnel.models import TacheFond

    TacheFond.objects.filter(pk=identifiant).update(cree_le=timezone.now() - timedelta(hours=25))
    assert taches.purger_taches() == 1
    assert not TacheFond.objects.filter(pk=identifiant).exists()


def test_messagerie_medias_accuses_reponses_groupes_et_purge_de_48_heures(api, settings, tmp_path):
    from datetime import timedelta

    from django.contrib.auth.models import User
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.utils import timezone

    from personnel import messagerie
    from personnel.models import PieceMessage

    settings.MEDIA_ROOT = tmp_path
    alice, bob, chloe = _jeton(api, "394812H"), _jeton(api, "DRH-2018-044"), _jeton(api, "349812K")
    bob_id = User.objects.get(username="DRH-2018-044").id
    ouverte = api.post("/api/v1/messagerie/conversations/", {"destinataire": bob_id}, format="json", **alice)
    assert ouverte.status_code == 201
    conversation = ouverte.json()["id"]
    url = f"/api/v1/messagerie/conversations/{conversation}/messages/"

    # Une photo et un document accompagnent un message ; un exécutable est refusé.
    from io import BytesIO

    from PIL import Image

    tampon = BytesIO()
    Image.new("RGB", (900, 600), "teal").save(tampon, format="PNG")
    photo = SimpleUploadedFile("photo.png", tampon.getvalue(), content_type="image/png")
    note = SimpleUploadedFile("note.pdf", b"%PDF-1.4 note", content_type="application/pdf")
    interdit = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
    assert api.post(url, {"texte": "x", "fichiers": [interdit]}, format="multipart", **alice).status_code == 400
    envoye = api.post(url, {"texte": "Voici le dossier", "fichiers": [photo, note]}, format="multipart", **alice)
    assert envoye.status_code == 201
    corps = envoye.json()
    assert [piece["categorie"] for piece in corps["pieces"]] == ["image", "document"] and corps["pieces"][0]["apercu"] is True
    assert corps["statut"] == "envoye"

    # Le destinataire charge la conversation : « reçu », puis il l'ouvre : « lu ».
    lecture = api.get(url, **bob).json()
    def message(jeton, identifiant):
        return next(item for item in api.get(url, **jeton).json()["messages"] if item["id"] == identifiant)

    assert next(item for item in lecture["messages"] if item["id"] == corps["id"])["pieces"][1]["nom"] == "note.pdf"
    assert message(alice, corps["id"])["statut"] == "recu"
    assert api.post(f"/api/v1/messagerie/conversations/{conversation}/lu/", **bob).status_code == 200
    assert message(alice, corps["id"])["statut"] == "lu"

    # Les médias ne s'ouvrent que pour les participants ; la vignette est une image allégée.
    piece_id = corps["pieces"][0]["id"]
    assert api.get(f"/api/v1/messagerie/pieces/{piece_id}/", **chloe).status_code == 404
    vignette = api.get(f"/api/v1/messagerie/pieces/{piece_id}/?apercu=1", **bob)
    assert vignette.status_code == 200 and vignette["Content-Type"] == "image/jpeg"

    # Réponse citée, puis suppression pour tous : le texte et les médias disparaissent.
    reponse = api.post(url, {"texte": "Bien reçu", "reponse_a": corps["id"]}, format="json", **bob).json()
    assert reponse["reponse_a"]["id"] == corps["id"] and reponse["reponse_a"]["extrait"] == "Voici le dossier"
    assert api.delete(f"/api/v1/messagerie/messages/{corps['id']}/", **bob).status_code == 404
    assert api.delete(f"/api/v1/messagerie/messages/{corps['id']}/", **alice).status_code == 200
    efface = message(bob, corps["id"])
    assert efface["supprime"] is True and efface["texte"] == "" and efface["pieces"] == []
    assert api.get(f"/api/v1/messagerie/pieces/{piece_id}/", **bob).status_code == 410

    # Les médias d'un message se purgent au bout de 48 h ; le texte reste, le média est marqué expiré.
    nouveau = api.post(url, {"texte": "Une note vocale", "fichiers": [SimpleUploadedFile("voix.webm", b"audio", content_type="audio/webm")]}, format="multipart", **alice).json()
    element = PieceMessage.objects.get(pk=nouveau["pieces"][0]["id"])
    chemin = element.fichier.path
    assert messagerie.purger_medias() == 0
    PieceMessage.objects.filter(pk=element.pk).update(expire_le=timezone.now() - timedelta(minutes=1))
    assert messagerie.purger_medias() == 1
    element.refresh_from_db()
    assert element.expiree and not element.fichier
    import os

    assert not os.path.exists(chemin)
    apres = [m for m in api.get(url, **bob).json()["messages"] if m["id"] == nouveau["id"]][0]
    assert apres["texte"] == "Une note vocale" and apres["pieces"][0]["expiree"] is True
    assert api.get(f"/api/v1/messagerie/pieces/{element.pk}/", **bob).status_code == 410

    # Un groupe réunit au moins trois personnes et porte un nom.
    ids = [User.objects.get(username=m).id for m in ("DRH-2018-044", "349812K")]
    assert api.post("/api/v1/messagerie/conversations/", {"sujet": "", "participants": ids}, format="json", **alice).status_code == 400
    assert api.post("/api/v1/messagerie/conversations/", {"sujet": "Équipe", "participants": ids[:1]}, format="json", **alice).status_code == 400
    groupe = api.post("/api/v1/messagerie/conversations/", {"sujet": "Équipe", "participants": ids}, format="json", **alice)
    assert groupe.status_code == 201 and groupe.json()["groupe"] is True and groupe.json()["titre"] == "Équipe"


def test_export_excel_de_la_situation_administrative_par_position(api):
    import io
    import zipfile

    from personnel.models import Agent

    auth = _auth(api)
    agent = Agent.objects.exclude(matricule="DRH-2018-044").first()
    Agent.objects.filter(pk=agent.pk).update(situation="Détachement")

    def lire(position):
        reponse = api.get(f"/api/v1/situation/export/?position={position}", **auth)
        assert reponse.status_code == 200 and reponse["Content-Type"].endswith("spreadsheetml.sheet")
        noms = {
            "toutes": "effectif-du-personnel-",
            "activite": "personnel-en-activite-",
            "detachement": "personnel-en-detachement-",
            "disponibilite": "personnel-en-disponibilite-",
        }
        assert noms[position] in reponse["Content-Disposition"]
        with zipfile.ZipFile(io.BytesIO(reponse.content)) as classeur:
            return " ".join(
                classeur.read(nom).decode("utf-8", "ignore")
                for nom in classeur.namelist()
                if nom.endswith(("sharedStrings.xml", "sheet1.xml", "workbook.xml"))
            )

    from django.contrib.auth.models import User

    from personnel.models import ParametresMinistere, Profil

    tout = lire("toutes")
    assert agent.matricule in lire("detachement")
    assert agent.matricule not in lire("activite")
    assert agent.matricule in tout
    assert "Organisme" not in tout
    assert "Situation du moment" not in tout
    assert "Fin de la position" not in tout
    assert "Jours restants" not in tout
    assert "Nom et prénoms" in tout and "Lieu de Travail" in tout and "Mode Recrutement" in tout
    assert "Date de prise de service dans la fonction" in tout and "Type d'agent" in tout
    assert "Cabinet" in tout and "DGPE" in tout
    assert "outlineLevel" in tout and "Structure  ·  Cabinet" in tout
    assert 'orientation="landscape"' in tout and 'fitToWidth="1"' in tout and "Print_Titles" in tout
    assert 'width="52"' not in tout
    assert "Direction des Affaires Financières" in tout
    assert "Service des Moyens Généraux (DGPE)" in tout
    Agent.objects.filter(matricule="523406L").update(structure="Direction du Personnel et de la Communication", direction="Direction du Personnel et de la Communication", sous_direction="", service="")
    assert "DGEPN" in lire("toutes")

    User.objects.create_user("ADM-LISTE", password="x")
    Profil.objects.create(user=User.objects.get(username="ADM-LISTE"), fonction="Administrateur", role="Administrateur", administrateur=True)
    ParametresMinistere.objects.update_or_create(pk=1, defaults={"admin_matricule": "ADM-LISTE"})
    Agent.objects.create(
        matricule="ADM-LISTE", nom="SYSTEME", prenoms="Admin", initiales="AS", corps="—", grade="—", echelon="—",
        structure="Cabinet",
    )
    auth = _auth(api)
    assert all(item["matricule"] != "ADM-LISTE" for item in api.get("/api/v1/agents/", **auth).json())
    assert "ADM-LISTE" not in lire("toutes")
    assert api.get("/api/v1/situation/export/?position=inconnue", **auth).status_code == 400


def test_detail_de_la_position_en_activite(api):
    from datetime import timedelta

    from django.utils import timezone

    from personnel.models import Agent, Demande
    from personnel.positions import details_activite, famille_position

    assert [famille_position(x) for x in ("En activité", "En formation", "En congé annuel", "Détachement", "Mise à disposition", "Disponibilité", "Hors cadre")] == [
        "activite", "activite", "activite", "detachement", "detachement", "disponibilite", "hors",
    ]
    jour = timezone.localdate()
    agent = Agent.objects.filter(situation="En activité").first()
    assert details_activite([agent])[agent.matricule] == "Présence au poste"
    Demande.objects.create(
        reference="CG-DET-1", agent=agent, nature="Congé de maternité (98 j)", categorie="conge", etape="Clôturée : congé accordé",
        responsable="DRH", echeance="", depose_le=jour, debut=jour - timedelta(days=2), fin=jour + timedelta(days=30),
    )
    assert details_activite([agent])[agent.matricule] == "Congé de maternité"
    Agent.objects.filter(pk=agent.pk).update(situation="Détachement")
    agent.refresh_from_db()
    assert details_activite([agent])[agent.matricule] == ""  # une autre position n'a pas de détail d'activité


def test_les_positions_suivent_les_dates_du_jour_par_tache_periodique(api):
    from datetime import timedelta

    from django.utils import timezone

    from personnel.models import Agent, PositionAdministrative
    from personnel.positions import en_activite
    from personnel.tasks import synchroniser_positions

    jour = timezone.localdate()
    agent = Agent.objects.filter(situation="En activité").first()
    # Un détachement qui a commencé hier : la tâche passe l'agent en détachement, et il sort de l'activité.
    PositionAdministrative.objects.create(
        agent=agent, type="detachement", structure_accueil="Ministère d'accueil", date_debut=jour - timedelta(days=1), date_fin=jour + timedelta(days=20),
    )
    assert synchroniser_positions() >= 1
    agent.refresh_from_db()
    assert agent.situation == "En détachement" and not en_activite(Agent.objects.filter(pk=agent.pk)).exists()
    # Le détachement est terminé : à la tâche suivante, l'agent redevient en activité.
    PositionAdministrative.objects.filter(agent=agent).update(date_fin=jour - timedelta(days=1))
    assert synchroniser_positions() >= 1
    agent.refresh_from_db()
    assert agent.situation == "En activité" and en_activite(Agent.objects.filter(pk=agent.pk)).exists()
    assert synchroniser_positions() == 0  # rien n'a changé depuis


def test_indicateurs_disciplinaires_decisions_par_degre_et_non_lieu(api):
    from django.utils import timezone

    from personnel.models import Agent, ProcedureDisciplinaire

    auth = _auth(api)
    jour = timezone.localdate()
    agents = list(Agent.objects.all()[:4])
    ProcedureDisciplinaire.objects.all().delete()

    def ouvrir(agent, ref, degre, avis):
        ProcedureDisciplinaire.objects.create(
            agent=agent, reference=ref, degre=degre, avis=avis, grief="Faute", description="Test", saisine=jour,
            date_decision=jour if avis in {"sanction", "classee"} else None,
        )

    ouvrir(agents[0], "DISC-T-1", 1, "instruction")
    ouvrir(agents[1], "DISC-T-2", 1, "sanction")
    ouvrir(agents[2], "DISC-T-3", 2, "sanction")
    ouvrir(agents[3], "DISC-T-4", 2, "classee")
    indicateurs = api.get("/api/v1/carrieres/discipline/", **auth).json()["indicateurs"]
    assert indicateurs["instruction"] == 1
    assert (indicateurs["decisions"], indicateurs["decisions_premier_degre"], indicateurs["decisions_second_degre"], indicateurs["non_lieu"]) == (3, 1, 1, 1)


def test_recherche_agents_sans_ordre_ni_casse(api):
    auth = _auth(api)
    tous = api.get("/api/v1/agents/", **auth).json()
    assert tous
    cible = tous[0]
    mots = f"{cible['prenoms']} {cible['nom']}".upper().split()
    trouves = api.get("/api/v1/agents/", {"q": " ".join(reversed(mots)).lower()}, **auth).json()
    assert cible["matricule"] in {item["matricule"] for item in trouves}


def test_le_circuit_configure_gouverne_chaque_visa_et_solde_le_registre(api):
    from datetime import timedelta

    from django.contrib.auth.models import User
    from personnel.models import Absence, Demande, Profil

    drh = _jeton(api, "DRH-2018-044")
    chef, agent = _jeton(api, "349812K"), _jeton(api, "394812H")
    Profil.objects.filter(user__username="394812H").update(superieur=User.objects.get(username="349812K"))
    lundi = timezone.localdate() + timedelta(days=(7 - timezone.localdate().weekday()) % 7 or 7)
    periode = {"debut": lundi.isoformat(), "fin": (lundi + timedelta(days=3)).isoformat()}

    # Une étape doit porter un rôle réel : sinon personne ne pourrait la viser.
    libre = {"nom": "Libre", "etapes": [{"instance": "Comité fantaisiste", "fonction": "x"}], "attributions": []}
    assert api.post("/api/v1/circuits/configuration/", libre, format="json", **drh).status_code == 400

    absence = api.post("/api/v1/circuits/elements/absence/", {"libelle": "Absence à deux visas"}, format="json", **drh).json()
    circuit = {
        "nom": "Deux visas",
        "etapes": [{"instance": "Chef de service", "fonction": "Supérieur"}, {"instance": "Directeur", "fonction": "DRH"}],
        "attributions": [{"famille": "absence", "code": absence["code"]}],
    }
    assert api.post("/api/v1/circuits/configuration/", circuit, format="json", **drh).status_code == 201
    depot = api.post("/api/v1/agents/394812H/conges/demande/", {"type": absence["code"], **periode}, format="json", **agent)
    demande = next(item for item in depot.json()["demandes"] if item["nature"].startswith("Absence à deux visas"))
    reference = demande["reference"]
    decision = f"/api/v1/demandes-actes/{reference}/decision/"
    assert [visa["instance"] for visa in demande["visas"]][1:3] == ["Supérieur hiérarchique", "Directeur"]

    # Le premier visa revient au N+1 rattaché ; le suivant, au rôle de l'étape.
    assert api.post(decision, {"sens": "valider"}, format="json", **drh).status_code == 403
    registre = Absence.objects.get(demande__reference=reference)
    assert api.post(f"/api/v1/absences/{registre.pk}/decision/", {"sens": "valider", "motif": "Raccourci"}, format="json", **drh).status_code == 409
    assert api.post(decision, {"sens": "valider"}, format="json", **chef).status_code == 200
    assert api.post(decision, {"sens": "valider"}, format="json", **chef).status_code == 403
    assert Absence.objects.get(pk=registre.pk).decision == "en_attente"
    assert api.post(decision, {"sens": "valider"}, format="json", **drh).status_code == 200
    # Le visa RH est toujours ajouté à la fin du circuit d'une demande d'absence ou de congé.
    assert api.post(decision, {"sens": "valider"}, format="json", **drh).status_code == 200

    # Le dernier visa ouvre le parcours papier de l'acte ; à sa signature, la demande est close et l'absence est décidée au registre : pas de seconde validation.
    assert Demande.objects.get(reference=reference).etape == "Validée : acte à rédiger"
    assert Absence.objects.get(pk=registre.pk).decision == "en_attente"
    _jusqu_a_la_signature(api, reference)
    assert Demande.objects.get(reference=reference).etape.startswith("Clôturée")
    assert Absence.objects.get(pk=registre.pk).decision == "validee"


def test_onglets_ma_team_et_evenements_du_profil_agent(api):
    from django.contrib.auth.models import User
    from personnel.models import LecturePublication, Notification, Profil, Publication

    drh = _jeton(api, "DRH-2018-044")
    agent = _jeton(api, "394812H")
    chef = _jeton(api, "349812K")
    Profil.objects.filter(user__username="394812H").update(superieur=User.objects.get(username="349812K"))

    # L'équipe de communication rédige un événement, le DRH le vise : les agents le reçoivent sans habilitation de communication.
    cree = api.post(
        "/api/v1/communication/",
        {"nature": "evenement", "urgence": "important", "perimetre": "tous", "intitule": "Journée de la fonction publique", "corps": "Rendez-vous au siège le 23 juin.", "diffuser": "true"},
        format="json",
        **drh,
    )
    assert cree.status_code == 201
    identifiant = cree.json()["id"]
    assert identifiant not in {item["id"] for item in api.get("/api/v1/evenements/", **agent).json()["evenements"]}  # pas encore visé
    assert api.post(f"/api/v1/communication/{identifiant}/viser/", **drh).status_code == 200

    evenements = api.get("/api/v1/evenements/", **agent)
    assert evenements.status_code == 200
    ligne = next(item for item in evenements.json()["evenements"] if item["id"] == identifiant)
    assert ligne["nature_libelle"] == "Événement" and ligne["vue"] is False and ligne["lue"] is False

    # La notification de la barre du haut conduit à l'onglet Événements du profil.
    notification = Notification.objects.get(destinataire__username="394812H", titre="Nouvel événement")
    assert notification.lien == f"/app/agents?onglet=evenements&evenement={identifiant}"
    assert not Notification.objects.filter(destinataire__username="DRH-2018-044", titre="Nouvel événement").exists()  # l'auteur du visa n'est pas notifié

    # L'ouverture du détail vaut « vu », sans rien confirmer ; un brouillon ou une publication hors périmètre ne se lit pas.
    assert api.post(f"/api/v1/evenements/{identifiant}/vu/", **agent).status_code == 200
    assert LecturePublication.objects.filter(publication_id=identifiant, lecteur__username="394812H", lu_le__isnull=True).exists()
    ligne = next(item for item in api.get("/api/v1/evenements/", **agent).json()["evenements"] if item["id"] == identifiant)
    assert ligne["vue"] is True and ligne["lue"] is False
    notification.refresh_from_db()
    assert notification.lue is True  # ouvrir la publication éteint la notification qui l'annonçait
    brouillon = Publication.objects.create(reference="REF/TEST/B", nature="evenement", urgence="normal", intitule="Brouillon", corps="x", statut="brouillon")
    assert api.post(f"/api/v1/evenements/{brouillon.id}/vu/", **agent).status_code == 403
    assert api.post(f"/api/v1/evenements/{brouillon.id}/lu/", **agent).status_code == 403
    assert brouillon.id not in {item["id"] for item in api.get("/api/v1/evenements/", **agent).json()["evenements"]}

    # Ma team : le supérieur voit l'agent rattaché, l'agent voit son supérieur ; chacun ne consulte que la sienne.
    equipe_chef = api.get("/api/v1/agents/349812K/equipe/", **chef)
    assert equipe_chef.status_code == 200
    membres = {item["matricule"]: item for item in equipe_chef.json()["membres"]}
    assert membres["394812H"]["relation"] in {"rattache", "service"} and membres["394812H"]["presence"]["badge"]
    assert "349812K" not in membres
    equipe_agent = {item["matricule"]: item for item in api.get("/api/v1/agents/394812H/equipe/", **agent).json()["membres"]}
    assert equipe_agent["349812K"]["relation"] == "superieur"
    assert api.get("/api/v1/agents/349812K/equipe/", **agent).status_code == 403


def test_module_dont_toutes_les_rubriques_sont_refusees_est_refuse_aussi_cote_serveur(api):
    from personnel.models import ModuleHabilitation, Profil

    drh = _jeton(api, "DRH-2018-044")
    modules = list(ModuleHabilitation.objects.all())
    rbac = next(item for item in modules if item.libelle == "Statistiques & RBAC")
    profil = Profil.objects.get(user__username="DRH-2018-044")
    profil.administrateur = False
    profil.habilitations = ["validation"] * len(modules)
    profil.precisions = {str(item.pk): "refus" for item in rbac.fonctions.all()}
    profil.save()

    # Le module garde son niveau dans la matrice, mais aucune rubrique n'est ouverte : il est refusé au compte.
    acces = api.get("/api/v1/me/", **drh).json()["acces"]
    assert acces["modules"]["Statistiques & RBAC"] == "refus"
    assert acces["modules"]["GPEC"] == "validation"

    # Le serveur refuse aussi ce que le menu cache.
    for route in ("/api/v1/dashboard/etats/", "/api/v1/statistiques/compositions/", "/api/v1/utilisateurs/", "/api/v1/communication/", "/api/v1/structures/", "/api/v1/grades/"):
        assert api.get(route, **drh).status_code == 403, route
    # Les routes que tout agent connecté utilise pour lui-même restent ouvertes.
    assert api.get("/api/v1/notifications/", **drh).status_code == 200
    assert api.get("/api/v1/formation/", **drh).status_code == 200

    # Rouvrir une seule rubrique rouvre ses routes, et elles seules.
    statistiques = rbac.fonctions.get(libelle="Statistiques")
    profil.precisions = {**profil.precisions, str(statistiques.pk): "lecture"}
    profil.save()
    assert api.get("/api/v1/me/", **drh).json()["acces"]["modules"]["Statistiques & RBAC"] == "validation"
    assert api.get("/api/v1/statistiques/compositions/", **drh).status_code == 200
    assert api.get("/api/v1/utilisateurs/", **drh).status_code == 403


def test_garde_des_rubriques_carrieres_besoins_et_dotation(api):
    from personnel.models import ModuleHabilitation, Profil

    drh = _jeton(api, "DRH-2018-044")
    modules = list(ModuleHabilitation.objects.all())
    profil = Profil.objects.get(user__username="DRH-2018-044")
    profil.administrateur = False
    profil.habilitations = ["validation"] * len(modules)
    # Seules ces rubriques sont refusées ; le reste du compte garde son niveau.
    refusees = {("Carrières & Actes", "Situation administrative"), ("GPEC", "Expression des besoins"), ("GPEC", "Recrutement")}
    profil.precisions = {str(f.pk): "refus" for m in modules for f in m.fonctions.all() if (m.libelle, f.libelle) in refusees}
    profil.save()

    for route in ("/api/v1/carrieres/", "/api/v1/carrieres/registres/", "/api/v1/avancements/export/", "/api/v1/besoins/", "/api/v1/dotation/", "/api/v1/dotation-agents/"):
        assert api.get(route, **drh).status_code == 403, route
    # Ce qui sert à chaque agent pour lui-même, ou à une autre rubrique, reste ouvert.
    for route in ("/api/v1/mobilite/", "/api/v1/besoins/mes-fiches/", "/api/v1/carrieres/absences/", "/api/v1/nomenclature/"):
        assert api.get(route, **drh).status_code == 200, route


def test_la_demande_part_au_superieur_rattache(api):
    """La demande est adressée au N+1 du compte. Sans rattachement, elle ne part pas et le manque est signalé."""
    from datetime import timedelta

    from django.contrib.auth.models import User

    from personnel.models import Notification, Profil

    Profil.objects.filter(user__username="394812H").update(superieur=None)
    agent = _jeton(api, "394812H")
    demain = (timezone.localdate() + timedelta(days=1)).isoformat()
    periode = {"debut": demain, "fin": demain}
    # Un acte RH sans période ne passe pas par le N+1 : il part même sans supérieur rattaché, directement au visa RH.
    rh = api.post("/api/v1/agents/394812H/actes-demandes/", {"type": "attestation-travail", "motif": "Sans N+1"}, format="json", **agent)
    assert rh.status_code == 201
    attestation = next(item for item in rh.json()["demandes"] if item["categorie"] == "acte" and item["motif"] == "Sans N+1")
    assert attestation["etape"] == "Étape 2 : Visa RH ou sous-direction du personnel"
    # Un acte pour une période passe d'abord par le N+1 : sans rattachement, il ne part pas.
    sans = api.post("/api/v1/agents/394812H/actes-demandes/", {"type": "permission", "motif": "Dossier de visa", **periode}, format="json", **agent)
    assert sans.status_code == 400
    assert "supérieur hiérarchique" in sans.json()["detail"]
    assert Notification.objects.filter(titre="Agent sans supérieur hiérarchique", message__contains="394812H", lue=False).exists()

    n1 = User.objects.get(username="349812K")
    Profil.objects.filter(user__username="394812H").update(role="Chef de service", superieur=n1)
    acte = api.post("/api/v1/agents/394812H/actes-demandes/", {"type": "permission", "motif": "Dossier de visa", **periode}, format="json", **agent)
    assert acte.status_code == 201
    demande = next(item for item in acte.json()["demandes"] if item["categorie"] == "acte" and item["motif"] == "Dossier de visa")
    assert demande["etape"] == "Étape 2 : Supérieur hiérarchique"
    assert demande["visas"][1]["avis"] == "En attente"
    assert demande["visas"][1]["titulaire"] == n1.get_full_name()
    assert demande["responsable"] == n1.get_full_name()

    drh = _jeton(api, "DRH-2018-044")
    chef = _jeton(api, "349812K")
    decision = f"/api/v1/demandes-actes/{demande['reference']}/decision/"
    assert api.post(decision, {"sens": "valider"}, format="json", **drh).status_code == 403
    assert api.post(decision, {"sens": "valider"}, format="json", **agent).status_code == 403
    assert api.post(decision, {"sens": "valider"}, format="json", **chef).status_code == 200

    debut = timezone.localdate() + timedelta(days=10)
    conge = api.post(
        "/api/v1/agents/394812H/conges/demande/",
        {"type": "convenance-personnelle", "debut": debut.isoformat(), "fin": (debut + timedelta(days=3)).isoformat()},
        format="json", **agent,
    )
    assert conge.status_code == 201
    demande_conge = next(item for item in conge.json()["demandes"] if item["categorie"] == "conge")
    assert demande_conge["etape"] == "Étape 2 : Supérieur hiérarchique"
    assert demande_conge["visas"][1]["titulaire"] == n1.get_full_name()


def test_supprimer_une_structure_rattache_ses_comptes_a_la_structure_superieure(api):
    from personnel.models import EntiteTutelle, Profil

    auth = _connexion(api, "DRH-2018-044")
    drh = EntiteTutelle.objects.get(code="drh")
    feuille = EntiteTutelle.objects.create(code="sd-essai-comptes", nom="Sous-direction Essai Comptes", pole=drh.pole, niveau="sous-direction", parent=drh)
    Profil.objects.filter(user__username__in=["411904C", "349812K"]).update(structure=feuille)
    Profil.objects.filter(user__username="394812H").update(interim=feuille)

    reponse = api.delete("/api/v1/structures/sd-essai-comptes/", **auth)

    assert reponse.status_code == 200
    assert reponse.json() == {"comptes": 2, "vers": drh.nom, "interims": 1}
    assert not EntiteTutelle.objects.filter(code="sd-essai-comptes").exists()
    assert set(Profil.objects.filter(user__username__in=["411904C", "349812K"]).values_list("structure__code", flat=True)) == {"drh"}
    assert Profil.objects.get(user__username="394812H").interim_id is None


def test_supprimer_une_structure_sous_le_ministere_ne_deplace_pas_ses_comptes(api):
    from personnel.models import EntiteTutelle, Profil

    auth = _connexion(api, "DRH-2018-044")
    ministere = EntiteTutelle.objects.get(code="ministere")
    direction = EntiteTutelle.objects.create(code="dg-essai-comptes", nom="Direction Générale Essai Comptes", pole=EntiteTutelle.objects.get(code="dgpe").pole, niveau="direction-generale", parent=ministere)
    Profil.objects.filter(user__username="411904C").update(structure=direction)

    reponse = api.delete("/api/v1/structures/dg-essai-comptes/", **auth)

    # Au niveau du ministère, un compte verrait tous les agents : la suppression est refusée et rien ne bouge.
    assert reponse.status_code == 400 and "aucune structure supérieure" in reponse.json()["detail"]
    assert EntiteTutelle.objects.filter(code="dg-essai-comptes").exists()
    assert Profil.objects.get(user__username="411904C").structure_id == direction.pk


def test_supprimer_une_structure_encore_protegee_remet_les_comptes_en_place(api):
    from datetime import date

    from personnel.models import BesoinFormation, EntiteTutelle, Profil, TypeFormation

    auth = _connexion(api, "DRH-2018-044")
    drh = EntiteTutelle.objects.get(code="drh")
    feuille = EntiteTutelle.objects.create(code="sd-essai-protegee", nom="Sous-direction Essai Protégée", pole=drh.pole, niveau="sous-direction", parent=drh)
    Profil.objects.filter(user__username="411904C").update(structure=feuille)
    type_formation = TypeFormation.objects.first()
    assert type_formation is not None
    BesoinFormation.objects.create(annee=2026, structure=feuille, type_formation=type_formation, intitule="Essai", exprime_le=date(2026, 1, 5))

    reponse = api.delete("/api/v1/structures/sd-essai-protegee/", **auth)

    assert reponse.status_code == 400 and "besoins de formation" in reponse.json()["detail"]
    assert EntiteTutelle.objects.filter(code="sd-essai-protegee").exists()
    assert Profil.objects.get(user__username="411904C").structure_id == feuille.pk  # le déplacement des comptes est annulé


def test_le_chef_de_service_suit_les_conges_de_son_equipe_sans_entrer_dans_la_grh(api):
    from django.contrib.auth.models import User

    from personnel.models import Agent, PlanConge, Profil

    chef = User.objects.get(username="394812H")
    Profil.objects.filter(user=chef).update(role="Chef de service", habilitations=None)
    Profil.objects.filter(user__username="318490K").update(superieur=chef)
    PlanConge.objects.create(exercice=2026, agent=User.objects.get(username="318490K"), debut="2026-07-06", fin="2026-07-17", palier="hierarchie", chez=chef)
    jeton = _jeton(api, "394812H")

    # La GRH est fermée : ni la rubrique Congés ni le registre général.
    acces = api.get("/api/v1/me/", **jeton).json()["acces"]
    assert acces["fonctions"]["Carrières & Actes|Congés"] == "refus" and acces["fonctions"]["Carrières & Actes|Absences"] == "refus"
    assert api.get("/api/v1/carrieres/conges/", **jeton).status_code == 403
    # Le suivi de l'équipe s'ouvre, limité à ses agents.
    reponse = api.get("/api/v1/dashboard/equipe/conges/", **jeton)
    assert reponse.status_code == 200
    matricules = {ligne["agent"]["matricule"] for ligne in reponse.json()["suivi"]}
    visibles = {agent["matricule"] for agent in api.get("/api/v1/dashboard/equipe/", **jeton).json().get("soldes", [])}
    assert "318490K" in matricules and "394812H" not in matricules
    # Le radar annuel accompagne le suivi : quatre trimestres, douze mois, au seuil de continuité.
    assert len(reponse.json()["trimestres"]) == 4 and len(reponse.json()["mensuel"]) == 12 and reponse.json()["seuil"] > 0
    assert not visibles or matricules <= visibles
    assert len(matricules) < Agent.objects.count()
    # Un simple agent n'y a pas accès.
    Profil.objects.filter(user__username="411904C").update(role="Agent", habilitations=None)
    assert api.get("/api/v1/dashboard/equipe/conges/", **_jeton(api, "411904C")).status_code == 403


def test_la_grh_est_fermee_aux_sous_directeurs_hors_des_services_rh(api):
    from django.contrib.auth.models import User

    from personnel.models import EntiteTutelle, Profil
    from personnel.utilisateurs import acces_menu

    pole = EntiteTutelle.objects.get(code="drh").pole

    def structure(code, niveau="sous-direction"):
        return EntiteTutelle.objects.filter(code=code).first() or EntiteTutelle.objects.create(code=code, nom=code, pole=pole, niveau=niveau)

    def profil(matricule, role, entite):
        compte = User.objects.create_user(matricule, password="Sigrh-Dev-2026")
        return Profil.objects.create(user=compte, fonction=role, role=role, structure=entite)

    personnel = structure("sous-direction-du-personnel")
    ailleurs = structure("sd-budget-test")
    sd_rh = profil("SD-RH", "Sous directeur", personnel)
    sd_autre = profil("SD-AUTRE", "Sous directeur", ailleurs)
    chef_rh = profil("CHEF-RH", "Chef de service", personnel)

    def droit(compte, module, fonction):
        return acces_menu(Profil.objects.get(pk=compte.pk))["fonctions"][f"{module}|{fonction}"]

    # DRH sans titulaire : la sous-direction du personnel joue son rôle au quotidien.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Agent")
    assert droit(sd_rh, "Carrières & Actes", "Congés") != "refus"
    assert droit(chef_rh, "Carrières & Actes", "Congés") == "validation"
    for module, fonction in (("Carrières & Actes", "Congés"), ("Carrières & Actes", "Situation administrative"), ("Statistiques & RBAC", "Statistiques")):
        assert droit(sd_autre, module, fonction) == "refus"
    # Il garde son équipe, et l'API refuse la GRH.
    assert droit(sd_autre, "Statistiques & RBAC", "Tableau de bord") != "refus"
    assert api.get("/api/v1/carrieres/conges/", **_jeton(api, "SD-AUTRE")).status_code == 403
    assert api.get("/api/v1/carrieres/conges/", **_jeton(api, "SD-RH")).status_code == 200
    # DRH nommé : il englobe les fonctions de la sous-direction du personnel de la DAAF, qui sort de la GRH.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Directeur", structure=EntiteTutelle.objects.get(code="drh"))
    if personnel.parent_id != EntiteTutelle.objects.get(code="drh").pk:
        assert droit(sd_rh, "Carrières & Actes", "Congés") == "refus"


def test_cote_direction_la_grh_revient_au_drh_ou_au_daaf_selon_le_cas(api):
    from django.contrib.auth.models import User

    from personnel.models import EntiteTutelle, Profil
    from personnel.utilisateurs import acces_menu

    drh_poste = EntiteTutelle.objects.get(code="drh")
    autre = EntiteTutelle.objects.create(code="dir-test", nom="Direction de test", pole=drh_poste.pole, niveau="direction-centrale")
    daaf_dir = EntiteTutelle.objects.create(code="daaf-test", nom="DAAF de test", pole=drh_poste.pole, niveau="direction-centrale")

    def profil(matricule, entite, interim=None):
        compte = User.objects.create_user(matricule, password="Sigrh-Dev-2026")
        return Profil.objects.create(user=compte, fonction="Directeur", role="Directeur", structure=entite, interim=interim)

    daaf = profil("DAAF-X", daaf_dir, interim=drh_poste)
    directeur = profil("DIR-X", autre)

    def conges(compte):
        return acces_menu(Profil.objects.get(pk=compte.pk))["fonctions"]["Carrières & Actes|Congés"]

    # DRH pas encore nommé : le DAAF qui assume l'intérim, et lui seul, entre dans la GRH.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Agent")
    assert conges(daaf) != "refus" and conges(directeur) == "refus"
    assert api.get("/api/v1/carrieres/conges/", **_jeton(api, "DIR-X")).status_code == 403
    # DRH nommé : le DAAF en sort, même si l'intérim est resté inscrit sur son compte.
    Profil.objects.filter(user__username="DRH-2018-044").update(role="Directeur", structure=drh_poste)
    nomme = profil("DRH-X", drh_poste)
    assert conges(nomme) != "refus" and conges(daaf) == "refus" and conges(directeur) == "refus"

def test_apres_validation_l_agent_modifie_son_calendrier_ou_demande_hors_planification(api):
    """Calendrier validé : une modification motivée est jugée par le N+1 seul ; un congé hors planification passe par le circuit, le N+1 en premier."""
    from django.contrib.auth.models import User

    from personnel.models import Agent, Notification, PlanConge, Profil, RepriseConge

    url = "/api/v1/conges/planification/"
    chef_nom, agent_nom = "349812K", "394812H"
    Profil.objects.filter(user__username=agent_nom).update(superieur=User.objects.get(username=chef_nom))
    Agent.objects.filter(matricule=agent_nom).update(conges_acquis=30, conges_consommes=0)
    agent, chef = _connexion(api, agent_nom), _connexion(api, chef_nom)
    api.post(f"{url}deposer/", {"exercice": 2026, "debut": "2026-07-06", "fin": "2026-08-04"}, format="json", **agent)
    assert api.post(f"{url}valider-equipe/", {"exercice": 2026, "chevauchements_acceptes": True}, format="json", **chef).status_code == 200
    plan = PlanConge.objects.get(agent__username=agent_nom, exercice=2026)
    assert plan.palier == "publie"

    # 1. Modification motivée : elle arrive chez le N+1, qui l'accepte ; les dates changent.
    demande = api.post(f"{url}{plan.id}/reprise/", {"debut": "2026-09-07", "fin": "2026-10-06", "motif": "Raison familiale (jeu de test)"}, format="json", **agent)
    assert demande.status_code == 201, demande.content
    reprise = RepriseConge.objects.get(plan=plan)
    assert reprise.palier == "hierarchie" and reprise.chez.username == chef_nom
    assert api.post(f"{url}reprises/{reprise.id}/", {"sens": "accepter"}, format="json", **agent).status_code == 403
    assert api.post(f"{url}reprises/{reprise.id}/", {"sens": "refuser"}, format="json", **chef).status_code == 400  # motif exigé
    assert api.post(f"{url}reprises/{reprise.id}/", {"sens": "accepter"}, format="json", **chef).status_code == 200
    plan.refresh_from_db()
    reprise.refresh_from_db()
    assert reprise.palier == "acceptee" and str(plan.debut) == "2026-09-07" and plan.palier == "publie"
    assert Notification.objects.filter(destinataire__username=agent_nom, titre="Modification de congés acceptée").exists()

    # 2. Congé hors planification : motif obligatoire, puis le N+1 est le premier à viser.
    base = {"type": "conge-annuel", "hors_planification": True, "debut": "2026-12-14", "fin": "2026-12-18"}
    court = api.post(f"/api/v1/agents/{agent_nom}/conges/demande/", {**base, "motif_hors_planification": "Urgent"}, format="json", **agent)
    assert court.status_code == 400
    depot = api.post(f"/api/v1/agents/{agent_nom}/conges/demande/", {**base, "motif_hors_planification": "Force majeure (jeu de test)"}, format="json", **agent)
    assert depot.status_code in (200, 201), depot.content
    visas = api.get("/api/v1/demandes-actes/", **chef).json()["a_traiter"]
    assert any("hors planification" in ligne["nature"] for ligne in visas)

def test_le_qr_du_dossier_se_verifie_sans_connexion(api):
    from django.core.cache import cache

    from personnel.models import Agent, EtatEdite
    from personnel.verification import enregistrer_etat

    cache.clear()
    jeton = _token(api)
    pdf = api.get("/api/v1/agents/349812K/dossier/", HTTP_AUTHORIZATION=f"Token {jeton}")
    assert pdf.status_code == 200
    # Chaque état remis est inscrit au registre, avec l'empreinte de son contenu.
    assert EtatEdite.objects.filter(matricule="349812K").count() == 1

    agent = Agent.objects.get(matricule="349812K")
    etat = enregistrer_etat(agent, None)
    reponse = api.get(f"/api/v1/verification/dossier/{etat.jeton}/")
    corps = reponse.json()
    assert corps["authentique"] is True
    assert corps["reference"] == "DOS-349812K"
    assert corps["contenu_inchange"] is True
    assert len(corps["empreinte"]) == 12
    assert "KOFFI" not in str(corps)  # seules les initiales sont publiques

    # Le dossier évolue : l'état reste authentique, mais la page le signale.
    agent.grade = "A9"
    agent.save()
    assert api.get(f"/api/v1/verification/dossier/{etat.jeton}/").json()["contenu_inchange"] is False

    # Un jeton falsifié n'est pas reconnu.
    assert api.get(f"/api/v1/verification/dossier/{etat.jeton[:-3]}abc/").json()["authentique"] is False

    # Révocation par le gestionnaire du dossier : la page dit « révoqué ».
    revocation = api.post(
        f"/api/v1/agents/349812K/etats/{etat.pk}/revoquer/", {"motif": "Erreur"}, format="json",
        HTTP_AUTHORIZATION=f"Token {jeton}",
    )
    assert revocation.status_code == 200
    apres = api.get(f"/api/v1/verification/dossier/{etat.jeton}/").json()
    assert apres["authentique"] is False and apres["revoque"] is True


def test_la_verification_publique_est_limitee(api):
    from django.core.cache import cache

    cache.clear()
    codes = [api.get("/api/v1/verification/dossier/faux/").status_code for _ in range(12)]
    assert codes[:10] == [200] * 10
    assert 429 in codes[10:]


def test_la_liste_des_etats_remis_est_reservee_au_gestionnaire(api):
    from django.core.cache import cache

    cache.clear()
    jeton = _token(api)
    api.get("/api/v1/agents/349812K/dossier/", HTTP_AUTHORIZATION=f"Token {jeton}")
    liste = api.get("/api/v1/agents/349812K/etats/", HTTP_AUTHORIZATION=f"Token {jeton}")
    assert liste.status_code == 200
    assert len(liste.json()) == 1 and liste.json()[0]["revoque_le"] is None
    assert api.get("/api/v1/agents/349812K/etats/").status_code == 401


def test_les_pages_portent_les_en_tetes_de_securite(client):
    reponse = client.get("/sigrh/")
    assert "default-src 'self'" in reponse["Content-Security-Policy"]
    assert "script-src 'self'" in reponse["Content-Security-Policy"]
    assert reponse["Referrer-Policy"] == "same-origin"
    assert reponse["X-Content-Type-Options"] == "nosniff"
    assert "camera=()" in reponse["Permissions-Policy"]


def test_la_limite_globale_de_debit_repond_429(api, monkeypatch):
    """Au-delà du plafond, un compte valide reçoit 429 plutôt que de saturer l'API."""
    from rest_framework.throttling import SimpleRateThrottle

    jeton = _token(api)
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "utilisateur", "4/min")
    codes = [api.get("/api/v1/agents/349812K/etats/", HTTP_AUTHORIZATION=f"Token {jeton}").status_code for _ in range(8)]
    assert codes[0] != 429 and 429 in codes


def test_les_exports_lourds_ont_un_plafond_plus_bas(api, monkeypatch):
    """Un export (ici l'état des congés) est limité plus bas que le reste de l'API."""
    from rest_framework.throttling import SimpleRateThrottle

    jeton = _token(api)
    monkeypatch.setitem(SimpleRateThrottle.THROTTLE_RATES, "lourd", "2/min")
    codes = [
        api.get("/api/v1/agents/349812K/social/rapport/", HTTP_AUTHORIZATION=f"Token {jeton}", HTTP_X_SANS_FOND="1").status_code
        for _ in range(5)
    ]
    assert 429 in codes and codes[0] != 429


def test_le_logotype_du_ministere_se_remplace_et_se_retablit(api):
    import base64

    from django.core.files.uploadedfile import SimpleUploadedFile

    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
    auth = _connexion(api, "DRH-2018-044")
    assert api.get("/api/v1/public/identite/").json()["logotype_url"] == ""
    simple = _connexion(api, "394812H")
    fichier = lambda: {"fichier": SimpleUploadedFile("logo.png", png, content_type="image/png")}  # noqa: E731
    assert api.post("/api/v1/parametres/logotype/", fichier(), format="multipart", **simple).status_code == 403
    assert api.post("/api/v1/parametres/logotype/", {"fichier": SimpleUploadedFile("n.txt", b"x", content_type="text/plain")}, format="multipart", **auth).status_code == 400
    depot = api.post("/api/v1/parametres/logotype/", fichier(), format="multipart", **auth)
    assert depot.status_code == 200 and depot.json()["logotype_url"]
    # Lu sans connexion : la page de connexion le montre aussi.
    assert api.get("/api/v1/public/identite/").json()["logotype_url"] == depot.json()["logotype_url"]
    assert api.delete("/api/v1/parametres/logotype/retirer/", **auth).json()["logotype_url"] == ""
    assert api.get("/api/v1/public/identite/").json()["logotype_url"] == ""


def test_l_api_repond_503_tant_qu_une_migration_est_en_attente(api, monkeypatch):
    from config import migrations_a_jour

    monkeypatch.setattr(migrations_a_jour, "migrations_en_attente", lambda: ["personnel.0999_exemple"])
    reponse = api.get("/api/v1/public/identite/")
    assert reponse.status_code == 503
    assert reponse.json()["migrations"] == ["personnel.0999_exemple"]
    assert reponse["Retry-After"]
    # Le front reste servi : l'utilisateur voit un message, pas une page blanche.
    assert api.get("/sigrh/").status_code == 200
    monkeypatch.setattr(migrations_a_jour, "migrations_en_attente", lambda: [])
    assert api.get("/api/v1/public/identite/").status_code == 200


def test_la_garde_des_migrations_voit_une_base_a_jour():
    from config import migrations_a_jour

    migrations_a_jour._etat.update(quand=0.0, noms=[])
    assert migrations_a_jour.migrations_en_attente() == []


def test_sante_detaillee_controle_les_dependances(api, monkeypatch):
    from personnel import sante

    reponse = api.get("/api/v1/health/detail/")
    corps = reponse.json()
    assert reponse.status_code == 200 and corps["status"] in {"ok", "degrade"}
    assert corps["composants"]["base"] == "ok" and corps["composants"]["cache"] == "ok"
    assert corps["version"] == api.get("/api/v1/health/").json()["version"]

    # Une dépendance secondaire en panne : service dégradé mais toujours servi.
    monkeypatch.setattr(sante, "_disque", lambda: False)
    secondaire = api.get("/api/v1/health/detail/")
    assert secondaire.status_code == 200 and secondaire.json()["status"] == "degrade"
    assert secondaire.json()["composants"]["disque"] == "ko"

    # La base en panne : 503, la supervision doit alerter.
    monkeypatch.setattr(sante, "_base", lambda: False)
    assert api.get("/api/v1/health/detail/").status_code == 503


def test_le_journal_d_audit_trace_les_actions_sensibles_sans_corps(api, caplog):
    import logging

    caplog.set_level(logging.INFO, logger="sigrh.audit")
    jeton = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {jeton}"}
    api.post("/api/v1/parametres/inactivite/", {"minutes": 15}, format="json", **auth)
    api.get("/api/v1/situation/export/", **auth)
    api.get("/api/v1/me/", **auth)  # lecture ordinaire : pas tracée
    lignes = [r.getMessage() for r in caplog.records if r.name == "sigrh.audit"]
    assert any("ECRITURE POST /api/v1/auth/login/" in ligne for ligne in lignes)
    assert any("ECRITURE POST /api/v1/parametres/inactivite/" in ligne and "auteur=DRH-2018-044" in ligne for ligne in lignes)
    assert any("EXPORT GET /api/v1/situation/export/" in ligne for ligne in lignes)
    assert not any("/api/v1/me/ " in ligne for ligne in lignes)
    assert not any("Sigrh-Dev-2026" in ligne for ligne in lignes)


def test_la_version_de_l_api_est_celle_du_front_et_du_journal_des_modifications():
    import json
    from pathlib import Path

    from django.conf import settings

    racine = Path(settings.BASE_DIR).parent
    front = json.loads((racine / "client" / "package.json").read_text(encoding="utf-8"))["version"]
    assert settings.VERSION_APPLICATION == front
    assert f"## [{front}]" in (racine / "CHANGELOG.md").read_text(encoding="utf-8")


def test_l_etat_des_retraites_calcule_l_annee_de_depart_depuis_le_dossier_de_retraite(api):
    """Régression : sur une source rattachée à l'agent, le grade se lisait au mauvais niveau (erreur 500)."""
    auth = _connexion(api, "DRH-2018-044")
    reponse = api.get(
        "/api/v1/statistiques/agents/?source=retraites&champs=agent.annee_depart_retraite,agent.grade,agent.sexe&croisements=&periodes={}",
        **auth,
    )
    assert reponse.status_code == 200, reponse.content[:300]
