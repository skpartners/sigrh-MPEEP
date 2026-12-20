"""Lecture et validation des demandes : croisements, périodes, catalogue."""

import json

from django.db.models.functions import ExtractYear

from .definitions import AFFICHAGES, AGREGATS, Champ, CompositionInvalide, DATES, FORMES, LIENS, MOYENNES, Mesure, PAR_CODE, PIVOT, SINGULIERS, SOURCES, Source, UNIQUES, _texte


def _de(mot: str) -> str:
    return f"d'{mot}" if mot[:1].lower() in "aeéèêiîoôuûyh" else f"de {mot}"


def motif_croisement(source_code: str, autre_code: str) -> str:
    """Raison pour laquelle deux sources ne se croisent pas ; chaîne vide si le croisement est possible."""
    source = PAR_CODE[source_code]
    autre = PAR_CODE[autre_code]
    if source_code == autre_code:
        return "C'est déjà la source du tableau."
    if source_code == PIVOT:
        if autre_code in LIENS:
            return ""
        return f"« {autre.libelle} » ne se rattache pas à un agent : rien ne relie ses enregistrements aux dossiers agents."
    if source_code not in LIENS:
        return f"« {source.libelle} » ne se rattache pas à un agent : cette source ne se croise avec aucune autre."
    if autre_code == PIVOT:
        return f"Les champs du dossier de l'agent sont déjà proposés dans « {source.libelle} », sous « Dossier de l'agent »."
    if autre_code not in LIENS:
        return f"« {autre.libelle} » ne se rattache pas à un agent : rien ne la relie à « {source.libelle} »."
    return (
        f"Un enregistrement de « {source.libelle} » ne correspond à aucun enregistrement précis de « {autre.libelle} » : "
        f"les croiser multiplierait les lignes et fausserait les totaux. Prenez « Dossiers agents » comme source "
        f"et croisez-y « {source.libelle} » et « {autre.libelle} »."
    )


def champs_croises(code: str) -> tuple[Champ, ...]:
    autre = PAR_CODE[code]
    lien = LIENS[code]
    champs = [Champ(f"x.{code}.presence", f"{SINGULIERS[code]} (oui / non)", code, {}, "presence", autre.libelle)]
    propres = [item for item in autre.champs if not item.groupe]
    if code in UNIQUES:
        champs += [
            Champ(f"x.{code}.{item.code}", item.libelle, f"{lien}__{item.chemin}", item.choix, item.calcul, autre.libelle)
            for item in propres
        ]
    else:
        # Un agent a plusieurs enregistrements : ces champs comptent chaque agent une fois par modalité.
        champs += [
            Champ(f"x.{code}.{item.code}", item.libelle, item.chemin, item.choix, item.calcul, autre.libelle, code)
            for item in propres
        ]
    return tuple(champs)


def annees_croisement(code: str) -> list[int]:
    champ, deja = DATES[code]
    lignes = PAR_CODE[code].modele.objects.order_by()
    if deja:
        brutes = lignes.values_list(champ, flat=True).distinct()
    else:
        brutes = lignes.annotate(a=ExtractYear(champ)).values_list("a", flat=True).distinct()
    return sorted({int(item) for item in brutes if item is not None}, reverse=True)


def periodes_demandees(croisements: list[str], brutes) -> dict[str, dict]:
    """Période de chaque source croisée : {"de": année ou None, "a": année ou None}."""
    if isinstance(brutes, str):
        try:
            brutes = json.loads(brutes) if brutes.strip() else {}
        except json.JSONDecodeError as exc:
            raise CompositionInvalide("Les périodes sont illisibles.") from exc
    if brutes is None:
        brutes = {}
    if not isinstance(brutes, dict):
        raise CompositionInvalide("Les périodes sont illisibles.")
    propres = {}
    for code, periode in brutes.items():
        if code not in croisements or not isinstance(periode, dict):
            continue
        bornes = {}
        for cle in ("de", "a"):
            valeur = periode.get(cle)
            if valeur in (None, ""):
                bornes[cle] = None
                continue
            try:
                bornes[cle] = int(valeur)
            except (TypeError, ValueError) as exc:
                raise CompositionInvalide("Une année de période n'est pas un nombre.") from exc
        if bornes["de"] is not None and bornes["a"] is not None and bornes["de"] > bornes["a"]:
            bornes["de"], bornes["a"] = bornes["a"], bornes["de"]
        if bornes["de"] is not None or bornes["a"] is not None:
            propres[code] = bornes
    return propres


def _filtre_periode(code: str, periodes: dict) -> dict:
    periode = periodes.get(code)
    if not periode:
        return {}
    champ, deja = DATES[code]
    chemin = champ if deja else f"{champ}__year"
    filtre = {}
    if periode["de"] is not None:
        filtre[f"{chemin}__gte"] = periode["de"]
    if periode["a"] is not None:
        filtre[f"{chemin}__lte"] = periode["a"]
    return filtre


def source_detaillee(champs: list[Champ]) -> str:
    detaillees = list(dict.fromkeys(item.detail for item in champs if item.detail))
    if len(detaillees) > 1:
        libelles = " et ".join(f"« {PAR_CODE[code].libelle} »" for code in detaillees)
        raise CompositionInvalide(
            f"Les champs détaillés de {libelles} ne se combinent pas : chaque enregistrement de l'une serait répété "
            f"pour chaque enregistrement de l'autre, et les totaux seraient faux. Gardez le détail d'une seule source ; "
            f"les autres restent disponibles en « oui / non » et en totaux par agent."
        )
    return detaillees[0] if detaillees else ""


def mesures_croisees(code: str) -> tuple[Mesure, ...]:
    autre = PAR_CODE[code]
    mesures = [Mesure(f"x.{code}.nombre", f"Nombre {_de(autre.libelle.lower())}", f"{code}:pk", "compte", autre.libelle)]
    for item in autre.mesures:
        if not item.numerique or item.calcul:
            continue
        moyenne = item.code in MOYENNES
        libelle = f"{item.libelle} (moyenne de l'agent)" if moyenne else item.libelle
        mesures.append(Mesure(f"x.{code}.{item.code}", libelle, f"{code}:{item.chemin}", "moyenne" if moyenne else "somme", autre.libelle))
    return tuple(mesures)


def croisements_demandes(source: Source, codes) -> list[str]:
    propres = champs_demandes(codes)
    for code in propres:
        if code not in PAR_CODE:
            raise CompositionInvalide("Cette source à croiser n'est pas disponible.")
        motif = motif_croisement(source.code, code)
        if motif:
            raise CompositionInvalide(motif)
    return propres


def _champ(source: Source, code: str, croisements: list[str]) -> Champ:
    if code.startswith("x."):
        autre = code.split(".")[1]
        if autre not in croisements:
            raise CompositionInvalide("Ce champ appartient à une source qui n'est pas croisée avec le tableau.")
        for item in champs_croises(autre):
            if item.code == code:
                return item
        raise CompositionInvalide(f"Le champ « {code} » n'existe pas.")
    return source.champ(code)


def _mesure(source: Source, code: str, croisements: list[str]) -> Mesure:
    if code.startswith("x."):
        autre = code.split(".")[1]
        if autre not in croisements:
            raise CompositionInvalide("Cette mesure appartient à une source qui n'est pas croisée avec le tableau.")
        for item in mesures_croisees(autre):
            if item.code == code:
                return item
        raise CompositionInvalide(f"La mesure « {code} » n'existe pas.")
    return source.mesure(code)


def decrire_catalogue() -> dict:
    return {
        "sources": [
            {
                "code": source.code,
                "libelle": source.libelle,
                "champs": [
                    {"code": item.code, "libelle": item.libelle, "groupe": item.groupe, "ensemble": item.ensemble, "niveaux": list(item.niveaux)}
                    for item in source.champs
                ],
                "mesures": [{"code": item.code, "libelle": item.libelle, "numerique": item.numerique, "groupe": ""} for item in source.mesures],
                "croisements": [
                    {
                        "code": autre.code,
                        "libelle": autre.libelle,
                        "possible": not motif_croisement(source.code, autre.code),
                        "motif": motif_croisement(source.code, autre.code),
                    }
                    for autre in SOURCES
                    if autre.code != source.code
                ],
                "croises": {
                    code: {
                        "champs": [
                            {"code": item.code, "libelle": item.libelle, "groupe": item.groupe, "detail": item.detail}
                            for item in champs_croises(code)
                        ],
                        "mesures": [{"code": item.code, "libelle": item.libelle, "numerique": True, "groupe": item.groupe} for item in mesures_croisees(code)],
                        "annees": annees_croisement(code),
                    }
                    for code in (LIENS if source.code == PIVOT else ())
                },
            }
            for source in SOURCES
        ],
        "agregats": list(AGREGATS),
        "affichages": list(AFFICHAGES),
        "formes": list(FORMES),
    }


def source_demandee(code) -> Source:
    texte = _texte(code)
    if not texte:
        raise CompositionInvalide("Choisissez une source de données.")
    try:
        return PAR_CODE[texte]
    except KeyError as exc:
        raise CompositionInvalide("Cette source de données n'est pas disponible.") from exc


def champs_demandes(texte) -> list[str]:
    if isinstance(texte, list):
        morceaux = texte
    else:
        morceaux = str(texte or "").split(",")
    return list(dict.fromkeys(_texte(item) for item in morceaux if _texte(item)))
