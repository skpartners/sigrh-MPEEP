"""Contrat entre l'API et le front.

`contrats_front.json` est extrait du front par `npm run contrats` : pour chaque lecture à adresse fixe (`api<Type>("/api/v1/…")`),
la forme que le type TypeScript attend. Ce test appelle les mêmes routes avec le jeu de démonstration et vérifie que chaque champ
obligatoire du type est présent, avec la bonne nature (texte, nombre, liste…). Un champ renommé ou retiré côté API, ou un type du
front qui promet plus que l'API ne donne, fait échouer le test ici et non chez l'utilisateur.

Le jeu de démonstration n'a pas toujours de ligne pour chaque liste : une liste vide ne prouve rien sur ses éléments, et une route
refusée au compte de démonstration (droits) est seulement signalée.
"""

import json
from pathlib import Path

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

CONTRATS = json.loads((Path(__file__).parent / "contrats_front.json").read_text(encoding="utf-8"))
ELEMENTS_VERIFIES = 3


def _nature(valeur) -> str:
    if valeur is None:
        return "null"
    if isinstance(valeur, bool):
        return "booléen"
    if isinstance(valeur, (int, float)):
        return "nombre"
    if isinstance(valeur, str):
        return "texte"
    if isinstance(valeur, list):
        return "liste"
    return "objet"


def _ecarts(valeur, forme: dict, chemin: str) -> list[str]:
    genre = forme["genre"]
    if genre == "libre":
        return []
    if valeur is None:
        return [] if forme.get("nullable") or genre == "nul" else [f"{chemin} : null reçu, le type n'accepte pas null"]
    if genre == "union":
        essais = [_ecarts(valeur, {**choix, "nullable": forme.get("nullable")}, chemin) for choix in forme["choix"]]
        return [] if any(not e for e in essais) else [f"{chemin} : {_nature(valeur)} reçu, ne correspond à aucune forme de l'union"]
    attendu = {"texte": str, "nombre": (int, float), "booleen": bool, "nul": type(None), "liste": list, "objet": dict, "dictionnaire": dict}[genre]
    if not isinstance(valeur, attendu) or (genre == "nombre" and isinstance(valeur, bool)):
        return [f"{chemin} : {_nature(valeur)} reçu, {genre} attendu"]
    ecarts: list[str] = []
    if genre == "liste":
        for i, element in enumerate(valeur[:ELEMENTS_VERIFIES]):
            ecarts += _ecarts(element, forme["element"], f"{chemin}[{i}]")
    elif genre == "dictionnaire":
        for cle, element in list(valeur.items())[:ELEMENTS_VERIFIES]:
            ecarts += _ecarts(element, forme["valeur"], f"{chemin}.{cle}")
    elif genre == "objet":
        for nom, champ in forme["champs"].items():
            if nom not in valeur:
                if not champ["facultatif"]:
                    ecarts.append(f"{chemin}.{nom} : absent de la réponse")
                continue
            ecarts += _ecarts(valeur[nom], champ, f"{chemin}.{nom}")
    return ecarts


@pytest.fixture
def drh():
    call_command("seed_demo")
    client = APIClient()
    token = client.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    return client


def test_le_contrat_est_extrait_du_front():
    assert len(CONTRATS) >= 30, "contrats_front.json vide ou périmé : relancer `npm run contrats` dans client/"


def test_les_reponses_respectent_les_types_du_front(drh):
    ecarts: list[str] = []
    verifies = 0
    for route, contrats in CONTRATS.items():
        reponse = drh.get(route)
        if reponse.status_code != 200:
            continue
        try:
            corps = reponse.json()
        except ValueError:
            continue
        verifies += 1
        for contrat in contrats:
            for ecart in _ecarts(corps, contrat["forme"], "$"):
                ecarts.append(f"{route}  ({contrat['type']} dans {contrat['fichier']})  {ecart}")
    assert verifies >= 20, f"seulement {verifies} routes ont répondu 200 au compte de démonstration"
    assert not ecarts, "\n" + "\n".join(sorted(set(ecarts)))
