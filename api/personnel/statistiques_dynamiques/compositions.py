"""Compositions enregistrées : validation, configuration et présentation."""

import re


from .cube import _etiquette
from .definitions import AFFICHAGES, AGREGATS, Champ, CompositionInvalide, FORMES, MAX_CHAMPS, MAX_VALEURS, PAR_CODE, _liste, _texte
from .requetes import _champ, _mesure, champs_demandes, croisements_demandes, periodes_demandees, source_demandee, source_detaillee


def valider_tableau(nom, configuration) -> dict:
    texte = _texte(nom)
    if not texte:
        raise CompositionInvalide("Indiquez un nom pour ce tableau.")
    if len(texte) > 160:
        raise CompositionInvalide("Le nom dépasse 160 caractères.")
    propre = valider_configuration(configuration)
    return {"nom": texte, "sujet": propre["source"], "configuration": propre}


def valider_configuration(configuration) -> dict:
    if not isinstance(configuration, dict):
        raise CompositionInvalide("La configuration du tableau est illisible.")
    source = source_demandee(configuration.get("source"))
    croisements = croisements_demandes(source, _liste(configuration.get("croisements"), "croisements"))
    periodes = periodes_demandees(croisements, configuration.get("periodes"))
    zones = {}
    vus: set[str] = set()
    places: list[Champ] = []
    for zone in ("filtres", "colonnes", "lignes"):
        codes = champs_demandes(_liste(configuration.get(zone), zone))
        for code in codes:
            places.append(_champ(source, code, croisements))
            if code in vus:
                raise CompositionInvalide("Un champ ne peut être placé que dans une seule zone.")
            vus.add(code)
        zones[zone] = codes
    if len(vus) > MAX_CHAMPS:
        raise CompositionInvalide(f"Un tableau croise au plus {MAX_CHAMPS} champs.")
    source_detaillee(places)

    valeurs = []
    for item in _liste(configuration.get("valeurs"), "valeurs"):
        if not isinstance(item, dict):
            raise CompositionInvalide("Chaque valeur indique une mesure.")
        mesure = _mesure(source, _texte(item.get("mesure")) or "nombre", croisements)
        agregat = _texte(item.get("agregat")) or ("somme" if mesure.numerique else "nombre")
        if agregat not in AGREGATS or (not mesure.numerique and agregat != "nombre"):
            raise CompositionInvalide(f"Le calcul « {agregat} » n'est pas possible pour « {mesure.libelle} ».")
        affichage = _texte(item.get("affichage")) or "valeur"
        if affichage not in AFFICHAGES:
            raise CompositionInvalide("Ce mode d'affichage n'est pas disponible.")
        valeurs.append({"mesure": mesure.code, "agregat": agregat, "affichage": affichage})
    if len(valeurs) > MAX_VALEURS:
        raise CompositionInvalide(f"Un tableau affiche au plus {MAX_VALEURS} valeurs.")
    if not valeurs:
        valeurs = [{"mesure": "nombre", "agregat": "nombre", "affichage": "valeur"}]

    selections = {}
    brutes = configuration.get("selections") or {}
    if not isinstance(brutes, dict):
        raise CompositionInvalide("Les sélections de valeurs sont illisibles.")
    for code, choix in brutes.items():
        if code not in vus or not isinstance(choix, dict):
            continue
        for mode in ("inclus", "exclus"):
            liste = choix.get(mode)
            if isinstance(liste, list):
                propres = [str(item)[:240] for item in liste[:1000]]
                selections[code] = {mode: propres}
                break

    tri = configuration.get("tri") if isinstance(configuration.get("tri"), dict) else {}
    options = configuration.get("options") if isinstance(configuration.get("options"), dict) else {}
    graphique = configuration.get("graphique") if isinstance(configuration.get("graphique"), dict) else {}
    forme = _texte(graphique.get("forme")) or "barre"
    replies = [str(item)[:600] for item in _liste(configuration.get("replies"), "replies")[:500]]
    return {
        "source": source.code,
        "croisements": croisements,
        "periodes": periodes,
        **zones,
        "valeurs": valeurs,
        "selections": selections,
        "tri": {
            "par": "valeur" if tri.get("par") == "valeur" else "libelle",
            "sens": "desc" if tri.get("sens") == "desc" else "asc",
        },
        "options": {
            "total_lignes": options.get("total_lignes", True) is not False,
            "total_colonnes": options.get("total_colonnes", True) is not False,
            "sous_totaux": options.get("sous_totaux", True) is not False,
        },
        "replies": replies,
        "graphique": {
            "visible": graphique.get("visible", True) is not False,
            "forme": forme if forme in FORMES else "barre",
            "etiquettes": graphique.get("etiquettes", True) is not False,
            "legende": graphique.get("legende", True) is not False,
            "inverser": graphique.get("inverser") is True,
            "titre": _texte(graphique.get("titre"))[:160],
            # Couleurs choisies (hexadécimales, 24 au plus) ; vide : la palette de l'application.
            "couleurs": [c for c in (_texte(item).upper() for item in (graphique.get("couleurs") if isinstance(graphique.get("couleurs"), list) else [])[:24]) if re.fullmatch(r"#[0-9A-F]{6}", c)],
            # Profondeur de la hiérarchie des lignes : niveau affiché (0 : premier niveau ; vide : comme le tableau) et chemin du forage.
            "niveau": graphique.get("niveau") if isinstance(graphique.get("niveau"), int) and not isinstance(graphique.get("niveau"), bool) and 0 <= graphique.get("niveau") <= 12 else None,
            "focus": [str(item)[:240] for item in (graphique.get("focus") if isinstance(graphique.get("focus"), list) else [])[:12]],
        },
        "nom_auto": configuration.get("nom_auto") is True,
    }


def configuration_de(composition) -> dict:
    """Configuration du tableau ; les compositions d'avant les tableaux croisés sont converties."""
    if composition.configuration:
        try:
            return valider_configuration(composition.configuration)
        except CompositionInvalide:
            return {}
    return _depuis_composition(composition)


MESURES_ANCIENNES = {
    "somme_jours": "jours",
    "somme_heures": "heures",
    "somme_montant": "montant",
    "somme_allouee": "allouee",
    "somme_engagee": "engagee",
    "somme_volume": "volume",
    "somme_cout": "cout_annuel",
}


def _depuis_composition(composition) -> dict:
    volets = [item for item in (composition.volets or []) if isinstance(item, str)] or [composition.sujet]
    combine = len(volets) > 1
    source_code = next((item for item in volets if item != "agents"), "agents") if combine else volets[0]
    source = PAR_CODE.get(source_code)
    if source is None:
        return {}

    def champ(dimension: str) -> str:
        dimension = _texte(dimension)
        if not dimension:
            return ""
        origine, _, axe = dimension.rpartition(".")
        if origine in ("", source.code):
            code = axe
        elif origine == "agents":
            code = f"agent.{axe}"
        else:
            return ""
        codes = {item.code for item in source.champs}
        return code if code in codes else ""

    lignes = [code for code in [champ(composition.axe_lignes)] if code]
    colonnes = [code for code in [champ(composition.axe_colonnes)] if code and code not in lignes]
    filtres, selections = [], {}
    for item in composition.filtres or []:
        if not isinstance(item, dict):
            continue
        code = champ(item.get("dimension", ""))
        if not code:
            continue
        objet = source.champ(code)
        valeur = item.get("valeur")
        selections.setdefault(code, {"inclus": []})["inclus"].append(_etiquette(objet, valeur))
        if code not in lignes and code not in colonnes and code not in filtres:
            filtres.append(code)
    mesure = "nombre" if combine else MESURES_ANCIENNES.get(composition.mesure, "nombre")
    try:
        return valider_configuration({
            "source": source.code,
            "lignes": lignes,
            "colonnes": colonnes,
            "filtres": filtres,
            "valeurs": [{"mesure": mesure, "agregat": "nombre" if mesure == "nombre" else "somme"}],
            "selections": selections,
        })
    except CompositionInvalide:
        return {}


def presenter(composition, user) -> dict:
    return {
        "id": composition.id,
        "nom": composition.nom,
        "configuration": configuration_de(composition),
        "mien": composition.auteur_id == user.id,
        "auteur": composition.auteur.get_full_name() or composition.auteur.username,
        "modifiee_le": composition.modifiee_le.isoformat() if composition.modifiee_le else None,
    }
