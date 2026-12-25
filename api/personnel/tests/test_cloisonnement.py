"""Cloisonnement des dossiers : un agent ordinaire n'atteint, par aucune route à matricule, le dossier d'un agent qui n'est pas le sien.

Le test parcourt toutes les routes de l'API dont l'adresse contient un matricule, avec le compte d'un simple agent et le matricule
d'un collègue d'une autre structure. Une réponse de succès (2xx) serait une lecture ou une écriture sur le dossier d'un tiers.
"""

import re

import pytest
from django.core.management import call_command
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

SUBSTITUTIONS = {"int": "1", "uuid": "00000000-0000-0000-0000-000000000001", "str": "x", "slug": "x"}
METHODES = ("get", "post", "patch", "put", "delete")


def _routes(motifs=None, prefixe=""):
    for motif in motifs if motifs is not None else get_resolver().url_patterns:
        morceau = str(motif.pattern)
        if isinstance(motif, URLResolver):
            yield from _routes(motif.url_patterns, prefixe + morceau)
        elif isinstance(motif, URLPattern):
            yield prefixe + morceau


def _routes_a_matricule():
    trouvees = sorted({route.removeprefix("sigrh/") for route in _routes() if "<str:matricule>" in route and "api/v1/" in route})
    return trouvees


def _adresse(route: str, matricule: str) -> str:
    adresse = route.replace("<str:matricule>", matricule)
    return "/" + re.sub(r"<(\w+):\w+>", lambda m: SUBSTITUTIONS.get(m.group(1), "1"), adresse)


def _client(matricule: str) -> APIClient:
    client = APIClient()
    token = client.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    return client


@pytest.fixture
def monde():
    call_command("seed_demo")
    return {"agent": _client("340188P"), "drh": _client("DRH-2018-044")}


def _collegue_hors_perimetre(monde) -> str:
    """Un matricule que l'agent ordinaire ne peut pas lire : on l'établit par l'API, pas par supposition."""
    for matricule in ("DRH-2018-044", "394812H", "476112P", "349812K", "318490K", "289043B"):
        if monde["agent"].get(f"/api/v1/agents/{matricule}/").status_code in (403, 404):
            return matricule
    pytest.fail("Aucun collègue hors du périmètre de l'agent dans le jeu de démonstration.")


def test_les_routes_a_matricule_sont_bien_trouvees():
    assert len(_routes_a_matricule()) >= 25


def test_l_agent_lit_son_propre_dossier(monde):
    assert monde["agent"].get("/api/v1/agents/340188P/").status_code == 200


def test_un_agent_n_atteint_le_dossier_d_aucun_tiers(monde):
    cible = _collegue_hors_perimetre(monde)
    succes, refus_tardifs, erreurs = [], [], []
    for route in _routes_a_matricule():
        adresse = _adresse(route, cible)
        for methode in METHODES:
            reponse = getattr(monde["agent"], methode)(adresse, {}, format="json")
            if reponse.status_code >= 500:
                erreurs.append(f"{methode.upper()} {adresse} -> {reponse.status_code}")
            elif 200 <= reponse.status_code < 300:
                succes.append(f"{methode.upper()} {adresse} -> {reponse.status_code}")
            elif reponse.status_code in (400, 409, 422):
                refus_tardifs.append(f"{methode.upper()} {adresse} -> {reponse.status_code}")
    assert not erreurs, "\nErreurs serveur :\n" + "\n".join(erreurs)
    assert not succes, "\nSUCCÈS sur le dossier d'un tiers :\n" + "\n".join(succes)


def test_le_meme_parcours_reussit_pour_la_drh(monde):
    """Contrôle : si la DRH n'obtenait aucun succès sur ces routes, le test ci-dessus ne prouverait rien."""
    cible = _collegue_hors_perimetre(monde)
    lectures = [r for r in _routes_a_matricule() if monde["drh"].get(_adresse(r, cible)).status_code == 200]
    assert len(lectures) >= 5, lectures


# Routes que tout agent connecté utilise pour lui-même (lecture de ses données, ses marques de lecture, ses tâches) ou qui n'exposent rien
# (modèles de fichiers à remplir, état du service). Chacune se règle par son propre périmètre, vérifié par les tests de son domaine.
LIBRES = {
    "GET /api/v1/me/", "DELETE /api/v1/me/signature/", "GET /api/v1/health/", "GET /api/v1/health/detail/", "GET /api/v1/nomenclature/", "GET /api/v1/parametres/",
    "GET /api/v1/hors-ligne/droits/", "GET /api/v1/adhesion/", "GET /api/v1/notifications/", "POST /api/v1/notifications/tout-lu/",
    "GET /api/v1/evenements/", "POST /api/v1/evenements/1/lu/", "POST /api/v1/evenements/1/vu/",
    "GET /api/v1/messagerie/annuaire/", "GET /api/v1/messagerie/conversations/",
    "GET /api/v1/agents/", "GET /api/v1/agents/import/modele/", "GET /api/v1/parametres/effectif/modele/", "GET /api/v1/parametres/emplois/modele/",
    "GET /api/v1/dossiers/", "GET /api/v1/dossiers/compteur/", "GET /api/v1/dossiers/destinataires/", "GET /api/v1/circuits/",
    "GET /api/v1/besoins/mes-fiches/", "GET /api/v1/conges/mes-quorums/", "GET /api/v1/conges/planification/", "GET /api/v1/demandes-actes/",
    "GET /api/v1/formation/", "GET /api/v1/mobilite/", "GET /api/v1/modeles-documents/publies/", "GET /api/v1/action-sociale/",
    "GET /api/v1/verification/dossier/1/",
}
IGNOREES = ("auth/", "mot-de-passe", "sauvegarde", "restaurer")


def test_un_simple_agent_n_atteint_aucune_route_d_administration(monde):
    """Toutes les routes de l'API, tous les verbes, identifiant 1 et corps vide, avec le compte d'un simple agent.

    Un succès JSON hors de la liste `LIBRES` est une route sans garde. Limite : un corps vide et un identifiant qui n'existe pas
    peuvent masquer un oubli (la route répond 400 ou 404 avant de contrôler le droit) ; la garde des habilitations et les tests de
    chaque domaine complètent ce balayage.
    """
    routes = sorted({r.removeprefix("sigrh/") for r in _routes() if "api/v1/" in r and "matricule" not in r})
    ouverts, erreurs = [], []
    for route in routes:
        if any(mot in route for mot in IGNOREES):
            continue
        adresse = "/" + re.sub(r"<uuid:\w+>", SUBSTITUTIONS["uuid"], re.sub(r"<int:\w+>", "1", route))
        adresse = re.sub(r"<\w+:\w+>", "1", adresse)
        for methode in METHODES:
            reponse = getattr(monde["agent"], methode)(adresse, {}, format="json")
            if reponse.status_code >= 500:
                erreurs.append(f"{methode.upper()} {adresse} -> {reponse.status_code}")
            elif 200 <= reponse.status_code < 300 and (reponse.status_code == 204 or "json" in reponse.headers.get("Content-Type", "")):
                if f"{methode.upper()} {adresse}" not in LIBRES:
                    ouverts.append(f"{methode.upper()} {adresse} -> {reponse.status_code}")
    assert not erreurs, "\nErreurs serveur :\n" + "\n".join(erreurs)
    assert not ouverts, "\nRoutes ouvertes à un simple agent (garde manquante, ou à ajouter à LIBRES si c'est voulu) :\n" + "\n".join(ouverts)


def test_l_etat_des_conges_du_ministere_est_reserve_a_la_drh(monde):
    """L'état couvre les soldes et demandes de tous les agents : un simple agent n'y a pas droit."""
    assert monde["agent"].get("/api/v1/conges/planification/export/").status_code == 403
    assert monde["drh"].get("/api/v1/conges/planification/export/").status_code in (200, 202)
